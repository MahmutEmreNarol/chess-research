"""Freeze a verified TWIC sample and run the existing paired measurements."""

import argparse
import asyncio
import csv
import hashlib
import io
import json
import random
import re
import sys
from collections import Counter, defaultdict
from dataclasses import fields
from datetime import date
from pathlib import Path
from tempfile import NamedTemporaryFile
from time import perf_counter
from urllib.request import Request, urlopen
from zipfile import ZipFile

import chess
import chess.engine
import chess.pgn

from analyze_space import percent_change
from extract_exchanges import Exchange, GameFilters, find_exchanges, header, is_bishop_knight_capture
from research import (
    BASE_DEPTH, CSV_FIELDS, EXCHANGE_FIELDS, FINISHED_RESULTS, GAME_FIELDS, HASH_MB,
    QUALITY_DEPTH, THREADS, EngineSettings, StudyGameBuilder, analyze_exchange, game_row,
    progress, sample_exchanges,
)

SEED, MATCH_CAP, TARGET = 42, 2, 100
ARCHIVE = "https://theweekinchess.com/zips/"
EVENTS = {
    "FIDE Grand Swiss 2025": (
        (1609, 1610), "2025.09.04", "2025.09.15", 11,
        "100 dk/40, 50 dk/20, kalan 15 dk; ilk hamleden +30 sn",
        "https://handbook.fide.com/files/handbook/Regulations_for_the_FIDE_Grand_Swiss_2025.pdf",
    ),
    "ch-USA 2025": (
        (1614, 1615, 1616), "2025.10.12", "2025.10.25", 11,
        "90 dk/40, kalan 30 dk; ilk hamleden +30 sn",
        "https://www.fide.com/2025-u-s-championship-fabiano-caruana-and-carissa-yip-defend-titles/",
    ),
    "88th Tata Steel Masters": (
        (1628, 1629, 1630), "2026.01.17", "2026.02.01", 13,
        "120 dk/40, kalan 30 dk; 41. hamleden +30 sn",
        "https://tatasteelchess.com/en/format",
    ),
    "8th Prague Masters 2026": (
        (1634, 1635), "2026.02.25", "2026.03.06", 9,
        "90 dk/40, kalan 30 dk; ilk hamleden +30 sn",
        "https://theweekinchess.com/chessnews/events/8th-prague-international-chess-festival-2026",
    ),
    "FIDE Candidates 2026": (
        (1638, 1639, 1640, 1641), "2026.03.29", "2026.04.16", 14,
        "120 dk/40, kalan 30 dk; 41. hamleden +30 sn",
        "https://candidates2026.fide.com/tpost/jsb6x8gve1-mediterranean-stage-set-for-chess-histor",
    ),
}
ISSUES = sorted({issue for config in EVENTS.values() for issue in config[0]})
FILTERS = GameFilters(min_elo=2500, title="GM", classical_allowlist=frozenset(EVENTS))
PILOT_FIELDS = (
    "pilot_id", "match_id", "twic_issue", "white_fide_id", "black_fide_id",
    "verified_time_control", "time_control_source", "order_check",
)
SAMPLE_FIELDS = [*PILOT_FIELDS, *GAME_FIELDS, *EXCHANGE_FIELDS]
OUTPUT_FIELDS = [*PILOT_FIELDS, *CSV_FIELDS, "control_reply_bishop_knight_capture"]
SUMMARY_FIELDS = [
    "pilot_id", "match_id", "event", "round", "date", "white", "black", "result",
    "move_number", "first_san", "reply_san", "initiator", "control_status",
    "control_first_san", "control_reply_san", "control_reply_bishop_knight_capture",
    *(f"perft_{phase}_4" for phase in ("before", "after", "control")),
    "perft_4_real_change_pct", "perft_4_control_change_pct",
    *(f"{phase}_{key}" for phase in ("before", "after", "control")
      for key in ("white_cp", "white_mate", "mate_winner", "quality_legal_count",
                  "quality_ratio_25", "quality_ratio_50", "quality_ratio_100")),
    "exchange_seconds",
]


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def atomic_write(path: Path, write) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(mode="w", encoding="utf-8", newline="", dir=path.parent, delete=False) as tmp:
        temp = Path(tmp.name)
        try:
            write(tmp)
            tmp.close()
            temp.replace(path)
        finally:
            temp.unlink(missing_ok=True)


def write_csv(path: Path, columns: list[str], rows: list[dict]) -> None:
    def write(stream):
        writer = csv.DictWriter(stream, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)

    atomic_write(path, write)


def write_json(path: Path, record: dict) -> None:
    atomic_write(path, lambda stream: json.dump(record, stream, ensure_ascii=False, sort_keys=True, indent=2))


def read_csv(path: Path) -> list[dict]:
    with path.open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def download(directory: Path) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    for issue in ISSUES:
        name = f"twic{issue}g.zip"
        destination = directory / name
        if destination.exists():
            continue
        with urlopen(Request(ARCHIVE + name, headers={"User-Agent": "TWIC-chess-research/1.0"}), timeout=40) as response:
            data = response.read()
        with ZipFile(io.BytesIO(data)) as archive:
            archive.read(f"twic{issue}.pgn")
        destination.write_bytes(data)
        progress(f"TWIC {issue} indirildi.")


class PilotGameBuilder(StudyGameBuilder):
    def end_headers(self):
        if self.game.headers.get("Event") not in EVENTS:
            return chess.pgn.SKIP
        return None


def fide_id(headers: chess.pgn.Headers, side: str) -> str | None:
    value = header(headers, f"{side}FideId")
    return value if value and value.isdecimal() and int(value) else None


def player_key(player_id: str | None, name: str) -> str:
    return player_id or "name:" + re.sub(r"[\W_]+", "", name.casefold())


def exchange_row(exchange: Exchange) -> dict:
    row = {field: getattr(exchange, field) for field in EXCHANGE_FIELDS}
    for key in ("initiator", "bishop_side", "knight_side"):
        row[key] = "white" if row[key] else "black"
    return row


def collect(directory: Path, on_game=None) -> tuple[dict, dict]:
    rng = random.Random(SEED)
    pool = defaultdict(list)
    counts = {event: Counter() for event in EVENTS}
    seen_games = {}
    seen_lines = set()
    archives = []
    scanned = 0
    for issue in ISSUES:
        pgn_name = f"twic{issue}.pgn"
        path = directory / f"twic{issue}g.zip"
        raw_zip = path.read_bytes()
        with ZipFile(io.BytesIO(raw_zip)) as archive:
            raw = archive.read(pgn_name)
        issue_games = 0
        with io.StringIO(raw.decode("latin-1")) as stream:
            while (game := chess.pgn.read_game(stream, Visitor=PilotGameBuilder)) is not None:
                issue_games += 1
                headers = game.headers
                event = headers.get("Event")
                if event not in EVENTS:
                    continue
                stats = counts[event]
                stats["event_records"] += 1
                issues, first, last, rounds, control, source = EVENTS[event]
                round_tag = header(headers, "Round") or ""
                round_match = re.fullmatch(r"([0-9]+)(?:\.[0-9]+)?", round_tag)
                played = header(headers, "Date") or ""
                try:
                    played_iso = date.fromisoformat(played.replace(".", "-"))
                except ValueError:
                    stats["outside_verified_stage"] += 1
                    continue
                if (
                    issue not in issues
                    or not date.fromisoformat(first.replace(".", "-")) <= played_iso <= date.fromisoformat(last.replace(".", "-"))
                    or round_match is None or not 1 <= int(round_match[1]) <= rounds
                ):
                    stats["outside_verified_stage"] += 1
                    continue
                if game.errors:
                    stats["invalid"] += 1
                    continue
                if headers.get("Result") not in FINISHED_RESULTS:
                    stats["unfinished"] += 1
                    continue
                if not FILTERS.matches(headers):
                    stats["ineligible_title_elo_or_time"] += 1
                    continue
                board = game.board()
                moves = list(game.mainline_moves())
                if type(board) is not chess.Board or board.chess960 or not board.is_valid() or not moves or any(not move for move in moves):
                    stats["invalid"] += 1
                    continue
                meta = game_row(headers, Path(pgn_name), issue_games)
                if not meta["white"] or not meta["black"]:
                    stats["invalid"] += 1
                    continue
                white_id, black_id = (fide_id(headers, color) for color in ("White", "Black"))
                white, black = player_key(white_id, meta["white"]), player_key(black_id, meta["black"])
                match_key = (event, int(round_match[1]), white, black)
                line = (played, white, black, board.fen(), tuple(move.uci() for move in moves))
                if match_key in seen_games or line in seen_lines:
                    stats["duplicates"] += 1
                    if match_key in seen_games and seen_games[match_key] != (line, meta["result"]):
                        stats["duplicate_conflicts"] += 1
                    continue
                seen_games[match_key] = (line, meta["result"])
                seen_lines.add(line)
                stats["eligible_unique_games"] += 1
                exchanges = list(find_exchanges(game))
                stats["eligible_exchanges"] += len(exchanges)
                all_exchanges = exchanges
                exchanges = sample_exchanges(exchanges, MATCH_CAP, rng)
                stats["pool_after_match_cap"] += len(exchanges)
                if exchanges:
                    stats["games_with_exchanges"] += 1
                meta.update(
                    match_id=digest(json.dumps(match_key, ensure_ascii=False).encode())[:20],
                    twic_issue=issue, white_fide_id=white_id, black_fide_id=black_id,
                    verified_time_control=control, time_control_source=source,
                    classical_allowlisted=True,
                )
                if on_game is not None:
                    on_game(meta, game, all_exchanges, exchanges)
                pool[event].extend(meta | exchange_row(exchange) for exchange in exchanges)
        archives.append({
            "issue": issue, "url": ARCHIVE + path.name, "zip_sha256": digest(raw_zip),
            "pgn_sha256": digest(raw), "games": issue_games,
        })
        scanned += issue_games
        progress(f"TWIC {issue} | {issue_games} PGN kaydı tarandı.")
    stats = {"archives": archives, "games_scanned": scanned, "events": counts}
    if any(counter["duplicate_conflicts"] for counter in counts.values()):
        raise ValueError(f"Çelişen maç kopyaları var: {counts}")
    return pool, stats


def choose(pool: dict) -> list[dict]:
    rng = random.Random(SEED)
    events = sorted(pool)
    rng.shuffle(events)
    for event in events:
        rng.shuffle(pool[event])
    selected = []
    player_counts = Counter()
    while len(selected) < TARGET and any(pool.values()):
        for event in events:
            if len(selected) == TARGET:
                break
            candidates = pool[event]
            if not candidates:
                continue

            def priority(row):
                counts = [
                    player_counts[player_key(row[f"{side}_fide_id"], row[side])]
                    for side in ("white", "black")
                ]
                return max(counts), sum(counts)

            best_index = min(range(len(candidates)), key=lambda index: priority(candidates[index]))
            row = candidates.pop(best_index)
            for side in ("white", "black"):
                player_counts[player_key(row[f"{side}_fide_id"], row[side])] += 1
            selected.append(row | {"pilot_id": len(selected) + 1})
    order_ids = set()
    for event in events:
        ids = [row["pilot_id"] for row in selected if row["event"] == event]
        order_ids.update(rng.sample(ids, min(2, len(ids))))
    for row in selected:
        row["order_check"] = row["pilot_id"] in order_ids
    return selected


def prepare(directory: Path, results: Path, workspace: Path) -> None:
    pool, stats = collect(directory)
    selected = choose(pool)
    stats["selected_games"] = len({row["match_id"] for row in selected})
    stats["selected_players"] = len({
        player_key(row[f"{side}_fide_id"], row[side])
        for row in selected for side in ("white", "black")
    })
    stats["selected_events"] = dict(Counter(row["event"] for row in selected))
    stats["order_ids"] = [row["pilot_id"] for row in selected if row["order_check"]]
    stats["selected_exchanges"] = len(selected)
    write_json(workspace / "collection.json", stats)
    if len(selected) != TARGET:
        raise ValueError(f"{TARGET} hedefinden {len(selected)} uygun takas bulundu.")
    path = results / "pilot_sample.csv"
    write_csv(path, SAMPLE_FIELDS, selected)
    progress(f"Örneklem sabitlendi | {len(selected)} takas | SHA-256 {digest(path.read_bytes())}")


def parse_exchange(row: dict) -> Exchange:
    values = {field.name: row[field.name] for field in fields(Exchange)}
    for name in ("ply", "move_number"):
        values[name] = int(values[name])
    for name in ("initiator", "bishop_side"):
        if values[name] not in {"white", "black"}:
            raise ValueError(f"Geçersiz takas rengi: {values[name]}")
        values[name] = values[name] == "white"
    return Exchange(**values)


def control_reply_flag(analysis: dict) -> bool | None:
    uci = analysis.get("control_reply_uci")
    if not uci:
        return None
    board = chess.Board(analysis["control_intermediate_fen"])
    return is_bishop_knight_capture(board, board.parse_uci(uci))


def make_summary(row: dict) -> dict:
    summary = {key: row.get(key) for key in SUMMARY_FIELDS}
    for label, phase in (("real", "after"), ("control", "control")):
        summary[f"perft_4_{label}_change_pct"] = percent_change(
            row["perft_before_4"], row.get(f"perft_{phase}_4")
        )
    return summary


async def run_pilot(results: Path, workspace: Path, command: Path, reverse: bool) -> None:
    sample = results / "pilot_sample.csv"
    rows = read_csv(sample)
    if len(rows) != TARGET:
        raise ValueError("Sabitlenmiş örneklem 100 takas içermiyor.")
    if not (results / "pilot_protocol.md").is_file():
        raise ValueError("Analiz öncesinde pilot_protocol.md sabitlenmeli.")
    order = "CBA" if reverse else "ABC"
    if reverse:
        rows = [row for row in rows if row["order_check"] == "True"]
    run_dir = workspace / order
    config = {
        "sample_sha256": digest(sample.read_bytes()),
        "protocol_sha256": digest((results / "pilot_protocol.md").read_bytes()),
        "engine_sha256": digest(command.read_bytes()),
        "position_order": order, "threads": THREADS, "hash_mb": HASH_MB,
        "base_depth": BASE_DEPTH, "quality_depth": QUALITY_DEPTH,
    }
    config_path = run_dir / "configuration.json"
    if config_path.exists() and json.loads(config_path.read_text()) != config:
        raise ValueError("Kontrol noktalarının ayarları veya örneklemi değişti.")
    write_json(config_path, config)

    started = perf_counter()
    completed = []
    transport, engine = await asyncio.wait_for(chess.engine.popen_uci(str(command)), timeout=10)
    try:
        if engine.id.get("name") != "Stockfish 19":
            raise ValueError(f"Pilot Stockfish 19 gerektiriyor: {engine.id.get('name')}")
        await engine.configure({"Threads": THREADS, "Hash": HASH_MB})
        for index, row in enumerate(rows, 1):
            checkpoint = run_dir / f"{int(row['pilot_id']):03d}.json"
            if checkpoint.exists():
                completed.append(json.loads(checkpoint.read_text()))
                continue
            progress(f"{order} | {index}/{len(rows)} | #{row['pilot_id']} | {row['event']} | {row['move_number']}. {row['first_san']} {row['reply_san']}")
            metadata = {key: row[key] for key in (*PILOT_FIELDS, *GAME_FIELDS)}
            analysis = await analyze_exchange(parse_exchange(row), engine, EngineSettings(str(command), QUALITY_DEPTH), order)
            result = metadata | analysis | {
                "control_reply_bishop_knight_capture": control_reply_flag(analysis),
                "max_exchanges_per_game": MATCH_CAP, "sample_seed": SEED,
            }
            write_json(checkpoint, result)
            completed.append(result)
            progress(f"{order} | {index}/{len(rows)} kaydedildi | {result['exchange_seconds']:.2f} sn")
        await asyncio.wait_for(engine.quit(), timeout=10)
    finally:
        transport.close()
    if reverse:
        write_csv(workspace / "pilot_cba.csv", OUTPUT_FIELDS, completed)
    else:
        write_csv(results / "pilot_100.csv", OUTPUT_FIELDS, completed)
        write_csv(results / "pilot_summary.csv", SUMMARY_FIELDS, [make_summary(row) for row in completed])
    progress(f"{order} | {len(completed)} takas | koşu süresi {perf_counter() - started:.3f} sn")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("download", "prepare", "analyze", "reverse"))
    parser.add_argument("--twic", type=Path, required=True)
    parser.add_argument("--results", type=Path, required=True)
    parser.add_argument("--workspace", type=Path, required=True)
    parser.add_argument("--stockfish", type=Path, default=Path("/usr/bin/stockfish"))
    args = parser.parse_args()
    if args.action == "download":
        download(args.twic)
    elif args.action == "prepare":
        prepare(args.twic, args.results, args.workspace)
    else:
        asyncio.run(run_pilot(args.results, args.workspace, args.stockfish, args.action == "reverse"))


if __name__ == "__main__":
    main()
