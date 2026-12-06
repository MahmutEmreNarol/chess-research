"""Run the bishop–knight exchange study and publish one CSV row per exchange."""

import argparse
import asyncio
import csv
import json
import random
import sys
from dataclasses import dataclass, fields
from itertools import permutations
from pathlib import Path
from tempfile import NamedTemporaryFile
from time import perf_counter

import chess
import chess.engine
import chess.pgn

from analyze_space import (
    QUALITY_THRESHOLDS, ControlLine, EngineEvaluation, analyze_root_quality,
    build_control, evaluate, mobility_by_ply, percent_change, perft_by_ply,
)
from extract_exchanges import Exchange, GameFilters, find_exchanges, header, rating, time_class

PLY_DEPTH = 4
THREADS = 1
HASH_MB = 512
BASE_DEPTH = 22
QUALITY_DEPTH = 12
PHASES = {"A": "before", "B": "after", "C": "control"}
FINISHED_RESULTS = {"1-0", "0-1", "1/2-1/2"}
COLORS = {chess.WHITE: "white", chess.BLACK: "black"}
GAME_FIELDS = (
    "source_pgn", "game_index", "white", "white_elo", "white_title",
    "black", "black_elo", "black_title", "event", "round", "date", "result",
    "time_control", "time_class", "classical_allowlisted",
)
EXCHANGE_FIELDS = (
    "ply", "move_number", "initiator", "bishop_side", "knight_side",
    "before_fen", "after_fen", "first_san", "first_uci", "reply_san", "reply_uci",
)
TREE_FIELDS = (
    "perft_before", "perft_after", "turn", "mobility_before", "mobility_after",
    "mobility_change_pct", "perft_control", "mobility_control", "turn_control",
)
ENGINE_FIELDS = (
    "engine_name", "engine_threads", "engine_hash_mb", "engine_search_depth",
    "quality_search_depth", "quality_search_mode", "quality_primary_cp",
    "max_exchanges_per_game", "sample_seed", "position_order",
    "control_seconds", "exchange_seconds",
)
QUALITY_FIELDS = (
    "legal_count", "best_uci", "moves", "reached_depth",
    *(f"{kind}_{threshold}" for threshold in QUALITY_THRESHOLDS for kind in ("count", "ratio")),
)
CSV_FIELDS = [
    *GAME_FIELDS, *EXCHANGE_FIELDS,
    *(f"control_{field.name}" for field in fields(ControlLine)),
    *(f"{field}_{ply}" for ply in range(1, PLY_DEPTH + 1) for field in TREE_FIELDS),
    *ENGINE_FIELDS,
    *(f"{phase}_{field.name}" for phase in PHASES.values() for field in fields(EngineEvaluation)),
    *(f"{phase}_quality_{field}" for phase in PHASES.values() for field in QUALITY_FIELDS),
    *(f"{phase}_{stage}_seconds" for phase in PHASES.values() for stage in ("perft", "evaluation", "quality")),
]


@dataclass(frozen=True)
class EngineSettings:
    command: str
    quality_depth: int


class StudyGameBuilder(chess.pgn.GameBuilder):
    movetext_result: str | None = None
    tagged_result: str | None = None

    def visit_header(self, tagname: str, tagvalue: str) -> None:
        if tagname == "Result":
            self.tagged_result = tagvalue
        super().visit_header(tagname, tagvalue)

    def visit_result(self, result: str) -> None:
        self.movetext_result = result
        super().visit_result(result)

    def end_game(self) -> None:
        if (
            self.movetext_result not in FINISHED_RESULTS
            or (self.tagged_result is not None and self.tagged_result != self.movetext_result)
        ):
            self.game.headers["Result"] = "*"


def sample_exchanges(exchanges: list[Exchange], cap: int, rng: random.Random) -> list[Exchange]:
    if len(exchanges) <= cap:
        return exchanges
    return sorted(rng.sample(exchanges, cap), key=lambda exchange: exchange.ply)


def load_classical_allowlist(path: Path) -> frozenset[str]:
    events = frozenset(
        line for raw in path.read_text(encoding="utf-8-sig").splitlines()
        if (line := raw.strip()) and not line.startswith("#")
    )
    if not events:
        raise ValueError("Klasik turnuva izin listesi boş.")
    return events


def game_row(headers: chess.pgn.Headers, source: Path, game_index: int) -> dict:
    return {
        "source_pgn": str(source),
        "game_index": game_index,
        "white": header(headers, "White"),
        "white_elo": rating(headers, "White"),
        "white_title": header(headers, "WhiteTitle"),
        "black": header(headers, "Black"),
        "black_elo": rating(headers, "Black"),
        "black_title": header(headers, "BlackTitle"),
        "event": header(headers, "Event"),
        "round": header(headers, "Round"),
        "date": header(headers, "Date"),
        "result": header(headers, "Result"),
        "time_control": header(headers, "TimeControl"),
        "time_class": time_class(headers),
    }


async def analyze_exchange(
    exchange: Exchange, engine: chess.engine.UciProtocol, settings: EngineSettings,
    position_order: str,
) -> dict:
    started = perf_counter()
    row = {field: getattr(exchange, field) for field in EXCHANGE_FIELDS}
    for field in ("initiator", "bishop_side", "knight_side"):
        row[field] = COLORS[row[field]]

    before = chess.Board(exchange.before_fen)
    after = chess.Board(exchange.after_fen)
    step_started = perf_counter()
    control = await build_control(engine, before, BASE_DEPTH)
    row["control_seconds"] = perf_counter() - step_started
    for field in fields(control):
        row[f"control_{field.name}"] = getattr(control, field.name)
    boards = {"A": before, "B": after, "C": chess.Board(control.fen) if control.fen else None}
    for label in position_order:
        board = boards[label]
        if board is None:
            continue
        phase = PHASES[label]
        progress(f"  {label} | perft, temel değerlendirme ve kök kalitesi")
        step_started = perf_counter()
        counts = perft_by_ply(board, PLY_DEPTH)
        mobility = mobility_by_ply(counts)
        row[f"{phase}_perft_seconds"] = perf_counter() - step_started
        turn = board.turn
        for ply, (count, mean) in enumerate(zip(counts, mobility), 1):
            row[f"perft_{phase}_{ply}"] = count
            row[f"mobility_{phase}_{ply}"] = mean
            if label == "C":
                row[f"turn_control_{ply}"] = COLORS[turn]
            turn = not turn

        step_started = perf_counter()
        result = await evaluate(engine, board, BASE_DEPTH)
        row[f"{phase}_evaluation_seconds"] = perf_counter() - step_started
        for field in fields(result):
            row[f"{phase}_{field.name}"] = getattr(result, field.name)

        step_started = perf_counter()
        quality = await analyze_root_quality(engine, board, settings.quality_depth)
        row[f"{phase}_quality_seconds"] = perf_counter() - step_started
        quality["moves"] = json.dumps(quality["moves"], ensure_ascii=False, separators=(",", ":"))
        row.update({f"{phase}_quality_{key}": value for key, value in quality.items()})

    turn = before.turn
    for ply in range(1, PLY_DEPTH + 1):
        row[f"turn_{ply}"] = COLORS[turn]
        row[f"mobility_change_pct_{ply}"] = percent_change(
            row[f"mobility_before_{ply}"], row[f"mobility_after_{ply}"]
        )
        turn = not turn

    row.update(
        engine_name=engine.id["name"],
        engine_threads=THREADS,
        engine_hash_mb=HASH_MB,
        engine_search_depth=BASE_DEPTH,
        quality_search_depth=settings.quality_depth,
        quality_search_mode="multipv_all_legal",
        quality_primary_cp=50,
        position_order=position_order,
        exchange_seconds=perf_counter() - started,
    )
    return row


def progress(message: str) -> None:
    print(message, file=sys.stderr, flush=True)


async def run(
    sources: list[Path], output: Path, filters: GameFilters,
    settings: EngineSettings, encoding: str, *,
    cap: int, seed: int, position_order: str,
) -> None:
    if any(source.resolve() == output.resolve() for source in sources):
        raise ValueError("CSV çıktısı PGN girdi dosyasıyla aynı olamaz.")
    output.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = None
    exchange_count = games_read = games_selected = games_skipped = games_incomplete = 0
    rng = random.Random(seed)
    try:
        transport, engine = await asyncio.wait_for(chess.engine.popen_uci(settings.command), timeout=10)
        try:
            await engine.configure({"Threads": THREADS, "Hash": HASH_MB})
            progress(
                f'{engine.id["name"]} | Threads={THREADS} | '
                f"Hash={HASH_MB} MB | Depth={BASE_DEPTH} | Kalite depth={settings.quality_depth}"
            )
            with NamedTemporaryFile(
                mode="w", encoding="utf-8", newline="", dir=output.parent,
                prefix=f".{output.name}.", delete=False,
            ) as temporary:
                temporary_path = Path(temporary.name)
                writer = csv.DictWriter(temporary, fieldnames=CSV_FIELDS)
                writer.writeheader()
                for source in sources:
                    progress(f"Okunuyor: {source}")
                    with source.open(encoding=encoding) as stream:
                        game_index = 0
                        while (game := chess.pgn.read_game(stream, Visitor=StudyGameBuilder)) is not None:
                            game_index += 1
                            games_read += 1
                            if games_read % 1000 == 0:
                                progress(f"{games_read} maç okundu, {exchange_count} takas yazıldı.")
                            if not filters.matches(game.headers):
                                continue
                            if game.headers.get("Result") not in FINISHED_RESULTS:
                                games_incomplete += 1
                                continue
                            board = game.board() if not game.errors else None
                            if (
                                board is None or type(board) is not chess.Board
                                or board.chess960 or not board.is_valid()
                                or any(not move for move in game.mainline_moves())
                            ):
                                games_skipped += 1
                                progress(f"Geçersiz veya desteklenmeyen maç atlandı: {source}, #{game_index}")
                                continue
                            games_selected += 1
                            metadata = game_row(game.headers, source, game_index)
                            metadata.update(
                                classical_allowlisted=filters.classical_allowlist is not None,
                                max_exchanges_per_game=cap,
                                sample_seed=seed,
                            )
                            exchanges = sample_exchanges(list(find_exchanges(game)), cap, rng)
                            for exchange in exchanges:
                                progress(
                                    f"Takas {exchange_count + 1} analiz ediliyor | PGN maçı #{game_index} | "
                                    f"{exchange.move_number}. {exchange.first_san} {exchange.reply_san}"
                                )
                                analysis = await analyze_exchange(exchange, engine, settings, position_order)
                                writer.writerow(metadata | analysis)
                                exchange_count += 1
                                progress(f"Takas {exchange_count} yazıldı ({analysis['exchange_seconds']:.2f} sn).")
            await asyncio.wait_for(engine.quit(), timeout=10)
        finally:
            transport.close()
        temporary_path.replace(output)
    finally:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)
    progress(
        f"Tamamlandı | {games_read} maç okundu | {games_selected} maç seçildi | "
        f"{games_incomplete} tamamlanmamış, {games_skipped} geçersiz/desteklenmeyen maç atlandı | "
        f"{exchange_count} takas | {output}"
    )


def positive_int(value: str) -> int:
    number = int(value)
    if number < 1:
        raise argparse.ArgumentTypeError("Pozitif bir tamsayı girin.")
    return number


def main() -> int:
    parser = argparse.ArgumentParser(description="PGN fil–at takas araştırması")
    parser.add_argument("pgn", type=Path, nargs="+", help="PGN girdi dosyaları")
    parser.add_argument("-o", "--output", type=Path, required=True, help="CSV çıktı dosyası")
    parser.add_argument("--event", action="append", help="Tam Event adı, tekrarlanabilir")
    parser.add_argument("--min-elo", type=positive_int, help="Her iki oyuncu için asgari Elo")
    parser.add_argument("--title", type=str.upper, help="Her iki oyuncunun unvanı, ör. GM")
    parser.add_argument("--time-class", action="append", choices=("classical", "rapid", "blitz", "unknown"))
    parser.add_argument("--classical-allowlist", type=Path, help="Doğrulanmış klasik turnuvalar, satır başına tam Event adı")
    parser.add_argument("--max-exchanges-per-game", type=positive_int, default=2)
    parser.add_argument("--seed", type=int, default=0, help="Maç başına takas örneklemesi için sabit tohum")
    parser.add_argument("--encoding", default="utf-8-sig", help="PGN kodlaması, varsayılan utf-8-sig")
    parser.add_argument("--stockfish", default="stockfish", help="Stockfish komutu veya yürütülebilir dosya yolu")
    parser.add_argument("--hash-mb", default=HASH_MB, type=int, choices=(HASH_MB,))
    parser.add_argument("--depth", default=BASE_DEPTH, type=int, choices=(BASE_DEPTH,))
    parser.add_argument("--quality-depth", default=QUALITY_DEPTH, type=positive_int)
    parser.add_argument("--position-order", default="ABC", choices=tuple(map("".join, permutations(PHASES))))
    args = parser.parse_args()
    try:
        allowlist = load_classical_allowlist(args.classical_allowlist) if args.classical_allowlist else None
        asyncio.run(run(
            args.pgn,
            args.output,
            GameFilters(tuple(args.event or ()), args.min_elo, args.title, tuple(args.time_class or ()), allowlist),
            EngineSettings(args.stockfish, args.quality_depth),
            args.encoding,
            cap=args.max_exchanges_per_game,
            seed=args.seed,
            position_order=args.position_order,
        ))
    except (OSError, ValueError, LookupError, chess.engine.EngineError, TimeoutError) as error:
        progress(f"Analiz hatası: {error}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
