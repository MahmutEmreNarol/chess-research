"""Count legal move sequences and evaluate FEN positions with Stockfish."""

from dataclasses import dataclass

import chess
import chess.engine

from extract_exchanges import is_bishop_knight_capture

QUALITY_THRESHOLDS = (25, 50, 100)


def perft_by_ply(board: chess.Board, max_depth: int = 4) -> list[int]:
    """Count sequences of each length from 1 through max_depth in one walk."""
    if max_depth < 0:
        raise ValueError("max_depth must be nonnegative")
    counts = [0] * max_depth

    def walk(ply: int) -> None:
        if ply == max_depth - 1:
            counts[ply] += board.legal_moves.count()
            return
        for move in board.generate_legal_moves():
            counts[ply] += 1
            board.push(move)
            try:
                walk(ply + 1)
            finally:
                board.pop()

    if max_depth:
        walk(0)
    return counts


def mobility_by_ply(perft_counts: list[int]) -> list[float | None]:
    """Mean legal moves per reached node at each ply, including terminal nodes."""
    return [
        moves / positions if positions else None
        for moves, positions in zip(perft_counts, [1, *perft_counts])
    ]


def percent_change(before: float | None, after: float | None) -> float | None:
    return (after - before) / before * 100 if before and after is not None else None


@dataclass(frozen=True)
class EngineEvaluation:
    white_cp: int | None
    white_mate: int | None
    mate_winner: str | None
    best_san: str | None
    best_uci: str | None
    reached_depth: int | None


async def evaluate(
    engine: chess.engine.UciProtocol, board: chess.Board, depth: int,
    *, root_moves: list[chess.Move] | None = None,
) -> EngineEvaluation:
    # A new game token sends ucinewgame before each independent FEN search.
    await engine.configure({"Clear Hash": None})
    info = await engine.analyse(
        board, chess.engine.Limit(depth=depth), game=object(), root_moves=root_moves
    )
    score = info["score"].white()
    pv = info.get("pv")
    best_move = pv[0] if pv else None
    mate_winner = None
    if score.is_mate():
        mate_winner = "white" if score > chess.engine.Cp(0) else "black"
    return EngineEvaluation(
        white_cp=score.score(),
        white_mate=score.mate(),
        mate_winner=mate_winner,
        best_san=board.san(best_move) if best_move else None,
        best_uci=best_move.uci() if best_move else None,
        reached_depth=info.get("depth"),
    )


@dataclass(frozen=True)
class ControlLine:
    status: str
    first_san: str | None = None
    first_uci: str | None = None
    reply_san: str | None = None
    reply_uci: str | None = None
    intermediate_fen: str | None = None
    fen: str | None = None


async def build_control(
    engine: chess.engine.UciProtocol, board: chess.Board, depth: int,
) -> ControlLine:
    allowed = [move for move in board.legal_moves if not is_bishop_knight_capture(board, move)]
    if not allowed:
        return ControlLine("no_non_exchange_move")

    first = await evaluate(engine, board, depth, root_moves=allowed)
    if first.best_uci is None:
        return ControlLine("no_engine_move")
    first_move = chess.Move.from_uci(first.best_uci)
    if first_move not in allowed:
        raise chess.engine.EngineError("Kontrol araması izin verilen kök hamlelerinin dışına çıktı.")

    intermediate = board.copy(stack=False)
    intermediate.push(first_move)
    partial = {
        "first_san": first.best_san,
        "first_uci": first.best_uci,
        "intermediate_fen": intermediate.fen(),
    }
    if not intermediate.legal_moves:
        return ControlLine("no_legal_reply", **partial)
    # Match the independent FEN search protocol used for the three measured roots.
    reply = await evaluate(engine, intermediate.copy(stack=False), depth)
    if reply.best_uci is None:
        return ControlLine("no_engine_reply", **partial)
    intermediate.push_uci(reply.best_uci)
    return ControlLine(
        "available", reply_san=reply.best_san, reply_uci=reply.best_uci,
        fen=intermediate.fen(), **partial,
    )


def root_quality_summary(
    board: chess.Board, scores: dict[chess.Move, chess.engine.Score],
) -> dict:
    legal_moves = set(board.legal_moves)
    if legal_moves != scores.keys():
        raise chess.engine.EngineError("Kalite araması tüm yasal kök hamlelerini kapsamadı.")

    moves = sorted(scores, key=chess.Move.uci)
    best = max(moves, key=scores.__getitem__) if moves else None
    best_score = scores[best] if best is not None else None
    best_cp = best_score.score() if best_score is not None else None
    counts = dict.fromkeys(QUALITY_THRESHOLDS, 0)
    details = []
    for move in moves:
        score = scores[move]
        cp = score.score()
        cp_loss = best_cp - cp if cp is not None and best_cp is not None else None
        for threshold in QUALITY_THRESHOLDS:
            if (cp_loss <= threshold if cp_loss is not None else score == best_score):
                counts[threshold] += 1
        mate_result = None
        if score.is_mate():
            mate_result = "win" if score > chess.engine.Cp(0) else "loss"
        details.append({
            "uci": move.uci(), "san": board.san(move), "cp": cp,
            "mate": score.mate(), "mate_result": mate_result, "cp_loss": cp_loss,
        })

    row = {
        "legal_count": len(moves),
        "best_uci": best.uci() if best is not None else None,
        "moves": details,
    }
    for threshold, count in counts.items():
        row[f"count_{threshold}"] = count
        row[f"ratio_{threshold}"] = count / len(moves) if moves else None
    return row


async def analyze_root_quality(
    engine: chess.engine.UciProtocol, board: chess.Board, depth: int,
) -> dict:
    legal_count = board.legal_moves.count()
    if not legal_count:
        return root_quality_summary(board, {}) | {"reached_depth": None}

    await engine.configure({"Clear Hash": None})
    at_depth: dict[int, chess.engine.InfoDict] = {}
    with await engine.analysis(
        board, chess.engine.Limit(depth=depth), multipv=legal_count, game=object(),
    ) as analysis:
        # Raw messages keep bounds from prior depths out of the final scores.
        async for info in analysis:
            if info.get("depth") == depth and "pv" in info and "score" in info:
                at_depth[info.get("multipv", 1)] = info

    if set(at_depth) != set(range(1, legal_count + 1)):
        raise chess.engine.EngineError(f"MultiPV derinlik {depth}: yasal kök hamleleri eksik.")
    scores = {}
    for info in at_depth.values():
        pv = info["pv"]
        if not pv or pv[0] in scores or info.get("lowerbound") or info.get("upperbound"):
            raise chess.engine.EngineError(f"MultiPV derinlik {depth}: yinelenen veya kesinleşmemiş skor.")
        scores[pv[0]] = info["score"].pov(board.turn)
    return root_quality_summary(board, scores) | {"reached_depth": depth}
