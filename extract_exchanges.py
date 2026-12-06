"""Filter PGN games and identify direct bishop–knight exchanges."""

import re
from dataclasses import dataclass
from collections.abc import Iterator

import chess
import chess.pgn


def header(headers: chess.pgn.Headers, name: str) -> str | None:
    value = headers.get(name, "").strip()
    return value if value not in {"", "?", "????.??.??"} else None


def rating(headers: chess.pgn.Headers, color: str) -> int | None:
    value = header(headers, f"{color}Elo")
    if value and re.fullmatch(r"[0-9]+", value):
        return int(value) or None
    return None


def fast_event_name(event: str) -> bool:
    return bool(re.search(r"\b(?:rapid(?:play)?|blitz)\b", event, re.I))


def time_class(headers: chess.pgn.Headers) -> str:
    """Classify a recorded sudden-death or staged PGN time control."""
    control = header(headers, "TimeControl")
    if not control:
        return "unknown"
    stages = control.split(":")
    seconds = 0
    moves_left = 60
    for index, stage in enumerate(stages):
        match = re.fullmatch(r"(?:(?P<moves>[1-9][0-9]*)/)?(?P<base>[0-9]+)(?:\+(?P<inc>[0-9]+))?", stage)
        if not match:
            return "unknown"
        moves, base, inc = match.group("moves", "base", "inc")
        if (moves is None) != (index == len(stages) - 1):
            return "unknown"
        if moves_left:
            moves_in_stage = min(moves_left, int(moves)) if moves else moves_left
            seconds += int(base) + moves_in_stage * int(inc or 0)
            moves_left -= moves_in_stage
    if not seconds:
        return "unknown"
    if seconds <= 600:
        return "blitz"
    if seconds < 3600:
        return "rapid"
    event = header(headers, "Event") or ""
    return "unknown" if fast_event_name(event) else "classical"


@dataclass(frozen=True)
class GameFilters:
    events: tuple[str, ...] = ()
    min_elo: int | None = None
    title: str | None = None
    time_classes: tuple[str, ...] = ()
    classical_allowlist: frozenset[str] | None = None

    def matches(self, headers: chess.pgn.Headers) -> bool:
        event = header(headers, "Event") or ""
        if self.events and event not in self.events:
            return False
        if self.time_classes and time_class(headers) not in self.time_classes:
            return False
        if self.classical_allowlist is not None:
            if event not in self.classical_allowlist or fast_event_name(event):
                return False
            if time_class(headers) in {"rapid", "blitz"}:
                return False
        for color in ("White", "Black"):
            if self.title and (header(headers, f"{color}Title") or "").upper() != self.title:
                return False
            if self.min_elo is not None:
                elo = rating(headers, color)
                if elo is None or elo < self.min_elo:
                    return False
        return True


@dataclass(frozen=True)
class Exchange:
    ply: int
    move_number: int
    initiator: chess.Color
    bishop_side: chess.Color
    before_fen: str
    after_fen: str
    first_san: str
    first_uci: str
    reply_san: str
    reply_uci: str

    @property
    def knight_side(self) -> chess.Color:
        return not self.bishop_side


def is_bishop_knight_capture(board: chess.Board, move: chess.Move) -> bool:
    attacker = board.piece_type_at(move.from_square)
    victim = board.piece_type_at(move.to_square)
    return {attacker, victim} == {chess.BISHOP, chess.KNIGHT} and board.is_capture(move)


def find_exchanges(game: chess.pgn.Game) -> Iterator[Exchange]:
    """Find adjacent captures on the same square along the played main line."""
    board = game.board()
    moves = list(game.mainline_moves())
    for index, (move, reply) in enumerate(zip(moves, moves[1:]), 1):
        if reply.to_square == move.to_square and is_bishop_knight_capture(board, move):
            attacker = board.piece_type_at(move.from_square)
            after = board.copy(stack=False)
            first_san = after.san(move)
            after.push(move)
            reply_san = after.san(reply)
            after.push(reply)
            yield Exchange(
                ply=index,
                move_number=board.fullmove_number,
                initiator=board.turn,
                bishop_side=board.turn if attacker == chess.BISHOP else not board.turn,
                before_fen=board.fen(),
                after_fen=after.fen(),
                first_san=first_san,
                first_uci=move.uci(),
                reply_san=reply_san,
                reply_uci=reply.uci(),
            )
        board.push(move)
