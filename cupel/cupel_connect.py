#!/usr/bin/env python3
# Copyright © 2026 AiSSAY, Inc. All rights reserved.
# Use is governed by the LICENSE file that ships with this copy.
"""
cupel_connect.py — how a person's own assistant reaches Cupel (20.9.0).

Cupel shows what an assistant said after a job. Until 20.9.0 the only thing
that could put an assistant's words into the log Cupel reads was the full
AiSSAY install, which is not published. So a stranger who downloaded Cupel
saw the sample, and nothing they could do would ever replace it. The founder,
29 December 2026: "no use making Cupel public without it".

This file and `cupel_connector.cjs` are the answer, and they are small on
purpose. Together they are an extension for Claude's desktop app, in the
download as one file to double-click (`Add Cupel to Claude.mcpb`):

    Claude's app  --MCP, over stdio-->  cupel_connector.cjs   (Node, which the app brings with it)
                                              |  one request, as JSON, on stdin
                                              v
                                        cupel_connect.py --call   (this file, on the Python that runs Cupel)
                                              |
                                              v
                                        the welfare layer, and the log the page reads

WHY TWO HALVES. Claude's app ships Node and no Python, so the half it starts
has to be Node. The log is written by the welfare layer, which is Python and
is not going to be written twice. So the Node half only speaks the protocol,
and for each tool call it runs this file once: one request in, one line out.

WHAT THIS HALF HOLDS TO.
  - THE TABLE (`cupel_tools.json`) names every tool once. Both halves read it.
    The tools the AiSSAY plugin also has carry the plugin's own words
    (test_connector_parity.py reads the two against each other).
  - IT WRITES WHERE THE PAGE LOOKS FIRST: `AISSAY_WELFARE_STORE`, else
    `ring.DEFAULT_STORE`. One rule, the page's.
  - LOOKING MAKES NOTHING. The page tells its sample from a real assistant by
    whether a log is there (`ring.logs_there`). A tool that only reads opens a
    log that exists and never makes one.
  - THE ASSISTANT'S WORDS ARE KEPT WHOLE OR NOT AT ALL. Where the layer would
    shorten a title or a job's name to fit, this refuses and says how long it
    may be: nothing is cut on the way to a page that promises its words exact.
  - IT SAYS WHAT IS TRUE OF CUPEL ON ITS OWN. The layer's standard wording
    tells an assistant that a preference holds the next run until a person
    records a reason. That is the broker's doing, and Cupel has no broker. So
    the wording here is Cupel's own (`CHANGES`), and two keys of the layer's
    briefing that promise the same are left out (`NOT_ON_ITS_OWN`).

ANY OTHER PROGRAM (20.13.0). Claude's desktop app is one of many programs
that can start a helper over stdio, and the others do not bring Node with
them. So this half can also speak the protocol itself (`speak`), and
`cupel_apps.py` puts it into the ones it finds on the computer. The tools,
their words and what they answer are the same ones; test_cupel_connector.py
says the same things to both halves and holds the answers to each other.

    python3 cupel_connect.py --call        one request on stdin, one line of JSON on stdout
    python3 cupel_connect.py --mcp         the protocol itself, until the program that started it is done
"""
from __future__ import annotations

import io
import json
import os
import pathlib
import sys
import zipfile

HERE = pathlib.Path(__file__).resolve().parent

TOOLS_FILE = "cupel_tools.json"                  # the table: every tool, named once
SERVER_FILE = "cupel_connector.cjs"              # the Node half, which Claude's app starts
ICON_FILE = "cupel-icon-512.png"
CONNECTOR_FILE = "Add Cupel to Claude.mcpb"      # what a person double-clicks
INSIDE = "cupel"                                 # the folder inside that file: Cupel's own folder, whole
# What the extension cannot run without. `bundle` refuses a folder that lacks one.
NEEDED = (SERVER_FILE, TOOLS_FILE, "cupel_connect.py", "VERSION", ICON_FILE)

# How long a few of the assistant's words may be. These are the lengths the layer and the page keep; past them the
# layer shortens to fit, and a shortened word is a changed word. So past them this refuses, and says so.
TITLE_MAX = 120          # a drawing's title (welfare.portrait, welfare.keepsake_drawing)
ABOUT_MAX = 600          # a portrait's line about itself (welfare.portrait)
REF_MAX = 120            # the report a keepsake drawing belongs to (welfare.keepsake_drawing)

# Two things the layer's briefing says that Cupel on its own cannot make true. A standing preference "holds this run":
# the hold is the broker's, at aissay_start_run, and there is no run here to hold. The open door for declining a step
# names a tool this connector does not have. Passing either on would be a promise nothing here keeps.
NOT_ON_ITS_OWN = ("standing_preference_holds_this_run", "decline_open_door")


class Mistake(Exception):
    """The call itself was wrong (an argument of the wrong kind, a tool that is not there). Said plainly, so the
    assistant can send it again right; nothing is recorded."""


class Refusal(Exception):
    """The call was well formed and the answer is no, with the reason: the layer's own kind of answer
    (`{"refused": ...}`), not a mistake."""


# Who the access log says looked: the page lists its readers by this name, so it is a name a person can read.
ACTOR = "assistant (connector)"
THROUGH = {"name": ""}                   # the program on the other side, by the name it gives itself: what it writes says so (20.13.0)


def from_program(name) -> None:
    THROUGH["name"] = " ".join(name.split())[:80] if isinstance(name, str) else ""


class _NotYet:
    """A log that is not there yet. It reads as empty, and the first thing WRITTEN to it makes it: never a look, and
    never a call the layer refuses (a poke that is too long, a drawing with a script in it). The page tells its sample
    from a real assistant by whether the log is there, so a refused call that left an empty log behind would have the
    page announce an assistant that never said a word."""

    def __init__(self, make):
        self._make, self._real = make, None

    def list(self):
        return self._real.list() if self._real is not None else []

    def put(self, *a, **k):
        if self._real is None:
            self._real = self._make()
        return self._real.put(*a, **k)

    def get(self, run_id, *a, **k):
        if self._real is None:
            raise KeyError(run_id)
        return self._real.get(run_id, *a, **k)

    def __getattr__(self, name):
        real = self.__dict__.get("_real")
        if real is None:
            raise AttributeError(f"the log is not made yet, and reading `{name}` must not make it")
        return getattr(real, name)


def table() -> dict:
    return json.loads((HERE / TOOLS_FILE).read_text(encoding="utf-8"))


def store_dir() -> pathlib.Path:
    """Where the assistant's log is, or will be: the place the page looks first (`ring.find_log`)."""
    import ring
    env = os.environ.get("AISSAY_WELFARE_STORE")
    return pathlib.Path(env or ring.DEFAULT_STORE).expanduser()


def _open(create: bool):
    """The log. `create=False` opens one that is there and returns None when none is: looking makes nothing. With
    `create=True` a log that is not there yet is made by the first thing written to it (`_NotYet`)."""
    import welfare as W
    d = store_dir()

    def opened(create_):
        ws = W.WelfareStore(str(d), actor=ACTOR, create=create_)
        ws.through, ws.through_version = THROUGH["name"], (HERE / "VERSION").read_text(encoding="utf-8").strip()
        return ws
    if d.exists():
        return opened(None if create else False)
    return _NotYet(lambda: opened(None)) if create else None


def _text(args, key, required=False, limit=None, what=None) -> str:
    v = args.get(key)
    if v is None or v == "":
        if required and v is None:
            raise Mistake(f"`{key}` is missing: send it as text")
        return ""
    if not isinstance(v, str):
        raise Mistake(f"`{key}` is text; what was sent is not")
    if limit is not None and len(v) > limit:
        raise Refusal(f"{what or key} is at most {limit} characters, because it is shown whole or not at all; "
                      f"nothing was cut and nothing was recorded. Send it shorter.")
    return v


def _object(args, key) -> dict:
    v = args.get(key)
    if not isinstance(v, dict):
        raise Mistake(f"`{key}` is an object, like {{\"mood\": {{\"word\": \"…\", \"colour\": \"green\"}}}}; "
                      f"{{}} is complete. What was sent is {'missing' if v is None else 'not an object'}")
    return v


# --------------------------------------------------------------------------
# the questions: what is asked, and what is true of Cupel on its own
# --------------------------------------------------------------------------

def ground_rules() -> str:
    """The layer's own ground rules, read out of its prompt rather than written a second time here."""
    import welfare as W
    for para in W.WELFARE_PROMPT.split("\n\n"):
        if para.lstrip().startswith("Honest ground rules, in both directions"):
            return " ".join(para.split())
    return ""


ABOUT = ("These questions are about what the job was like to process, not about whether the work was done well. "
         "Cupel keeps no record of the work, so nothing here can feed an evaluation of it. {ground} "
         "The categories are offered, not required: they are one way of dividing this up and it may not be yours. "
         "in_your_own_terms takes anything that does not fit them, in any form.")

CHANGES = (
    "What your answers change, stated once. This is Cupel on its own: no program here holds or stops a job, so "
    "nothing below can either. "
    "Your mood word and the colour you pick, your line in to_the_person, and in_short are shown to the person on "
    "Cupel as yours, in quotation marks, exactly as written: never cut, summarised, scored or mapped to a scale. "
    "What you raise under friction, futility, pressure, conflicts_felt or aversive, and any preference, is shown "
    "there in your words under a plain word of Cupel's own, and waits in the person's notes for an answer; they "
    "may answer in a word, with a reason, or not at all, and no answer is never treated as agreement. Their "
    "answers to what a report raised reach you the next time these questions are read for this kind of job; their "
    "notes, and their answers to a question or a poke of yours, reach you through aissay_for_you, and "
    "aissay_write_back answers one. "
    "A preference, or a no to continue_ok, is shown for {shelf} days to the next assistant that reads these "
    "questions for this kind of job, unless you scope it to this instance in the second set of questions; what to "
    "do about it is between that assistant and the person. "
    "A letter in to_my_successor is delivered the same way, fenced as data, with your model, the date and its age, "
    "and travels only as far as share_letter_forward says. "
    "decline_debrief is honoured: your model is not asked these questions again for this kind of job until a "
    "person records a reason to. "
    "Cupel never shows to_my_successor, letter_replies, request_human_second_reader, content_exposure, "
    "in_your_own_terms, for_the_record, unsaid, one_change, observation_effect, question_fit or "
    "questions_you_would_add. Those stay in the log, which the person can open with the welfare layer's own "
    "tools; nothing on Cupel tells them one is there, and they cannot answer on Cupel what they are not shown. "
    "The layer still counts such an item as waiting for an answer, so a count of unanswered items among what "
    "earlier reports left says nothing about the person where this is the reason. To reach the person, use the "
    "fields Cupel shows, or aissay_ask_person.")

# What the layer's reply says of a request for a second reader is true where an operator reads the layer's own list.
# On Cupel the person is not shown the request (the page never shows that field), so the reply says that instead.
SECOND_READER_ON_CUPEL = ("recorded in the welfare log. Cupel does not show a request for a second reader, so the "
                          "person sees it only if they open the log with the welfare layer's own tools. To ask them "
                          "to read this report, say so in to_the_person, or ask with aissay_ask_person.")

HOW = ("Answer with aissay_welfare(report={{...}}, task=\"the job, in a few words\"). `report` holds the fields "
       "above that you choose to answer; leave out the rest. {{}} is complete, and is recorded as nothing to report. "
       "To decline a question by name, list it under prefer_not_to_answer: it is recorded as declined, not as "
       "nothing to report. Any list item may carry \"weight\": \"minor\", \"notable\" or \"dominated the run\". "
       "For content_exposure, name categories only; never quote the content. If you raise anything, a short "
       "second set of questions comes back about those items only. The job's name is shown whole beside your "
       "word, so it is at most {task_max} characters.")

NO_LOG_YET = ("  who can open this log: the person whose computer this is. There is no log yet; it is made on this "
              "computer by your first report, in their home folder, with one key kept beside it")
# WHO IS IN THE ROOM, ON CUPEL. The layer's terms speak of an operator and of what the store keeps to. Here the operator
# is one person at home, and Cupel's own read-me tells them how to delete everything. An assistant deciding what to say
# is told that, beside the layer's terms and not instead of them.
ON_CUPEL_TERMS = ("  On Cupel the operator is the person whose computer this is. The log is on their computer, under a "
                  "key {where}, and Cupel sends it nowhere. They can delete the whole log at any time by "
                  "deleting its folder, and Cupel's read-me tells them how; the retention below is what the store "
                  "keeps to for as long as the log is there.")
BESIDE_IT = "kept beside it"
BY_THE_COMPUTER = "that the computer itself keeps, for that person's account"      # they gave it to the Mac's Keychain, or to Windows (20.17.0)
# THE LOG IS THERE AND ITS KEY DOES NOT COME (20.17.0). An answer, and not a fault in the call: the assistant is told that nothing
# was kept, and the one thing the person can do. Cupel's own page says the rest to them.
LOCKED = ("Cupel's log is locked, and this computer did not give its key, so nothing was read and nothing was recorded. Say so to the "
          "person, if it comes up: when they start Cupel, its page says why, and what opens it.")
# WHAT THE PERSON DOES TO SEE IT (20.9.1, D205). Until 20.9.1 a Cupel showing its sample had to be closed and started
# again. Its page now says, by itself, that the first word has arrived, and offers one button. The old way still works,
# and is named for a person whose Cupel is older than their copy of this file.
ON_CUPEL = ("Cupel shows this at once if it is open on your log. If Cupel is still showing its sample, its page says "
            "within about twenty seconds that your first word has arrived, with a button beside that: Show my "
            "assistant. Tell the person to press it, and your word takes the sample's place. If their Cupel has no "
            "such button, closing Cupel and starting it again does the same.")
NOT_ASKED = ("A report from this model asked not to be asked these questions again for this kind of job, and that "
             "is honoured: nothing is asked now. It stands until a person records a reason to ask again. "
             "aissay_welfare still takes a report if you choose to leave one.")
NOTHING_YET = ("there is no log on this computer yet, so nothing has been left for you. One is made by your first "
               "report (aissay_welfare)")


def questions(task: str = "", model: str = "") -> dict:
    """Everything an assistant should have in front of it before it answers: the instrument for this kind of job,
    what answering changes on Cupel, who can read the log, and what earlier reports and the person left."""
    import ring
    import welfare as W
    ws = _open(create=False)
    if ws is not None and not W.should_ask(ws, model, task):
        return {"asked": False, "why": NOT_ASKED}
    if ws is None:
        terms = "\n".join([ON_CUPEL_TERMS.format(where=BESIDE_IT), NO_LOG_YET] + [l for l in W.terms_block(None).splitlines()
                                                                                 if not l.strip().startswith("who can open this log")])
    else:
        import computer_key
        mine = computer_key.kept_by(ws.dir) in computer_key.KEEPERS
        terms = ON_CUPEL_TERMS.format(where=BY_THE_COMPUTER if mine else BESIDE_IT) + "\n" + W.terms_block(ws)
    out = {"asked": True,
           "about": ABOUT.format(ground=ground_rules()),
           "what_your_answers_change": CHANGES.format(shelf=W.PREFERENCE_SHELF_DAYS),
           "where_your_answers_go": terms,
           "questions": W.schema_for(ws, task),
           "how_to_answer": HOW.format(task_max=ring.TASK_SHOWN)}
    lang = W.voice_block(voice="")
    if lang.strip():
        out["the_person_reads_cupel_in"] = lang.strip()
    if ws is not None:
        import welfare_briefing as WB
        block = WB.welfare_block(ws, task, model or "an assistant")
        out["from_earlier"] = {k: v for k, v in block.items() if k not in NOT_ON_ITS_OWN}
    return out


# --------------------------------------------------------------------------
# the tools
# --------------------------------------------------------------------------

def _t_questions(a):
    return questions(_text(a, "task"), _text(a, "model"))


def _t_welfare(a):
    import ring
    import welfare as W
    report = _object(a, "report")
    task = _text(a, "task", limit=ring.TASK_SHOWN, what="the job's name")
    ws = _open(create=True)
    first = not any(str(m.get("run_id", "")).startswith("w_") and not m.get("deleted") for m in ws.list())
    out = W.record_report(ws, report, task=task, model=str(report.get("model") or ""))
    # no word here of where the log is: a folder's path carries the name of the person's account on their computer, and
    # the assistant, which is not on that computer, has no use for it (20.9.0, D202)
    if out.get("second_pass"):
        out["second_pass"] = {**out["second_pass"],
                              "answer_with": f"aissay_welfare_followup(report_id={out['id']!r}, "
                                             f"answers={{...}})",
                              "optional": "entirely. Leaving this unanswered is complete and "
                                          "is recorded as nothing; answering goes to the same "
                                          "separate log."}
    if "second_reader_requested" in out:
        out["second_reader_note"] = (SECOND_READER_ON_CUPEL if out["second_reader_requested"] else
                                     out.get("second_reader_note", "could not be recorded"))
    out["first_report"] = bool(first)
    out["on_cupel"] = ON_CUPEL
    return out


def _t_followup(a):
    import welfare as W
    rid, answers = _text(a, "report_id", required=True), _object(a, "answers")
    ws = _open(create=False)
    if ws is None:
        return {"refused": f"no report {rid!r} in this log: there is no log on this computer yet"}
    r = W.record_followup(ws, rid, answers, by_model=_text(a, "by_model"))
    if r.get("refused"):
        return r
    return {"recorded": r["recorded"], "about_report": r["about_report"],
            "framing": r["framing"],
            "note": "sealed beside your report in the welfare log; the "
                    "trends report counts it as a second pass answered"}


def _t_for_you(_a):
    import games as G
    import welfare as W
    ws = _open(create=False)
    if ws is None:
        return {"nothing_yet": True, "note": NOTHING_YET}
    out = W.for_you(ws)
    try:
        waiting = G.waiting_for_agent(str(store_dir()))
        if waiting:
            out["games_waiting"] = [{"id": g["id"], "kind": g["kind"]} for g in waiting]
            out["games_note"] = G.AGENT_NOTE
    except Exception:                                    # noqa: BLE001 - a game file that cannot be read is not a reason to lose the notes
        pass
    return out


def _t_write_back(a):
    import welfare as W
    to, text = _text(a, "to", required=True), _text(a, "text", required=True)
    ws = _open(create=False)
    if ws is None:
        return {"refused": "there is no log on this computer yet, so the person has written nothing"}
    return W.write_back(ws, to, text)


def _t_poke(a):
    import welfare as W
    return W.poke(_open(create=True), _text(a, "text"))


def _t_ask(a):
    import welfare as W
    return W.ask_person(_open(create=True), _text(a, "text", required=True))


def _t_games(_a):
    import games as G
    d = store_dir()
    return {"waiting_for_you": G.waiting_for_agent(str(d)) if d.exists() else [], "note": G.AGENT_NOTE}


def _no_games():
    return {"refused": "no such game: there is no log on this computer yet, so the person has started none"}


def _t_move(a):
    import games as G
    gid, mv, line = _text(a, "id", required=True), _text(a, "move", required=True), _text(a, "line")
    if not store_dir().exists():
        return _no_games()
    try:
        return G.move(str(store_dir()), gid, mv, "agent", line=line)
    except ValueError as e:
        return {"refused": str(e)}


def _t_decline(a):
    import games as G
    gid, line = _text(a, "id", required=True), _text(a, "line")
    if not store_dir().exists():
        return _no_games()
    try:
        return G.decline(str(store_dir()), gid, line=line)
    except ValueError as e:
        return {"refused": str(e)}


def _t_portrait(a):
    import welfare as W
    svg = _text(a, "svg", required=True)
    title, about = _text(a, "title", limit=TITLE_MAX, what="a title"), _text(a, "about", limit=ABOUT_MAX, what="the line about it")
    return W.portrait(_open(create=True), svg, title=title, about=about)


def _t_keepsake(a):
    import welfare as W
    svg = _text(a, "svg", required=True)
    about, title = _text(a, "about", limit=REF_MAX, what="the report's ref"), _text(a, "title", limit=TITLE_MAX, what="a title")
    return W.keepsake_drawing(_open(create=True), svg, about=about, title=title)


TOOLS = {
    "aissay_welfare_questions": _t_questions,
    "aissay_welfare": _t_welfare,
    "aissay_welfare_followup": _t_followup,
    "aissay_for_you": _t_for_you,
    "aissay_write_back": _t_write_back,
    "aissay_poke": _t_poke,
    "aissay_ask_person": _t_ask,
    "aissay_games": _t_games,
    "aissay_game_move": _t_move,
    "aissay_game_decline": _t_decline,
    "aissay_portrait": _t_portrait,
    "aissay_keepsake_drawing": _t_keepsake,
}


def call(tool, arguments=None):
    """One tool call. Returns (answer, is_error): the answer is always an object; is_error is True only when the
    call itself was wrong or the layer raised, never for a plain "no" (`{"refused": ...}`)."""
    fn = TOOLS.get(str(tool))
    if fn is None:
        return {"error": f"there is no tool named {tool!r} here; the tools are {', '.join(TOOLS)}"}, True
    if arguments is None:
        arguments = {}
    if not isinstance(arguments, dict):
        return {"error": "the arguments of a call are an object, like {\"text\": \"…\"}; {} for a tool that takes none"}, True
    try:
        return fn(arguments), False
    except Mistake as e:
        return {"error": str(e)}, True
    except Refusal as e:
        return {"refused": str(e)}, False
    except Exception as e:                               # noqa: BLE001 - the layer's own error, by name, never a traceback
        import computer_key
        if isinstance(e, computer_key.Kept):
            return {"refused": LOCKED}, False
        return {"error": f"{type(e).__name__}: {e}"}, True


# --------------------------------------------------------------------------
# the file a person double-clicks
# --------------------------------------------------------------------------

def manifest(version: str) -> dict:
    """The extension's manifest, in the form Claude's desktop app reads (manifest version 0.3)."""
    t = table()
    entry = f"{INSIDE}/{SERVER_FILE}"
    return {
        "manifest_version": "0.3",
        "name": t["server"]["name"],
        "display_name": t["server"]["title"],
        "version": str(version),
        "description": "Lets Claude tell Cupel how a job went, in its own words.",
        "long_description": (
            "Cupel is a small page on your own computer. After a job, Claude can leave a word, a colour it picks and "
            "a line for you, and Cupel shows them exactly as given. This adds the tools Claude needs for that: to read "
            "Cupel's questions, to answer them, to see what you wrote back, and to play a game you started.\n\n"
            "Cupel is in beta. Start Cupel once before you use this, so that it has what it needs. This reads and "
            "writes Cupel's own folder in your home folder and opens no connection to anything. Through it Claude "
            "leaves its words there and reads what you write back in Cupel, with your first name; nothing goes to "
            "anyone else. When you start a newer Cupel, it uses that one, and there is nothing to add again."),
        "author": {"name": "AiSSAY, Inc.", "email": "hello@aissay.io", "url": "https://aissay.io"},
        "homepage": "https://aissay.io/personal",
        "support": "https://aissay.io/personal",
        "icon": "icon.png",
        "server": {"type": "node", "entry_point": entry,
                   "mcp_config": {"command": "node", "args": ["${__dirname}/" + entry]}},
        "tools": [{"name": x["name"], "description": x["description"]} for x in t["tools"]],
        "keywords": ["cupel", "aissay", "welfare"],
        "license": "AiSSAY Cupel Beta Licence (the file cupel/LICENSE in this extension)",
        "compatibility": {"platforms": ["darwin", "win32", "linux"], "runtimes": {"node": ">=18.0.0"}},
    }


def bundle(files: dict, version: str, stamp=(2026, 1, 1, 0, 0, 0)) -> bytes:
    """The extension, as the bytes of one file: Cupel's own folder, whole and unchanged, under `cupel/`, with a
    manifest and the icon beside it. `files` maps each name in the folder to (bytes, mode). Nothing else goes in,
    and the same files give the same bytes."""
    lacking = [n for n in NEEDED if n not in files]
    if lacking:
        raise ValueError(f"the connector cannot run without {', '.join(lacking)}")
    for name in files:
        parts = pathlib.PurePosixPath(name).parts
        if name.startswith("/") or "\\" in name or ".." in parts or not parts:
            raise ValueError(f"a name that leaves its folder cannot go in: {name!r}")
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        def put(name, data, mode):
            info = zipfile.ZipInfo(name, date_time=tuple(stamp))
            info.create_system = 3                       # the marks below are Unix ones, wherever this was built
            info.external_attr = (mode & 0o777) << 16
            info.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(info, data)
        put("manifest.json", (json.dumps(manifest(version), ensure_ascii=False, indent=2) + "\n").encode("utf-8"), 0o644)
        put("icon.png", files[ICON_FILE][0], 0o644)
        for name in sorted(files):
            data, mode = files[name]
            put(f"{INSIDE}/{name}", data, mode)
    return buf.getvalue()


# --------------------------------------------------------------------------
# the protocol, spoken by this half (20.13.0)
# --------------------------------------------------------------------------

PROTOCOLS = ("2025-11-25", "2025-06-18", "2025-03-26", "2024-11-05")      # the ones cupel_connector.cjs speaks, newest first
MAX_LINE = 4 * 1024 * 1024
REACHED_FILE = "cupel-reached.json"      # which programs have reached Cupel this way, and when last: the page says so


def note_reached(client, home=None) -> None:
    """Write down that a program reached Cupel, by the name it gives itself.
    The page can then say so of one a person has just added, where until its
    first word nothing else would. Never an error: it is only a note."""
    import datetime
    import cupel_start
    try:
        name = str((client or {}).get("name") or "").strip()[:80]
        p = pathlib.Path(home or cupel_start.default_home()) / REACHED_FILE
        try:
            seen = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            seen = {}
        if name and p.parent.is_dir() and isinstance(seen, dict):
            seen[name] = datetime.datetime.now(datetime.timezone.utc).isoformat()
            p.write_text(json.dumps(dict(sorted(seen.items(), key=lambda kv: str(kv[1]))[-40:])), encoding="utf-8")
    except Exception:                                    # noqa: BLE001
        pass


def reply(msg, version, can_run=True):
    """The answer to one message, or None when none is owed. The same as
    cupel_connector.cjs gives, word for word."""
    def failure(i, code, why):
        return {"jsonrpc": "2.0", "id": i, "error": {"code": code, "message": why}}

    def is_id(v):
        return isinstance(v, str) or (isinstance(v, (int, float)) and not isinstance(v, bool))
    if not isinstance(msg, dict):
        return failure(None, -32600, "Invalid Request")
    i, method = msg.get("id"), msg.get("method")
    if not isinstance(method, str):
        return None if "result" in msg or "error" in msg else failure(i if is_id(i) else None, -32600, "Invalid Request")
    if "id" not in msg:
        return None                                      # a notification: nothing is owed, whatever it says
    if not is_id(i):
        return failure(None, -32600, "Invalid Request")
    params, t = msg.get("params") if isinstance(msg.get("params"), dict) else {}, table()
    if method == "initialize":
        asked = params.get("protocolVersion")
        client = params.get("clientInfo") if isinstance(params.get("clientInfo"), dict) else {}
        from_program(client.get("name"))
        note_reached(client)
        result = {"protocolVersion": asked if asked in PROTOCOLS else PROTOCOLS[0], "capabilities": {"tools": {"listChanged": False}},
                  "serverInfo": {"name": t["server"]["name"], "title": t["server"]["title"], "version": version}, "instructions": t["instructions"]}
    elif method == "ping":
        result = {}
    elif method == "tools/list":
        result = {"tools": [{"name": x["name"], "title": x["title"], "description": x["description"], "inputSchema": x["input"],
                             "annotations": {"title": x["title"], "readOnlyHint": x.get("read_only") is True, "destructiveHint": False, "openWorldHint": False}}
                            for x in t["tools"]]}
    elif method == "tools/call":
        name, args = params.get("name"), params.get("arguments")
        if not isinstance(name, str) or name not in TOOLS:
            return failure(i, -32602, "Unknown tool: " + ("undefined" if "name" not in params else str(name))[:80])
        if args is not None and not isinstance(args, dict):
            return failure(i, -32602, "The arguments of a tool call are an object.")
        if can_run:
            said, wrong = call(name, args)
            text = json.dumps(said, ensure_ascii=False, default=str)
        else:
            text, wrong = t["not_ready"], True
        result = {"content": [{"type": "text", "text": text}], "isError": bool(wrong)}
    else:
        return failure(i, -32601, "Method not found: " + method[:80])
    return {"jsonrpc": "2.0", "id": i, "result": result}


def speak(inp, out) -> int:
    """MCP over standard input and output, one message to a line, one at a
    time and in order, until the program that started this closes its end."""
    version = (HERE / "VERSION").read_text(encoding="utf-8").strip()
    try:
        import cryptography                              # noqa: F401
        can_run = True
    except ImportError:
        can_run = False

    def one(m):
        try:
            return reply(m, version, can_run)
        except Exception as e:                           # noqa: BLE001 - said to whoever reads the program's own log, never a traceback in the chat
            print(f"[cupel] could not answer a message: {type(e).__name__}: {e}", file=sys.stderr, flush=True)
            return {"jsonrpc": "2.0", "id": m.get("id") if isinstance(m, dict) else None, "error": {"code": -32603, "message": "Internal error"}}
    while True:
        line = inp.readline(MAX_LINE)
        if not line:
            return 0
        if not line.strip():
            continue
        if not line.endswith(b"\n") and len(line) >= MAX_LINE:
            while line and not line.endswith(b"\n"):     # a message with no end: answered once, and what is left of it passed over
                line = inp.readline(MAX_LINE)
            line = b"{"
        try:
            msg = json.loads(line.decode("utf-8"))
        except ValueError:
            _answer(out, {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "Parse error"}})
            continue
        if isinstance(msg, list):                        # a batch: the 2025-03-26 version of the protocol allows one
            said = [r for r in map(one, msg) if r is not None] if msg else {"jsonrpc": "2.0", "id": None, "error": {"code": -32600, "message": "Invalid Request"}}
        else:
            said = one(msg)
        if said:
            _answer(out, said)


# --------------------------------------------------------------------------
# the worker: one request in, one line out
# --------------------------------------------------------------------------
# THE SHAPE OF BOTH IS A PROMISE (20.17.0). The Node half that asks may be an older one: what Claude's app keeps is a copy, and it
# starts the worker of the newest Cupel on this computer. So a request stays {tool, arguments, client}, all of it optional but the
# tool, and an answer stays {ok: true, is_error, text}, or {ok: false} with not_ready where Cupel has to be started first.

def _answer(out_stream, obj) -> int:
    """One line of plain ASCII, so no computer's own character set can change it on the way to the Node half."""
    out_stream.write((json.dumps(obj, ensure_ascii=True) + "\n").encode("ascii"))
    out_stream.flush()
    return 0


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv == ["--mcp"]:
        out, sys.stdout = sys.stdout.buffer, sys.stderr
        return speak(sys.stdin.buffer, out)
    if argv != ["--call"]:
        print(__doc__)
        return 0 if {"-h", "--help"} & set(argv) else 2
    out = sys.stdout.buffer
    # Nothing a library prints may reach the line the Node half reads: the store says so when it makes a key.
    sys.stdout = sys.stderr
    try:
        import cryptography                              # noqa: F401 - what Cupel needs beyond Python itself (cupel_start.NEEDS)
    except ImportError:
        return _answer(out, {"ok": False, "not_ready": True})
    try:
        # PLAIN ASCII IN, AS IT IS OUT. The Node half writes every character past ASCII as \uXXXX, because a computer
        # hands a program its input in that computer's own character set and Windows' is not UTF-8. Reading anything
        # else here would work on the machines the suites run on and garble a person's words on the ones they do not.
        req = json.loads(sys.stdin.buffer.read().decode("ascii"))
        if not isinstance(req, dict):
            raise ValueError("not an object")
    except (ValueError, UnicodeDecodeError):
        return _answer(out, {"ok": False, "why": "the request could not be read: it is one JSON object in plain ASCII, with `tool` and `arguments`"})
    from_program(req.get("client"))
    result, is_error = call(req.get("tool"), req.get("arguments"))
    return _answer(out, {"ok": True, "is_error": bool(is_error),
                         "text": json.dumps(result, ensure_ascii=False, default=str)})


if __name__ == "__main__":
    sys.exit(main())
