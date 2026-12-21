"""holo/chessrules.py — chess rules and a small opponent (no Qt here).

A position is (board, turn, castling, en_passant). The board is 64 characters,
index 0 = a8; capitals are White. A move is (from, to).
"""
from __future__ import annotations

import random

START = ("rnbqkbnr" "pppppppp" + "." * 32 + "PPPPPPPP" "RNBQKBNR", True, "KQkq", None)
VALUE = {"p": 100, "n": 320, "b": 330, "r": 500, "q": 900, "k": 0}
_STEPS = {"n": ((1, 2), (2, 1), (-1, 2), (-2, 1), (1, -2), (2, -1), (-1, -2), (-2, -1)),
          "k": ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1))}
_RAYS = {"b": ((1, 1), (1, -1), (-1, 1), (-1, -1)), "r": ((1, 0), (-1, 0), (0, 1), (0, -1))}
_RAYS["q"] = _RAYS["b"] + _RAYS["r"]


def _on(f, r):
    return 0 <= f < 8 and 0 <= r < 8


def attacked(board: str, sq: int, by_white: bool) -> bool:
    f, r = sq % 8, sq // 8
    mine = (lambda c: c.upper()) if by_white else (lambda c: c)
    back = 1 if by_white else -1                       # White pawns attack upward (towards row 0)
    for df in (-1, 1):
        if _on(f + df, r + back) and board[(r + back) * 8 + f + df] == mine("p"):
            return True
    for kind in ("n", "k"):
        for df, dr in _STEPS[kind]:
            if _on(f + df, r + dr) and board[(r + dr) * 8 + f + df] == mine(kind):
                return True
    for kind in ("b", "r"):
        for df, dr in _RAYS[kind]:
            x, y = f + df, r + dr
            while _on(x, y):
                c = board[y * 8 + x]
                if c != ".":
                    if c in (mine(kind), mine("q")):
                        return True
                    break
                x, y = x + df, y + dr
    return False


def _pseudo(pos):
    board, white, castling, ep = pos
    for sq, c in enumerate(board):
        if c == "." or c.isupper() != white:
            continue
        f, r, kind = sq % 8, sq // 8, c.lower()
        if kind == "p":
            d = -1 if white else 1
            if _on(f, r + d) and board[(r + d) * 8 + f] == ".":
                yield sq, (r + d) * 8 + f
                if r == (6 if white else 1) and board[(r + 2 * d) * 8 + f] == ".":
                    yield sq, (r + 2 * d) * 8 + f
            for df in (-1, 1):
                if _on(f + df, r + d):
                    to = (r + d) * 8 + f + df
                    if to == ep or (board[to] != "." and board[to].isupper() != white):
                        yield sq, to
            continue
        if kind in _STEPS:
            for df, dr in _STEPS[kind]:
                if _on(f + df, r + dr):
                    to = (r + dr) * 8 + f + df
                    if board[to] == "." or board[to].isupper() != white:
                        yield sq, to
        else:
            for df, dr in _RAYS[kind]:
                x, y = f + df, r + dr
                while _on(x, y):
                    to = y * 8 + x
                    if board[to] != ".":
                        if board[to].isupper() != white:
                            yield sq, to
                        break
                    yield sq, to
                    x, y = x + df, y + dr
        if kind == "k" and sq == (60 if white else 4) and not attacked(board, sq, not white):
            king, queen = ("K", "Q") if white else ("k", "q")
            rook = "R" if white else "r"
            if (king in castling and board[sq + 1: sq + 3] == ".." and board[sq + 3] == rook
                    and not attacked(board, sq + 1, not white)):
                yield sq, sq + 2
            if (queen in castling and board[sq - 3: sq] == "..." and board[sq - 4] == rook
                    and not attacked(board, sq - 1, not white)):
                yield sq, sq - 2


def apply(pos, move):
    board, white, castling, ep = pos
    a, b = move
    cells = list(board)
    piece, kind = cells[a], cells[a].lower()
    cells[a], cells[b] = ".", piece
    new_ep = None
    if kind == "p":
        if b == ep:
            cells[b + (8 if white else -8)] = "."
        if abs(a - b) == 16:
            new_ep = (a + b) // 2
        if b // 8 in (0, 7):
            cells[b] = "Q" if white else "q"           # always a queen
    if kind == "k" and abs(a - b) == 2:
        rook_from, rook_to = (a + 3, a + 1) if b > a else (a - 4, a - 1)
        cells[rook_to], cells[rook_from] = cells[rook_from], "."
    for sq, right in ((60, "KQ"), (4, "kq"), (63, "K"), (56, "Q"), (7, "k"), (0, "q")):
        if sq in (a, b):
            castling = "".join(x for x in castling if x not in right)
    return "".join(cells), not white, castling, new_ep


def in_check(pos, white=None) -> bool:
    board, turn = pos[0], pos[1]
    white = turn if white is None else white
    king = board.find("K" if white else "k")
    return king >= 0 and attacked(board, king, not white)


def legal(pos) -> list:
    return [m for m in _pseudo(pos) if not in_check(apply(pos, m), pos[1])]


def status(pos) -> str:
    if not legal(pos):
        return "checkmate" if in_check(pos) else "stalemate"
    return "check" if in_check(pos) else ""


def score(board: str) -> int:
    """From White's side: material, plus a little for holding the middle."""
    total = 0
    for sq, c in enumerate(board):
        if c != ".":
            f, r = sq % 8, sq // 8
            centre = 12 - 2 * (abs(2 * f - 7) + abs(2 * r - 7)) if c.lower() in "pnb" else 0
            total += (1 if c.isupper() else -1) * (VALUE[c.lower()] + centre)
    return total


def _search(pos, depth, alpha, beta):
    if depth == 0:
        here = score(pos[0]) * (1 if pos[1] else -1)
        if here >= beta:
            return here
        alpha = max(alpha, here)
        moves = [m for m in legal(pos) if pos[0][m[1]] != "."]     # settle captures first
    else:
        moves = legal(pos)
        if not moves:
            return -100000 - depth if in_check(pos) else 0
    moves.sort(key=lambda m: -VALUE.get(pos[0][m[1]].lower(), 0))
    for m in moves:
        value = -_search(apply(pos, m), max(0, depth - 1), -beta, -alpha)
        if value >= beta:
            return value
        alpha = max(alpha, value)
    return alpha


def best_move(pos, depth: int = 2, rng=random):
    moves = legal(pos)
    if not moves:
        return None
    rng.shuffle(moves)
    return max(moves, key=lambda m: -_search(apply(pos, m), depth - 1, -1000000, 1000000))
