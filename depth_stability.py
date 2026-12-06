"""Measure Stockfish quality-set stability on a fixed subset of pilot roots."""

import argparse
import asyncio
import json
import random
from collections import defaultdict
from itertools import combinations
from pathlib import Path
from statistics import mean, median
from time import perf_counter

import chess
import chess.engine

from analyze_space import analyze_root_quality
from bilateral import ENGINE_SHA, HASH, PHASES, SOURCE_SHA, THREADS, digest, load_pilot, quality_member
from pilot import write_csv, write_json
from research import positive_int

DEPTHS = (8, 12, 16, 22)
SEED = 42
PER_EVENT = 2
THRESHOLD = 50
SCHEMA = 1


def select(rows):
    by_event = defaultdict(list)
    for row in rows:
        by_event[row["event"]].append(row)
    rng = random.Random(SEED)
    chosen = [
        row for event in sorted(by_event)
        for row in rng.sample(sorted(by_event[event], key=lambda row: int(row["pilot_id"])), PER_EVENT)
    ]
    return sorted(chosen, key=lambda row: int(row["pilot_id"]))


def members(quality):
    moves = {move["uci"]: move for move in quality["moves"]}
    if not moves:
        return set()
    best = moves[quality["best_uci"]]
    return {uci for uci, move in moves.items() if quality_member(move, best, THRESHOLD)}


def compare(first, second):
    union = first | second
    return {
        "retained": len(first & second),
        "removed": len(first - second),
        "added": len(second - first),
        "jaccard": len(first & second) / len(union) if union else None,
        "same_set": first == second if union else None,
    }


def sign(value):
    return (value > 0) - (value < 0)


def build_manifest(chosen):
    rows = []
    for row in chosen:
        for scenario, phase in PHASES.items():
            fen = row[f"{phase}_fen"]
            board = chess.Board(fen) if fen else None
            if board is not None:
                root_color = "white" if board.turn else "black"
                if root_color != row["initiator"] or board.legal_moves.count() != int(row[f"perft_{phase}_1"]):
                    raise ValueError(f'{row["pilot_id"]} {scenario}: kök sırası veya kapsam değişti.')
            rows.append({
                "pilot_id": int(row["pilot_id"]), "match_id": row["match_id"], "event": row["event"],
                "scenario": scenario, "fen": fen, "root_color": row["initiator"],
                "bishop_side": row["bishop_side"], "knight_side": row["knight_side"],
                "legal_count": board.legal_moves.count() if board is not None else None,
                "status": "missing" if board is None else "terminal" if not board.legal_moves else "ok",
            })
    return rows


def key(row, depth):
    return f'{row["pilot_id"]:03d}_{row["scenario"]}_{depth:02d}'


async def measure(engine, job, depth, pilot_row):
    start = perf_counter()
    quality = await analyze_root_quality(engine, chess.Board(job["fen"]), depth)
    if quality["legal_count"] != job["legal_count"] or len(members(quality)) != quality[f"count_{THRESHOLD}"]:
        raise ValueError(f"{key(job, depth)}: yasal hamle veya eşik kapsamı uyuşmuyor.")
    if depth == 12:
        phase = PHASES[job["scenario"]]
        if quality["moves"] != json.loads(pilot_row[f"{phase}_quality_moves"]):
            raise ValueError(f"{key(job, depth)}: d12 skorları sabit pilotla eşleşmedi.")
        if (quality["best_uci"] or "") != pilot_row[f"{phase}_quality_best_uci"]:
            raise ValueError(f"{key(job, depth)}: d12 en iyi hamlesi sabit pilotla eşleşmedi.")
    return {"quality": quality, "seconds": perf_counter() - start}


async def open_engine(command):
    transport, engine = await chess.engine.popen_uci(str(command))
    try:
        if engine.id.get("name") != "Stockfish 19":
            raise ValueError(engine.id)
        await engine.configure({"Threads": THREADS, "Hash": HASH})
    except BaseException:
        transport.close()
        raise
    return transport, engine


async def run_searches(args, board_rows, pilots, checkpoint):
    tasks = [(job, depth) for depth in DEPTHS for job in board_rows if job["status"] == "ok"]
    ready = {}
    pending = asyncio.Queue()
    for job, depth in tasks:
        job_key = key(job, depth)
        path = checkpoint / f"{job_key}.json"
        if path.exists():
            ready[job_key] = json.loads(path.read_text())
        else:
            pending.put_nowait((job, depth, path))
    print(f"Motor araması: {len(ready)}/{len(tasks)} tamamlandı", flush=True)

    async def worker():
        transport, engine = await open_engine(args.stockfish)
        try:
            while not pending.empty():
                job, depth, path = pending.get_nowait()
                job_key = key(job, depth)
                try:
                    result = await measure(engine, job, depth, pilots[job["pilot_id"]])
                except Exception as error:
                    raise RuntimeError(f"{job_key} | {job['fen']}") from error
                write_json(path, result)
                ready[job_key] = result
                print(f'{len(ready):3d}/{len(tasks)} | {job_key} | {result["seconds"]:.2f} sn', flush=True)
            await engine.quit()
        finally:
            transport.close()

    if not pending.empty():
        await asyncio.gather(*(worker() for _ in range(min(args.workers, pending.qsize()))))
    audit_job = next(job for job in board_rows if job["scenario"] == "A" and job["status"] == "ok")
    path = checkpoint / "reverse_audit.json"
    if path.exists():
        audit = json.loads(path.read_text())
    else:
        transport, engine = await open_engine(args.stockfish)
        audit = {}
        try:
            for depth in reversed(DEPTHS):
                result = await measure(engine, audit_job, depth, pilots[audit_job["pilot_id"]])
                if result["quality"] != ready[key(audit_job, depth)]["quality"]:
                    raise ValueError(f"{key(audit_job, depth)}: ters sıra skorları değişti.")
                audit[str(depth)] = result
                print(f"Ters sıra denetimi | {key(audit_job, depth)}", flush=True)
            await engine.quit()
        finally:
            transport.close()
        write_json(path, audit)
    for depth in DEPTHS:
        if audit[str(depth)]["quality"] != ready[key(audit_job, depth)]["quality"]:
            raise ValueError(f"{key(audit_job, depth)}: kayıtlı sıra denetimi uyuşmuyor.")
    return ready


def output(folder, name, rows):
    write_csv(folder / f"{name}.csv", list(rows[0]), rows)


def export(args, jobs, ready, elapsed):
    positions, moves, overlap = [], [], []
    counts = {}
    for job in jobs:
        base = {field: job[field] for field in ("pilot_id", "scenario", "status")}
        if job["status"] != "ok":
            continue
        sets = {}
        for depth in DEPTHS:
            search = ready[key(job, depth)]
            q = search["quality"]
            sets[depth] = members(q)
            counts[job["pilot_id"], job["scenario"], depth] = len(sets[depth])
            positions.append(base | {
                "depth": depth, "legal_count": q["legal_count"], "best_uci": q["best_uci"],
                "count_50": q["count_50"], "ratio_50": q["ratio_50"], "seconds": search["seconds"],
            })
            moves.extend(base | {"depth": depth, "in_50": move["uci"] in sets[depth]} | move for move in q["moves"])
        for left, right in combinations(DEPTHS, 2):
            overlap.append(base | {"from_depth": left, "to_depth": right, "count_from": len(sets[left]),
                                   "count_to": len(sets[right])} | compare(sets[left], sets[right]))

    changes = []
    for pilot_id in sorted({job["pilot_id"] for job in jobs}):
        for scenario in ("B", "C"):
            delta = {
                depth: counts[pilot_id, scenario, depth] - counts[pilot_id, "A", depth]
                for depth in DEPTHS
                if (pilot_id, "A", depth) in counts and (pilot_id, scenario, depth) in counts
            }
            for depth in DEPTHS:
                value = delta.get(depth)
                reference = delta.get(22)
                changes.append({"pilot_id": pilot_id, "comparison": f"A→{scenario}", "depth": depth,
                                "delta_50": value, "sign": sign(value) if value is not None else None,
                                "sign_matches_depth22": sign(value) == sign(reference)
                                if value is not None and reference is not None else None})

    summary = []
    for left, right in combinations(DEPTHS, 2):
        values = [row for row in overlap if (row["from_depth"], row["to_depth"]) == (left, right)]
        jaccard = [row["jaccard"] for row in values]
        summary.append({"from_depth": left, "to_depth": right, "positions": len(values),
                        "jaccard_mean": mean(jaccard), "jaccard_median": median(jaccard),
                        "jaccard_min": min(jaccard), "identical_sets": sum(row["same_set"] for row in values),
                        "equal_counts": sum(row["count_from"] == row["count_to"] for row in values)})

    for name, rows in (("positions", positions), ("moves", moves), ("overlap", overlap),
                       ("changes", changes), ("summary", summary)):
        output(args.output, name, rows)
    write_report(args, jobs, positions, moves, changes, summary, elapsed)


def write_report(args, jobs, positions, moves, changes, summary, elapsed):
    def tr(value):
        return f"{value:.3f}".replace(".", ",")

    report = [
        "# Stockfish arama derinliği ve kaliteli hamle kümesi",
        "",
        f"Tohum {SEED} ile seçilen {len(jobs)//3} pilot takasında {len(positions)//len(DEPTHS)} yasal kök konumu, "
        f"{len(positions)} ayrı arama ve {len(moves)} hamle skoru kaydedildi. "
        f"{sum(job['status'] == 'missing' for job in jobs)} senaryo eksik ve "
        f"{sum(job['status'] == 'terminal' for job in jobs)} kök yasal hamlesizdi. "
        "Bu konumlar manifestte korunur ve küme karşılaştırmasına girmez.",
        "",
        "Sabit bir konumda iki derinliğin 50 CP kümeleri karşılaştırıldı. Jaccard, ortak hamlelerin sayısının "
        "iki kümenin birleşimindeki hamle sayısına oranıdır. 1 değeri bire bir aynı üyeliği gösterir. "
        "22, karşılaştırmanın en derin bütçesidir. Bütün sonuçlar kökte sırası gelen oyuncuya aittir.",
        "",
        "| Derinlikler | Konum | Ort. Jaccard | Medyan | En düşük | Aynı küme | Aynı sayım |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for row in summary:
        report.append(
            f'| {row["from_depth"]} ve {row["to_depth"]} | {row["positions"]} | {tr(row["jaccard_mean"])} | '
            f'{tr(row["jaccard_median"])} | {tr(row["jaccard_min"])} | {row["identical_sets"]} | {row["equal_counts"]} |'
        )
    report += ["", "## Takas farkının yönü", "",
               "Her takasta 50 CP kümesinin B ve C sayısından A sayısı çıkarıldı. "
               "Artış, azalış ve eşitliğin 22 derinliğindeki yönüyle eşleşmesi aşağıdadır.", "",
               "| Kontrast | Derinlik | Yönü aynı | Geçerli takas |", "| --- | ---: | ---: | ---: |"]
    for comparison in ("A→B", "A→C"):
        for depth in DEPTHS[:-1]:
            valid = [row for row in changes if row["comparison"] == comparison and row["depth"] == depth
                     and row["sign_matches_depth22"] is not None]
            report.append(f'| {comparison} | {depth} | {sum(row["sign_matches_depth22"] for row in valid)} | {len(valid)} |')
    report += ["", "## Denetim ve süre", "",
               "Ölçülen d12 kök skorları sabit pilotla bire bir eşleşti. İlk uygun A kökü ters derinlik sırasında "
               "yeniden arandı ve dört sonuç süre alanı dışında bire bir eşleşti.", "",
               f"Bu çağrının duvar süresi {tr(elapsed/60)} dk. Dört ek denetim araması dâhildir. "
               "Yarım kalmış bir çağrı sürdürülürse duvar süresi son çağrıyı gösterir.", "",
               "Konumlar aynı takastan, takaslar aynı maçtan gelebilir. Bu sonuçlar kurulum denemesi ve "
               "örneklem betimlemesidir. Rakip dallarının kalite kararlılığı, maç sonuçları ve geniş örneklem "
               "bu koşuda ölçülmedi. Önceki pilot tabloları girdi olarak kullanıldı.", ""]
    (args.output / "report.md").write_text("\n".join(report), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results", type=Path, default=Path("results"))
    parser.add_argument("--output", type=Path, default=Path("results/depth_stability"))
    parser.add_argument("--stockfish", type=Path, default=Path("/usr/bin/stockfish"))
    parser.add_argument("--workers", type=positive_int, default=4)
    args = parser.parse_args()
    if digest(args.stockfish) != ENGINE_SHA:
        raise ValueError("Stockfish dosyası pilotta kullanılan yürütülebilir dosyayla aynı değil.")
    chosen = select(load_pilot(args.results))
    jobs = build_manifest(chosen)
    cfg = {
        "schema": SCHEMA, "python_chess": chess.__version__, "source_sha256": SOURCE_SHA,
        "engine_sha256": ENGINE_SHA, "seed": SEED, "per_event": PER_EVENT, "depths": list(DEPTHS),
        "threads_per_engine": THREADS, "hash_mb": HASH, "threshold_cp": THRESHOLD,
        "pilot_ids": [int(row["pilot_id"]) for row in chosen],
    }
    checkpoint = args.output / "checkpoint"
    cfg_path = checkpoint / "configuration.json"
    if cfg_path.exists() and json.loads(cfg_path.read_text()) != cfg:
        raise ValueError("Kontrol noktası farklı ayarlarla üretildi.")
    write_json(cfg_path, cfg)
    output(args.output, "manifest", jobs)
    start = perf_counter()
    ready = asyncio.run(run_searches(args, jobs, {int(r["pilot_id"]): r for r in chosen}, checkpoint))
    export(args, jobs, ready, perf_counter() - start)


if __name__ == "__main__":
    main()
