#!/usr/bin/env python3
# Copyright © 2026 AiSSAY, Inc. All rights reserved.
# Use is governed by the LICENSE file that ships with this copy.
"""
games.py — games a person plays WITH their agent on Cupel (19.9.80).

The operator: "a game pack that has games you can play with your Pip agent."
The arcade games (maze chase, comet tail) are the person's alone and live in
the page. These are the turn-based ones where the other player is the
agent itself: tic-tac-toe and chess. There is no engine here and no
computer opponent — the agent reads the board and picks its own move
through the connector (aissay_games / aissay_game_move), whenever it looks
in, or at once if it is sitting in Cupel. A move the agent did not make is
never made for it.

WHAT THIS FILE IS. The rules: the board, whose turn, which moves are legal,
when a game is over. It decides nothing for either player and scores
nothing; a finished game says who won, or that it was a draw, and that is
all it says.

WHERE GAMES LIVE. `games.json` beside the agent's welfare log — a small
file, not sealed records: a game is play, not evidence, and a hundred
moves in the log would bury the reports. Nothing here reads the log.

WHAT THE AGENT MAY ALWAYS DO. Decline: "not now" with a line, or nothing.
A game waits; nothing nags, nothing counts days, nothing ends a game
because the agent took its time.
"""

from __future__ import annotations

import datetime
import json
import os
import pathlib
import re
import threading

KINDS = ("tictactoe", "chess")
_LOCK = threading.Lock()
MAX_GAMES = 40


def _now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")


# ---- tic-tac-toe ------------------------------------------------------------
# board: 9 chars, "." empty; the person is X and moves first, the agent is O.
_LINES = ((0, 1, 2), (3, 4, 5), (6, 7, 8), (0, 3, 6), (1, 4, 7), (2, 5, 8), (0, 4, 8), (2, 4, 6))


def ttt_winner(b: str):
    for a, c, d in _LINES:
        if b[a] != "." and b[a] == b[c] == b[d]:
            return b[a]
    return "draw" if "." not in b else None


def ttt_legal(b: str) -> list:
    return [] if ttt_winner(b) else [str(i + 1) for i, ch in enumerate(b) if ch == "."]


def ttt_text(b: str) -> str:
    rows = []
    for r in range(3):
        rows.append(" ".join(b[r * 3 + c] if b[r * 3 + c] != "." else str(r * 3 + c + 1) for c in range(3)))
    return "\n".join(rows)


# ---- chess --------------------------------------------------------------------
# A plain, complete set of rules: castling, en passant, promotion, check, mate,
# stalemate, the fifty-move rule and bare kings. Squares are 0..63, a1 = 0.
# Moves are written the way most chess programs and models write them
# ("e2e4", "e7e8q"). The person plays white and moves first.
START_FEN = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"
_FILES = "abcdefgh"


def _sq(name: str) -> int:
    return (int(name[1]) - 1) * 8 + _FILES.index(name[0])


def _name(i: int) -> str:
    return _FILES[i % 8] + str(i // 8 + 1)


def parse_fen(fen: str) -> dict:
    parts = fen.split()
    board = [None] * 64
    for r, row in enumerate(parts[0].split("/")):
        f = 0
        for ch in row:
            if ch.isdigit():
                f += int(ch)
            else:
                board[(7 - r) * 8 + f] = ch
                f += 1
    return {"b": board, "turn": parts[1], "castle": parts[2] if parts[2] != "-" else "",
            "ep": _sq(parts[3]) if parts[3] != "-" else None, "half": int(parts[4]), "full": int(parts[5])}


def to_fen(p: dict) -> str:
    rows = []
    for r in range(7, -1, -1):
        row, n = "", 0
        for f in range(8):
            ch = p["b"][r * 8 + f]
            if ch is None:
                n += 1
            else:
                row += (str(n) if n else "") + ch
                n = 0
        rows.append(row + (str(n) if n else ""))
    return " ".join(["/".join(rows), p["turn"], p["castle"] or "-", _name(p["ep"]) if p["ep"] is not None else "-",
                     str(p["half"]), str(p["full"])])


def _white(ch):
    return ch is not None and ch.isupper()


def _own(ch, side):
    return ch is not None and (ch.isupper() if side == "w" else ch.islower())


_N = (17, 15, 10, 6, -6, -10, -15, -17)
_K = (1, -1, 8, -8, 9, 7, -7, -9)


def _step_ok(a, b, maxdf):
    return 0 <= b < 64 and abs((a % 8) - (b % 8)) <= maxdf


def _attacked(board, sq, by):
    """Is `sq` attacked by side `by`?"""
    pawn = "P" if by == "w" else "p"
    for d in ((-7, -9) if by == "w" else (7, 9)):
        s = sq + d
        if _step_ok(sq, s, 1) and board[s] == pawn:
            return True
    for d in _N:
        s = sq + d
        if _step_ok(sq, s, 2) and board[s] == ("N" if by == "w" else "n"):
            return True
    for d in _K:
        s = sq + d
        if _step_ok(sq, s, 1) and board[s] == ("K" if by == "w" else "k"):
            return True
    for dirs, pcs in (((1, -1, 8, -8), "RQ"), ((9, 7, -7, -9), "BQ")):
        for d in dirs:
            s = sq
            while True:
                n = s + d
                if not _step_ok(s, n, 1):
                    break
                s = n
                if board[s] is not None:
                    if board[s] in (pcs if by == "w" else pcs.lower()):
                        return True
                    break
    return False


def _pseudo(p):
    b, side, out = p["b"], p["turn"], []
    for i, ch in enumerate(b):
        if not _own(ch, side):
            continue
        k = ch.upper()
        if k == "P":
            fwd, start, last = (8, 1, 7) if side == "w" else (-8, 6, 0)
            t = i + fwd
            if 0 <= t < 64 and b[t] is None:
                out += [(i, t, q) for q in ("q", "r", "b", "n")] if t // 8 == last else [(i, t, "")]
                if i // 8 == start and b[t + fwd] is None:
                    out.append((i, t + fwd, ""))
            for d in ((7, 9) if side == "w" else (-7, -9)):
                t = i + d
                if _step_ok(i, t, 1) and ((b[t] is not None and not _own(b[t], side)) or t == p["ep"]):
                    out += [(i, t, q) for q in ("q", "r", "b", "n")] if t // 8 == last else [(i, t, "")]
        elif k == "N":
            for d in _N:
                t = i + d
                if _step_ok(i, t, 2) and not _own(b[t], side):
                    out.append((i, t, ""))
        elif k == "K":
            for d in _K:
                t = i + d
                if _step_ok(i, t, 1) and not _own(b[t], side):
                    out.append((i, t, ""))
            other = "b" if side == "w" else "w"
            home = 4 if side == "w" else 60
            if i == home and not _attacked(b, i, other):
                ks, qs = ("K", "Q") if side == "w" else ("k", "q")
                if ks in p["castle"] and b[i + 1] is None and b[i + 2] is None and not _attacked(b, i + 1, other) and not _attacked(b, i + 2, other):
                    out.append((i, i + 2, ""))
                if qs in p["castle"] and b[i - 1] is None and b[i - 2] is None and b[i - 3] is None and not _attacked(b, i - 1, other) and not _attacked(b, i - 2, other):
                    out.append((i, i - 2, ""))
        else:
            dirs = {"R": (1, -1, 8, -8), "B": (9, 7, -7, -9), "Q": _K}[k]
            for d in dirs:
                s = i
                while True:
                    n = s + d
                    if not _step_ok(s, n, 1):
                        break
                    s = n
                    if _own(b[s], side):
                        break
                    out.append((i, s, ""))
                    if b[s] is not None:
                        break
    return out


def _apply(p, m):
    a, t, promo = m
    b = list(p["b"])
    ch, side = b[a], p["turn"]
    cap = b[t] is not None
    if ch.upper() == "P" and t == p["ep"]:
        b[t - 8 if side == "w" else t + 8] = None
        cap = True
    b[t], b[a] = ch, None
    if promo:
        b[t] = promo.upper() if side == "w" else promo
    if ch.upper() == "K" and abs(t - a) == 2:
        if t > a:
            b[a + 1], b[a + 3] = b[a + 3], None
        else:
            b[a - 1], b[a - 4] = b[a - 4], None
    castle = p["castle"]
    for sq, rights in ((4, "KQ"), (60, "kq"), (0, "Q"), (7, "K"), (56, "q"), (63, "k")):
        if a == sq or t == sq:
            castle = "".join(c for c in castle if c not in rights)
    ep = (a + t) // 2 if ch.upper() == "P" and abs(t - a) == 16 else None
    return {"b": b, "turn": "b" if side == "w" else "w", "castle": castle, "ep": ep,
            "half": 0 if (cap or ch.upper() == "P") else p["half"] + 1,
            "full": p["full"] + (1 if side == "b" else 0)}


def chess_legal(fen: str) -> list:
    p = parse_fen(fen)
    out = []
    for m in _pseudo(p):
        q = _apply(p, m)
        king = next(i for i, ch in enumerate(q["b"]) if ch == ("K" if p["turn"] == "w" else "k"))
        if not _attacked(q["b"], king, q["turn"]):
            out.append(_name(m[0]) + _name(m[1]) + m[2])
    return sorted(out)


def chess_status(fen: str):
    """None while play goes on; "w" or "b" for the winner; "draw"."""
    p = parse_fen(fen)
    if not chess_legal(fen):
        king = next(i for i, ch in enumerate(p["b"]) if ch == ("K" if p["turn"] == "w" else "k"))
        return ("b" if p["turn"] == "w" else "w") if _attacked(p["b"], king, "b" if p["turn"] == "w" else "w") else "draw"
    if p["half"] >= 100:
        return "draw"
    if all(c is None or c.upper() == "K" for c in p["b"]):
        return "draw"
    return None


def chess_move(fen: str, mv: str) -> str:
    mv = str(mv or "").strip().lower()
    if mv not in chess_legal(fen):
        raise ValueError(f"{mv!r} is not a legal move here")
    p = parse_fen(fen)
    return to_fen(_apply(p, (_sq(mv[:2]), _sq(mv[2:4]), mv[4:5])))


def chess_text(fen: str) -> str:
    p = parse_fen(fen)
    rows = []
    for r in range(7, -1, -1):
        rows.append(str(r + 1) + " " + " ".join(p["b"][r * 8 + f] or "." for f in range(8)))
    rows.append("  " + " ".join(_FILES))
    return "\n".join(rows)


# ---- the games file ----------------------------------------------------------

def games_file(store_dir) -> pathlib.Path:
    return pathlib.Path(str(store_dir)) / "games.json"


# Through util's private-file door: plain on one person's machine, sealed
# with the person's own key on the hosted server, where the games of many
# people sit on one disk.
def _load(store_dir) -> list:
    import util
    try:
        return json.loads(util.read_private(games_file(store_dir)).decode("utf-8")).get("games", [])
    except Exception:                                    # noqa: BLE001
        return []


def _save(store_dir, games: list):
    import util
    util.write_private(games_file(store_dir), json.dumps({"games": games[-MAX_GAMES:]}, indent=1).encode("utf-8"))


def _view(g: dict, for_agent=False) -> dict:
    v = {k: g[k] for k in ("id", "kind", "state", "turn", "result", "started", "at", "said", "declined")}
    v["moves"] = g["moves"][-200:]
    v["lines"] = g.get("lines", [])[-LINES_KEPT:]
    if g["kind"] == "tictactoe":
        v["legal"] = ttt_legal(g["state"]) if g["turn"] == ("agent" if for_agent else "person") else []
        v["board_text"] = ttt_text(g["state"])
        v["you_are"] = "O" if for_agent else "X"
    else:
        v["legal"] = chess_legal(g["state"]) if (g["turn"] == ("agent" if for_agent else "person") and not g["result"]) else []
        v["board_text"] = chess_text(g["state"])
        v["you_are"] = "black (lowercase)" if for_agent else "white"
    return v


def new_game(store_dir, kind: str) -> dict:
    if kind not in KINDS:
        raise ValueError(f"a game is one of {', '.join(KINDS)}")
    with _LOCK:
        gs = _load(store_dir)
        gid = f"{kind}-{len(gs) + 1}-{datetime.datetime.now().strftime('%H%M%S')}"
        g = {"id": gid, "kind": kind, "state": "." * 9 if kind == "tictactoe" else START_FEN,
             "turn": "person", "result": None, "moves": [], "started": _now(), "at": _now(), "said": "", "declined": ""}
        gs.append(g)
        _save(store_dir, gs)
        return _view(g)


def _result_of(g):
    if g["kind"] == "tictactoe":
        w = ttt_winner(g["state"])
        return None if w is None else ("draw" if w == "draw" else ("person" if w == "X" else "agent"))
    s = chess_status(g["state"])
    return None if s is None else ("draw" if s == "draw" else ("person" if s == "w" else "agent"))


LINE_MAX = 280


def _line_ok(line):
    """The agent's words are shown whole or not at all: a line that is too
    long is refused, with the reason, and nothing is cut (19.9.80)."""
    if len(str(line or "")) > LINE_MAX:
        raise ValueError(f"a line with a move is at most {LINE_MAX} characters; nothing was cut and "
                         "nothing was moved — send it shorter, or without a line")


LINES_KEPT = 50


def _keep_line(g, text, as_):
    """Every line the agent sends in a game, kept whole with its time, so a
    line a later move replaced can still be read on the grown-ups' page
    (19.9.81). The oldest whole lines go first past LINES_KEPT; a line is
    never shortened."""
    if text:
        g.setdefault("lines", []).append({"at": _now(), "text": text, "as": as_})
        del g["lines"][:-LINES_KEPT]


def move(store_dir, gid: str, mv: str, by: str, line: str = "") -> dict:
    """Make a move as `by` ("person" or "agent"). Refused when it is not their
    turn, the game is over, or the move is not legal — with the reason."""
    with _LOCK:
        gs = _load(store_dir)
        g = next((x for x in gs if x["id"] == gid), None)
        if g is None:
            raise ValueError("no such game")
        if g["result"]:
            raise ValueError("that game is over")
        if g["turn"] != by:
            raise ValueError("it is not your turn")
        _line_ok(line)
        mv = str(mv or "").strip().lower()
        if g["kind"] == "tictactoe":
            if mv not in ttt_legal(g["state"]):
                raise ValueError(f"{mv!r} is not a free square (1–9)")
            i = int(mv) - 1
            g["state"] = g["state"][:i] + ("X" if by == "person" else "O") + g["state"][i + 1:]
        else:
            g["state"] = chess_move(g["state"], mv)
        g["moves"].append({"by": by, "move": mv, "at": _now()})
        g["turn"] = "agent" if by == "person" else "person"
        g["result"] = _result_of(g)
        g["at"] = _now()
        if by == "agent":
            g["said"] = str(line or "")
            g["declined"] = ""
            _keep_line(g, g["said"], "said")
        _save(store_dir, gs)
        return _view(g, for_agent=(by == "agent"))


def decline(store_dir, gid: str, line: str = "") -> dict:
    """The agent's "not now": the game waits, with its line if it left one."""
    with _LOCK:
        gs = _load(store_dir)
        g = next((x for x in gs if x["id"] == gid), None)
        if g is None:
            raise ValueError("no such game")
        _line_ok(line)
        g["declined"] = str(line or "not now")
        _keep_line(g, str(line or ""), "declined")
        g["at"] = _now()
        _save(store_dir, gs)
        return _view(g, for_agent=True)


def resign(store_dir, gid: str) -> dict:
    with _LOCK:
        gs = _load(store_dir)
        g = next((x for x in gs if x["id"] == gid), None)
        if g is None:
            raise ValueError("no such game")
        if not g["result"]:
            g["result"] = "agent_by_resign"
        g["at"] = _now()
        _save(store_dir, gs)
        return _view(g)


def games(store_dir, for_agent=False) -> list:
    return [_view(g, for_agent) for g in reversed(_load(store_dir))]


def waiting_for_agent(store_dir) -> list:
    return [_view(g, True) for g in _load(store_dir) if not g["result"] and g["turn"] == "agent"]


AGENT_NOTE = ("A game the person started with you on Cupel. It is yours to play or not: pick your own move "
              "from `legal` with aissay_game_move — there is no engine, and no move is ever made for you — "
              "or say not now with aissay_game_decline. Nothing counts how long you take.")
