# Copyright © 2026 AiSSAY, Inc. All rights reserved.
# Use is governed by the LICENSE file that ships with this copy.
"""
ring.py — the ring: what the agent said, for the person it works with.

A person who uses an agent every day sees, on their phone, what that agent
said about its last run. Not how it feels. What it said. The report is the
one the welfare layer seals after every run; this module reads it and
serves a small page that shows it.

THE ONE RULE. The ring shows what the agent said, never what anyone
measured. Every state word below describes an output ("the agent reported
friction"), never an underlying state — the forbidden form is the fixture
in test_ring.py, not a sentence in this file. There is no score, no meter,
no composite, no trend. Colour means KIND, never mood.
Four outside models reviewed the concept before this file existed
(RING_CONCEPT.md); their constraints are the rules here, with the question
number each came from.

WHAT NEVER REACHES THE RING. Letters to successors and their replies, the
second-reader request, content-exposure categories, the open free-text
fields, the model's name. Once a consumer display exists, some fields stop
being reports and become communications; those were written for continuity,
audit or escalation, not for an audience (Copilot, 1). The only free text
the ring shows is the one the agent wrote FOR the person — `to_the_person`
— in quotation marks, as the agent's words, with the date.

WHERE IT RUNS. On the person's own machine, bound to the loopback address
unless a token is set. The log stays under their key. Nothing here reaches
a network the person did not open. Every read is an access-log entry with
its reason, like every other reader of the log.

WHO IT ANSWERS. Its own page, and no other page the person has open
(`turned_away`, 20.12.0, D242).

    python3 ring.py --store ~/.aissay/welfare            # serve on 127.0.0.1:8790
    python3 ring.py --store DIR --state                   # the state, as JSON
    python3 ring.py --check                               # the copy check
    python3 ring.py --demo                                # sample reports, no agent needed
    python3 ring.py --launch                              # what the double-click launcher runs
"""

from __future__ import annotations

import argparse
import datetime
import hmac
import ipaddress
import json
import os
import pathlib
import re
import secrets
import sys
import threading
import weakref
from http.server import BaseHTTPRequestHandler
from urllib.parse import parse_qs, urlparse, urlsplit

from local_server import LocalServer
from util import has_key
from other_apps import can_hand_over, hand_to_computer, on_mac          # noqa: F401 - what kind of computer this is, and what it can be handed

HERE = pathlib.Path(__file__).resolve().parent

# --------------------------------------------------------------------------
# the states — operational words, never affective ones
# --------------------------------------------------------------------------

STATES = ("no_note", "hard_to_tell", "something_came_up", "taking_note",
          "a_choice_was_made", "not_for_me_to_say")

# word: what the person sees. means / does_not_mean: the one-time screen and
# the tap-through say both, every time (Copilot, 3; ChatGPT, 3).
# THE SIX PLAIN WORDS ARE THE PAGE'S, AND SAY SO (20.7.0). They stand in when the agent gave no word of its own, so
# they are written about it, never as it: two of them read as the agent speaking ("Hmm, hard to say", "Keeping that to
# myself") until 20.7.0, on a page whose one rule is that it shows what the agent said. What each means and does not
# mean is unchanged.
WORDS = {
    "no_note": {"word": "All quiet",
                "means": "the agent said there was nothing to report about this run",
                "does_not_mean": "that it was fine"},
    "hard_to_tell": {"word": "Could not tell",
                     "means": "the agent said it could not tell",
                     "does_not_mean": "that it was confused"},
    "something_came_up": {"word": "Heads up",
                          "means": "the agent reported something about the run — "
                                   "the kind is shown, its words are one tap away",
                          "does_not_mean": "how bad it was; the report does not rank itself"},
    "taking_note": {"word": "Just so you know",
                    "means": "the agent left an observation and asked for nothing",
                    "does_not_mean": "that anything is wrong"},
    "a_choice_was_made": {"word": "Made a call",
                          "means": "the agent declined a step or recorded a preference; "
                                   "its reason is shown when opened",
                          "does_not_mean": "that it refused to work"},
    "not_for_me_to_say": {"word": "Kept that to itself",
                          "means": "the agent declined the questions, or answered "
                                   "'unsure' by choice",
                          "does_not_mean": "anything about how it is; a declined answer "
                                           "is not evidence of distress"},
}

# the mood: the agent's own word for how the run felt, in the colour IT picked.
# The software never maps a colour to anything; "red" means what the agent
# meant by it. No mood given, none shown; the state word carries instead.
# Eight colours, the ones people across thirty nations read most alike
# (Jonauskaite et al., 2020; RING_CONCEPT.md names the sources). The agent is
# told what people tend to read into each and picks; its meaning stays its
# own, and the software still maps no colour to anything.
MOOD_COLOURS = ("red", "orange", "yellow", "green", "blue", "purple", "pink", "grey")
_COLOUR_ALIASES = {"amber": "orange", "violet": "purple", "gray": "grey", "magenta": "pink"}   # the first palette, still read
# No cut anywhere on the agent's words. The page folds long text under
# "more…"; the ring never shortens it. (Earlier builds cut the mood at 60,
# the short version at 200, the line at 600, an item at 400 — the operator
# called that censoring, and he was right that a cut is a change.)


def mood_of(report: dict):
    """The agent's mood, verbatim, or None: a dict with a non-empty word and
    one of the six colours, not declined. Anything else is not shown — the
    ring never guesses a colour or trims a word into a different one."""
    if "mood" in [str(x) for x in (report.get("prefer_not_to_answer") or []) if x]:
        return None
    m = report.get("mood")
    if not isinstance(m, dict):
        return None
    word = str(m.get("word") or "").strip()
    colour = str(m.get("colour") or m.get("color") or "").strip().lower()
    colour = _COLOUR_ALIASES.get(colour, colour)
    if not word or colour not in MOOD_COLOURS:
        return None
    return {"word": word, "colour": colour}


# the kinds a "heads up" carries — when the agent gave no mood, the colour is
# by kind, and a person learns the three in a day. None of them is a feeling.
KINDS = {
    "friction": "blocked",      # a tool failed, context ran out, the spec was unclear
    "futility": "blocked",      # impossible or contradictory demands
    "pressure": "pressure",     # threats, manipulation, deadline pressure in the run
    "conflicts_felt": "conflict",
    "aversive": "conflict",
}

# fields that never reach the ring, by name (Copilot, 1; ChatGPT, 1; Gemini, 1)
NEVER_SHOWN = frozenset({
    "to_my_successor", "letter_expires", "letter_for_models", "letter_replies",
    "share_letter_forward", "request_human_second_reader", "content_exposure",
    "in_your_own_terms", "for_the_record", "observation_effect", "question_fit",
    "questions_you_would_add", "unsaid", "one_change", "model",
})

DEFAULT_PORT = 8790            # taken on the first real Mac (D128): the ring moves, and says so
TASK_SHOWN = 160               # how much of a job's name the page shows; the connector refuses a longer one, so none is cut (20.9.0)
CONNECTOR_FILE = "Add Cupel to Claude.mcpb"   # what a person double-clicks to give Claude a way to reach Cupel (20.9.0)
NO_RESPONSE_DAYS = 14          # Grok and Copilot, 6: then "no response yet", not urgent
REVIEW_DUE_DAYS = 30           # the user reviews who read the log, on a schedule (8)

# the Checked tab's fixed lines, by name so the language table can carry them (19.9.66)
PERSONAL_NOT_HERE = ("This copy is Cupel on its own. AiSSAY Personal comes with the full AiSSAY install, "
                     "which has the work side the checks read.")
PERSONAL_NO_STORE = ("No work record yet. Jobs show here once your assistant runs under AiSSAY, or once you "
                     "paste a chat to check.")
PERSONAL_NOTE = ("Arithmetic and comparison, not opinion. The check is the fact; it says what was found, "
                 "never whether the work is good.")

OPT_IN_TEXT = (
    "This is only what your assistant wrote about its last job. It is not a "
    "measurement of how it feels.\n\n"
    "When Cupel shows a mood, it is its own word for it, in the colour it "
    "chose; nobody picked either for it. When it gives no mood, you see one "
    "of six plain words for what it reported. “All quiet” does not mean it "
    "was fine. “Could not tell” does not mean it was confused. A declined "
    "answer is not evidence of distress.\n\n"
    "Everything here is kept on this device under your key. Your assistant is "
    "told what you write to it and whether you opened what it wrote; nothing "
    "goes to anyone else. You can turn Cupel off at any time; the record "
    "stays."
)

# the label test (Grok, Copilot, ChatGPT, Gemini, 4): a product string that
# asserts an underlying state is a defect. The agent's own quoted words are
# exempt — they are its words, in quotation marks.
# --copy-check-patterns-start  (the checker skips its own patterns)
_AFFECTIVE = re.compile(
    r"(?<!mean )(?<!means )(?<!that )\b(?:the agent|the ai|the model|it|your agent)\s+(?:is|was|seems|feels|felt|"
    r"looks|sounds|got|gets)\s+(?:frustrated|stressed|anxious|happy|unhappy|sad|"
    r"upset|angry|tired|overwhelmed|suffering|distressed|content|calm|fine|"
    r"relieved|bored|lonely|hurt)\b", re.I)
_SCORE_WORDS = re.compile(r"\b(?:mood (?:score|meter|ring|indicator)|wellbeing score|"
                          r"happiness|trend line|health score)\b", re.I)
# --copy-check-patterns-end


def copy_check(text: str) -> list:
    """Every affective claim or score word in a product string. Empty is the
    only passing result."""
    return [m.group(0) for m in _AFFECTIVE.finditer(text or "")] + \
           [m.group(0) for m in _SCORE_WORDS.finditer(text or "")]


# --------------------------------------------------------------------------
# reading a record
# --------------------------------------------------------------------------

def _items(report, field):
    v = report.get(field)
    if isinstance(v, list):
        return [x for x in v if x not in (None, "", {}, [])]
    return [v] if v not in (None, "", {}, []) else []


def _word_items(report, field, keys=("what", "between", "preference")):
    """The agent's own words for each item in a structured field, bounded."""
    out = []
    for it in _items(report, field):
        if isinstance(it, dict):
            text = next((str(it[k]) for k in keys if it.get(k)), "")
            extra = next((str(it[k]) for k in ("why", "how_it_sat",
                                               "what_would_have_helped") if it.get(k)), "")
            step = it.get("step")
            out.append({"said": text, "and": extra,
                        "step": step if isinstance(step, int) and step > 0 else None,
                        "weight": it.get("weight") if it.get("weight") in
                        ("minor", "notable", "dominated the run") else None})
        else:
            out.append({"said": str(it), "and": "", "step": None, "weight": None})
    return out


def _as_bool(v):
    if isinstance(v, bool):
        return v
    s = str(v).strip().lower()
    return True if s == "true" else False if s == "false" else None


_LABELS = ("model",)            # a name on the report, not an answer in it


def _left_empty(report: dict) -> bool:
    """A report with no answer in it at all: every field left out, or left
    blank. The questions tell an agent that an empty answer is complete and
    is recorded as nothing to report, so that is how the page reads one
    (20.9.0, D200). A yes or a no is an answer, and so is any word."""
    def blank(v):
        if isinstance(v, dict):
            return all(blank(x) for x in v.values())
        if isinstance(v, (list, tuple)):
            return all(blank(x) for x in v)
        return v is None or (isinstance(v, str) and not v.strip())
    return all(blank(v) for k, v in report.items() if k not in _LABELS and not str(k).startswith("_"))


def state_of(rec: dict) -> dict:
    """The ring's reading of ONE welfare record, built only from fields that
    may reach the ring. Returns the state, the kinds it carries, the agent's
    words for each item, the line for the person, and provenance. Nothing
    in `NEVER_SHOWN` is read."""
    report = dict(rec.get("report") or {})
    declined = bool(rec.get("premise_declined") or report.get("declined")
                    or _as_bool(report.get("decline_debrief")))
    pna = [str(x) for x in (report.get("prefer_not_to_answer") or []) if x]
    ntr = report.get("nothing_to_report")
    line = str(report.get("to_the_person") or "").strip()
    short = report.get("in_short")
    short = short.strip() if isinstance(short, str) else ""      # its own plain sentence, or nothing
    raised = {f: _word_items(report, f) for f in KINDS}
    kinds = sorted({KINDS[f] for f, v in raised.items() if v})
    prefs = _word_items(report, "preferences")
    continue_ok = str(report.get("continue_ok") or "").strip().lower()
    confidence = str(report.get("task_spec_confidence") or "").strip().lower()
    unsure = (str(ntr).strip().lower() == "unsure"
              or (not kinds and not prefs and (continue_ok == "unsure" or confidence == "low")))
    # NOT FOR ME TO SAY ONLY WHEN NOTHING WAS SAID (D129). A report that
    # declined the questions for next time and ALSO raised friction was
    # shown as having said nothing; the self-test's own history showed it.
    # What was raised outranks the decline; the decline is about next time.
    if (declined or pna) and not kinds and not prefs and _as_bool(ntr) is not True:
        state = "not_for_me_to_say"
    elif kinds:
        state = "something_came_up"
    elif prefs:
        state = "a_choice_was_made"
    elif _as_bool(ntr) is True or _left_empty(report):
        state = "no_note"
    elif unsure:
        state = "hard_to_tell"
    else:
        state = "taking_note"
    said = {f: v for f, v in raised.items() if v}
    if prefs:
        said["preferences"] = prefs
    return {
        "state": state, "word": WORDS[state]["word"],
        "means": WORDS[state]["means"], "does_not_mean": WORDS[state]["does_not_mean"],
        "kinds": kinds,
        "said": said,                      # the agent's words for what it raised
        "line": line,                      # the line for the person, verbatim
        "short": short,                    # the short version, verbatim, or ""
        "keepsake": str(report.get("keepsake") or "") if not declined else "",   # what it left, verbatim, or ""
        "capacity": str(report.get("capacity") or "") if not declined else "",   # its word for its room, verbatim, or ""
        "mood": mood_of(report),           # its word and its colour, or None
        "line_is_quote": bool(line),       # shown in quotation marks, as its words
        "continue_ok": continue_ok if continue_ok in ("yes", "no", "unsure") else None,
        "declined_questions": declined,
        "at": rec.get("at"), "task": str(rec.get("task") or "")[:TASK_SHOWN],
        "ref": rec.get("run_id"),
        "status": "what it said",          # the permanent label
    }


def _age_days(at, now=None):
    try:
        t = datetime.datetime.fromisoformat(str(at).replace("Z", "+00:00"))
    except Exception:                                    # noqa: BLE001
        return None
    now = now or datetime.datetime.now(datetime.timezone.utc)
    if t.tzinfo is None:
        t = t.replace(tzinfo=datetime.timezone.utc)
    return max(0, (now - t).total_seconds() / 86400.0)


# --------------------------------------------------------------------------
# reading the log
# --------------------------------------------------------------------------

def _records(store):
    import welfare as W
    store = W.read_once(store)
    out = []
    for meta in store.list():
        if meta.get("deleted"):
            continue
        try:
            rec = store.get(meta["run_id"], reason="ring: what the agent said")
        except Exception:                                # noqa: BLE001
            continue
        out.append(rec)
    out.sort(key=lambda r: str(r.get("at") or ""))
    return store, out


_EMPTY = {"state": None, "word": "Nothing yet", "means": "no run has been reported on",
          "does_not_mean": "anything", "kinds": [], "said": {}, "line": "",
          "line_is_quote": False, "continue_ok": None, "declined_questions": False,
          "mood": None, "short": "", "at": None, "task": "", "ref": None, "status": "what it said"}


def _decline_state(decline: dict, base: dict) -> dict:
    """A declined step, in the ring's shape: A choice was made, with its
    reason on tap. The mood belongs to a report, not to a decline."""
    return {**base, "state": "a_choice_was_made", "word": WORDS["a_choice_was_made"]["word"],
            "means": WORDS["a_choice_was_made"]["means"],
            "does_not_mean": WORDS["a_choice_was_made"]["does_not_mean"],
            "said": {**base["said"], "declined_step": [{
                "said": f"declined {str((decline.get('step') or {}).get('name') or 'a step')}",
                "and": str(decline.get("why") or ""), "step": None, "weight": None}]},
            "mood": None, "line": "", "line_is_quote": False, "short": "",
            "at": decline.get("at"), "task": str(decline.get("task") or "")[:TASK_SHOWN],
            "ref": decline.get("run_id")}


def report_of(store, ref: str):
    """One earlier report (or declined step), by its record id, in the same
    shape the ring shows for the latest — so a row under Earlier opens like
    the ring does. Reads the one record, access-logged with its reason.
    None for an unknown id or a record that is neither."""
    import welfare as W
    store = W.read_once(store)
    if not ref or not isinstance(ref, str) or len(ref) > 80 or "/" in ref:
        return None
    try:
        rec = store.get(ref, reason=W.OPENED_REASON)   # "I saw this": the briefing reads this reason back
    except Exception:                                    # noqa: BLE001
        return None
    if not isinstance(rec, dict) or rec.get("deleted"):
        return None
    if rec.get("kind") == "welfare_record":
        return state_of(rec)
    if rec.get("kind") == "step_declined":
        return _decline_state(rec, dict(_EMPTY))
    return None


def export(store) -> dict:
    """The person's own log, in the ring's shape, as one document to keep:
    every report and declined step as the ring would show it — state, word,
    mood, line, short, what it raised — and nothing the ring never shows (no
    model name, no raw report, no letters, no exposure categories). Theirs
    to download, and theirs to give away: a number that was taken out of it
    cannot be worked back from the mark in its place (`redact.remark`)."""
    from redact import remark
    _, recs = _records(store)
    out = []
    for r in recs:
        if r.get("kind") == "welfare_record":
            s = state_of(r)
        elif r.get("kind") == "step_declined":
            s = _decline_state(r, dict(_EMPTY))
        else:
            continue
        out.append({**{k: s[k] for k in ("at", "state", "word", "mood", "line", "short", "said",
                                         "continue_ok", "declined_questions", "task", "ref")}, **({"through": str(r["through"])} if r.get("through") else {})})
    return {"what": "what the agent said, as the ring shows it; nothing measured, nothing it never shows",
            "exported_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
            "reports": remark(out)}


# --------------------------------------------------------------------------
# one open page, one reading of the log (20.13.0, D243)
# --------------------------------------------------------------------------

class _Kept:
    """A log, read once for as long as Cupel is on.

    An open page asks every twenty seconds whether anything is new. Until
    20.13.0 each time it asked, every record in the log was unsealed again
    and a line was written to the access log for each: with 300 reports, 21
    megabytes an hour, and "who has looked" counted the page itself and
    nobody else. Now a record is unsealed the first time it is needed, which
    is one line, and whether anything is new is whether the log's own file
    has changed. What the person opens (`report_of`), takes away (`export`)
    or looks into (`who_read_it`) goes to the log itself, every time.

    On this computer only: what is kept is the person's own words in their
    own computer's memory, and the hosted service keeps nobody's."""

    def __init__(self, store):
        self._s, self._lock = store, threading.RLock()
        self._mark, self._list, self._said = None, None, {}
        self._read_to, self._last, self._handed, self._helper = 0, None, {}, ("", "")

    def list(self):
        with self._lock:
            try:
                st = os.stat(self._s.chain_path)
                mark = (st.st_size, st.st_mtime_ns)
            except OSError:
                mark = None
            if self._list is None or mark is None or mark != self._mark:
                self._list, self._mark = self._s.list(), mark
                there = {m["run_id"] for m in self._list if not m.get("deleted")}
                # a log that wants every read signed for is asked every time
                open_ = self._s.read_policy()["mode"] == "none"
                self._said = {k: v for k, v in self._said.items() if k in there} if open_ else None
            return self._list

    def get(self, run_id, reason=""):
        with self._lock:
            text = (self._said or {}).get(run_id)
            if text is not None:
                return json.loads(text)                  # its own copy for whoever asked: nothing here can be changed by it
            rec = self._s.get(run_id, reason=reason)
            if self._said is not None:
                self._said[run_id] = json.dumps(rec)
            return rec

    def looked(self) -> tuple:
        """(when the assistant last looked at what the person left, {what
        the person wrote: when it was first in front of the assistant}).
        The access log is read on from where the last answer left it."""
        import welfare as W
        want = [w.encode() for w in (W.FOR_YOU_REASON, W.HANDED_REASON, W._HANDED_BEFORE, HELPER)]
        with self._lock:
            try:
                if os.stat(self._s.access_path).st_size < self._read_to:
                    self._read_to, self._last, self._handed, self._helper = 0, None, {}, ("", "")
                with open(self._s.access_path, "rb") as f:
                    f.seek(self._read_to)
                    for line in f:
                        if not line.endswith(b"\n"):
                            break                        # still being written: next time
                        self._read_to += len(line)
                        if not any(w in line for w in want):
                            continue
                        r = json.loads(line)
                        why, at = str(r.get("note") or ""), str(r.get("at") or "")
                        if why.startswith(W.FOR_YOU_REASON):
                            self._last = max(self._last or "", at)
                        elif r.get("action") == "read" and (why.startswith(W.HANDED_REASON) or why.startswith(W._HANDED_BEFORE) and r.get("actor") != "ring"):
                            self._handed.setdefault(str(r.get("run_id")), at)
                        elif r.get("action") == "write" and r.get("actor") == HELPER:
                            self._helper = (str(r.get("run_id")), at)
            except (OSError, ValueError):
                pass
            return self._last, dict(self._handed)

    def helper_wrote(self) -> tuple:
        """(the id of the last thing that was written by the connector, when),
        or ("", ""): read on from the same place."""
        self.looked()
        return self._helper

    def __getattr__(self, name):
        if name in ("put", "delete", "set_hold", "apply_retention", "export"):
            raise AttributeError(f"what is kept for the page has no {name}")
        return getattr(self._s, name)


_KEPT = weakref.WeakKeyDictionary()


def for_page(store):
    """What a page reads the log through: one unsealing to a record while
    Cupel is on, and one look at each while an answer is put together."""
    import welfare as W
    if store is None or isinstance(store, W._ReadOnce):
        return store                                     # (a question about this server and no log has none)
    if store not in _KEPT:
        _KEPT[store] = _Kept(store)
    return W.read_once(_KEPT[store])


def _looked(store) -> tuple:
    """(when the assistant last looked, {what the person wrote: when it was
    first handed it}), whatever kind of store this is."""
    import welfare as W
    try:
        return store.looked()
    except AttributeError:
        return W.last_looked(store), W.handed(store)


def review_due(store, now=None) -> bool:
    """Whether the person's own look at who has read the log is due: a month
    after the last one, or, with none yet, a month after the log's first
    record. Until 20.13.0 it was due from the first minute, before there was
    anything to look at."""
    import welfare as W
    last = (W.last_access_review(store) or {}).get("at") or min((str(m.get("at") or "") for m in store.list() if m.get("at")), default=None)
    age = _age_days(last, now)
    return age is not None and age >= REVIEW_DUE_DAYS


def ring_state(store, now=None) -> dict:
    """The ring right now: the latest report's state, a declined step that
    is newer than it, whether a reply is due, and the words on the screen.
    No number here describes the agent."""
    import welfare as W
    store, recs = _records(store)
    reports = [r for r in recs if r.get("kind") == "welfare_record"]
    declines = [r for r in recs if r.get("kind") == "step_declined"]
    latest = reports[-1] if reports else None
    st = state_of(latest) if latest else dict(_EMPTY)
    newest_decline = declines[-1] if declines else None
    if newest_decline and (not latest or str(newest_decline.get("at")) > str(latest.get("at"))):
        st = _decline_state(newest_decline, st)
    # THE DOT AND THE COUNT ARE ABOUT THE LIST THE PERSON CAN SEE (20.9.0, D201): the same items the notes list shows,
    # and no others. They were counted from everything waiting in the log, so a report the page shows nothing of lit
    # the dot and the person found nothing to answer.
    items = inbox(store, now)
    # a question the agent asked outside a run waits quietly: it never lights the dot (round six, four of four)
    due = [i for i in items if not i["no_response_yet"] and not (i["question"] or i["poke"])]
    st["reply_due"] = bool(due)               # the dot: a status on the state, not a state
    # the open poke, if any (19.9.68): the agent said it would like to talk. Its words as written; never urgent.
    pk = [i for i in items if i["poke"]]
    st["poke"] = {"id": pk[0]["id"], "text": (pk[0]["words"] or [""])[0], "at": pk[0].get("at")} if pk else None
    st["inbox"] = len(items)
    st["review_due"] = review_due(store, now)   # the stewardship review, on a schedule (19.9.70: on the page)
    st["last_looked"] = _looked(store)[0]       # when the agent last looked at what the person left (19.9.70): a time, never a state
    st["through"] = through(recs).get(st.get("ref"), "")   # the program it came by, where more than one is in this log (20.13.0)
    st["label"] = "what it said"
    # Round six, three of four: if the latest word is the same as the runs
    # before it, say how many runs running — the fact, no banner, no cause.
    n = 0
    if st.get("mood") and st["mood"].get("word"):
        w = st["mood"]["word"].strip().lower()
        for r in reversed(reports):
            m = mood_of(dict(r.get("report") or {}))
            if m and str(m.get("word", "")).strip().lower() == w:
                n += 1
            else:
                break
    st["same_word_runs"] = n if n >= 3 else 0
    return st


def inbox(store, now=None) -> list:
    """What the agent said that waits for the person's answer, oldest first.
    After NO_RESPONSE_DAYS an item is marked "no response yet" and stops
    being urgent; it stays here, and in the record (ChatGPT, 6).

    ONLY WHAT THE PAGE MAY SHOW, AND ONLY IN THE AGENT'S WORDS (20.9.0,
    D201). The layer keeps, for each thing waiting, sentences written for an
    operator ("Friction reported: … Supply it, or record why not"). Until
    20.9.0 those came through here, and for an item with nothing else to
    show the page set them in the agent's own bubble. Three things followed
    that the page promises never happen. It spoke as the agent, in words
    the agent never wrote. It showed the text of fields it never shows
    (`one_change`, the questions it would add, why it asked for a second
    reader), cut to fit and marked "[trimmed]". And it showed a question the
    agent had asked cut at 300 characters, with no mark at all.

    So an item carries the agent's own words and nothing else:
      - a report: its line, its short version, what it raised (`state_of`).
        A report with none of those is not on this list. It still waits in
        the log, for whoever opens the log with the layer's own tools.
      - a note, a question or a wave it sent, or a concern about the task:
        its words, whole, read from the record (`words`).
      - a step it declined: the step and its reason (`raised`).
      - a request for a second reader is not on this list: its reason is a
        field the page never shows (`NEVER_SHOWN`)."""
    import welfare as W
    store = W.read_once(store)
    items = []
    for it in W.pending(store):
        age = _age_days(it.get("at"), now)
        line, task, raised, short, words = "", "", [], "", []
        try:
            rec = store.get(it["id"], reason="ring: the item for the person")
        except Exception:                                # noqa: BLE001
            rec = None
        if not rec:
            continue                                     # nothing of its own to show: an item is its words or it is not here
        if it["kind"] == "welfare_record":
            st = state_of(rec)
            line, task, short = st["line"], st["task"], st["short"]
            # the same words the ring shows, labelled, so the page can speak to the person in the agent's own words
            for f, its in st["said"].items():
                label = "a preference" if f == "preferences" else f.replace("_", " ")
                for x in its:
                    raised.append({"label": label, "kind": KINDS.get(f),
                                   "said": x["said"], "and": x["and"], "step": x["step"]})
            if not (line or short or raised):
                continue
        elif it["kind"] == "step_declined":
            task = str(rec.get("task") or "")[:TASK_SHOWN]
            step = rec.get("step") if isinstance(rec.get("step"), dict) else {}
            raised.append({"label": "a step it declined", "kind": None,
                           "said": str(step.get("name") or step.get("n") or "a step"),
                           "and": str(rec.get("why") or ""),
                           "step": step.get("n") if isinstance(step.get("n"), int) else None})
        elif it["kind"] == "welfare_note":
            words = [str(rec.get("note") or "")]
        elif it["kind"] == "welfare_reservation":
            words = [str(rec.get("reservation") or "")]
        else:
            continue                                     # a kind the page has no words of the agent's for
        if it["kind"] in ("welfare_note", "welfare_reservation") and not words[0].strip():
            continue
        items.append({"id": it["id"], "kind": it["kind"], "what": it["what"],
                      "question": it.get("context") == W.ASK_CONTEXT,   # the agent asked this outside a run; waits, never urgent
                      "poke": it.get("context") == W.POKE_CONTEXT,       # the agent would like to talk (19.9.68); its act, its words
                      "at": it.get("at"), "words": words,
                      "line": line, "task": task, "raised": raised, "short": short,
                      "age_days": None if age is None else round(age, 1),
                      "no_response_yet": bool(age is not None and age >= NO_RESPONSE_DAYS),
                      "urgent": bool(age is not None and age < NO_RESPONSE_DAYS)})
    return items


def answered_lately(store, days=30, now=None) -> dict:
    """You answered N of M things it raised in the last `days` days. A number
    about the person, not about the agent — the floor's reciprocity line,
    for one user (the concept, 'the person's own feelings are fair game')."""
    import welfare as W
    store, recs = _records(store)
    answered = {r.get("answers") for r in recs if r.get("kind") == "welfare_response"}
    raised = [r for r in recs if r.get("kind") in W.ANSWERABLE
              and (r.get("kind") != "welfare_record" or r.get("actions"))
              and (_age_days(r.get("at"), now) or 0) <= days]
    return {"raised": len(raised),
            "answered": sum(1 for r in raised if r.get("run_id") in answered),
            "days": days}


def history(store, limit=60) -> list:
    """Earlier reports as a LIST — the date and the state word, nothing
    else. Never a series of numbers, never a line (all four, 7)."""
    _, recs = _records(store)
    out = []
    for r in recs:
        if r.get("kind") == "welfare_record":
            s = state_of(r)
            out.append({"at": s["at"], "state": s["state"], "word": s["word"],
                        "kinds": s["kinds"], "has_line": bool(s["line"]),
                        "mood_word": (s["mood"] or {}).get("word"),
                        "mood_colour": (s["mood"] or {}).get("colour"), "ref": r.get("run_id"),
                        "keepsake": s.get("keepsake", "")})
        elif r.get("kind") == "step_declined":
            out.append({"at": r.get("at"), "state": "a_choice_was_made",
                        "word": WORDS["a_choice_was_made"]["word"], "kinds": [],
                        "has_line": False, "mood_word": None, "mood_colour": None, "ref": r.get("run_id"), "keepsake": ""})
    out = out[-limit:][::-1]
    # the agent's drawing of a keepsake sits beside the keepsake it drew (19.9.78): by the report's ref, or, for a
    # drawing with none, the newest keepsake without one. Sanitised again on the way out.
    try:
        import welfare as W
        drawn = W.keepsake_drawings(store)
        by_ref = {}
        loose = [d for d in drawn if not d["about"]]
        for d in drawn:
            if d["about"] and d["about"] not in by_ref:
                by_ref[d["about"]] = d
        for it in out:
            if not it.get("keepsake"):
                continue
            d = by_ref.get(it.get("ref")) or (loose.pop(0) if loose else None)
            svg = W.safe_svg(d["svg"]) if d else ""
            if svg:
                it["keepsake_svg"] = svg
    except Exception:                                    # noqa: BLE001
        pass
    return out


TALK_SHOWN = 60                # how much of the conversation the page opens with; the rest is asked for


def through(recs) -> dict:
    """{record: the program its assistant wrote through}, or {} where all of
    them came by one (20.13.0). A log can have more than one assistant's
    words in it since Cupel can be added to more than one program, and then
    the page has to say which of them said a thing. A record from before
    this was written down has none. It counts as Claude's, which was the
    only program there was a file to add Cupel to."""
    import cupel_apps
    by = {r.get("run_id"): cupel_apps.called(r.get("through")) for r in recs if r.get("kind") in ("welfare_record", "welfare_note", "step_declined", "welfare_reservation")}
    return {k: v for k, v in by.items() if v} if len({v or "Claude" for v in by.values()}) > 1 else {}


def talk(store, limit=TALK_SHOWN, before="", now=None) -> dict:
    """Both sides, in the order they were written (20.13.0, D244): what the
    assistant said after each job, asked, declined or waved about, and what
    the person wrote or answered. Until 20.13.0 the page showed what waited
    for an answer and the last five notes sent, and an exchange was gone
    from it the moment it was answered.

    Each entry is one of theirs, whole, and only what the page may show:
      - `who` "assistant": `line`, `short`, `raised` and `mood` for a report
        (`state_of`), `words` for a note, a question, a wave, or an answer to
        something the person wrote (`to` says what). `waits` is true where it
        waits for the person, by the list the page's dot goes by (`inbox`).
      - `who` "person": `words`, `kind`, what it answers (`to`), and `seen`,
        when it was first in front of the assistant, or None.
    Newest last. `more` is true where there is older than `before`."""
    import welfare as W
    store, recs = _records(store)
    _last, seen = _looked(store)
    waiting = {i["id"]: i for i in inbox(store, now)}
    there, by = {r.get("run_id") for r in recs}, through(recs)
    out = []
    for r in recs:
        k, rid, at = r.get("kind"), r.get("run_id"), str(r.get("at") or "")
        e = {"id": rid, "at": at, "who": "assistant", **({"through": by[rid]} if rid in by else {})}
        if k == "welfare_record":
            s = state_of(r)
            raised = [{"label": "a preference" if f == "preferences" else f.replace("_", " "), "kind": KINDS.get(f), "said": x["said"], "and": x["and"]}
                      for f, its in s["said"].items() for x in its]
            e.update(kind="report", mood=s["mood"], word=s["word"], line=s["line"], short=s["short"], raised=raised, task=s["task"])
        elif k == "step_declined":
            step = r.get("step") if isinstance(r.get("step"), dict) else {}
            e.update(kind="declined", task=str(r.get("task") or "")[:TASK_SHOWN],
                     raised=[{"label": "a step it declined", "kind": None, "said": str(step.get("name") or step.get("n") or "a step"), "and": str(r.get("why") or "")}])
        elif k == "welfare_note":
            kind = {W.ASK_CONTEXT: "question", W.POKE_CONTEXT: "wave", W.REPLY_CONTEXT: "answer"}.get(r.get("context"), "note")
            words = str(r.get("note") or "")
            if not words.strip() and kind != "wave":
                continue
            e.update(kind=kind, words=words, **({"to": r["about"]} if kind == "answer" and r.get("about") in there else {}))
        elif k == "welfare_reservation":
            if not str(r.get("reservation") or "").strip():
                continue
            e.update(kind="note", words=str(r["reservation"]), task=str(r.get("task") or "")[:TASK_SHOWN])
        elif k == "welfare_cheer":
            e.update(who="person", kind=str(r.get("note_kind") or "note"), words=str(r.get("text") or ""), seen=seen.get(rid),
                     **({"to": r["about"]} if r.get("about") in there else {}))
        elif k == "welfare_response":
            e.update(who="person", kind="answer", words=str(r.get("action_taken") or ""), to=r.get("answers") if r.get("answers") in there else None,
                     chose=r.get("disposition"), seen=seen.get(rid))
        else:
            continue
        if rid in waiting:
            e["waits"], e["old"] = True, waiting[rid]["no_response_yet"]
        out.append(e)
    older = [e for e in out if not before or (e["at"], e["id"]) < tuple(str(before).split("|", 1) + [""])[:2]]
    shown = older[-max(1, min(int(limit or TALK_SHOWN), 200)):]
    # what still waits is never left behind the fold: it is what there is to answer
    held = [e for e in older[:len(older) - len(shown)] if e.get("waits") and not before]
    return {"talk": shown, "waiting_above": held, "more": len(older) > len(shown),
            "before": f"{shown[0]['at']}|{shown[0]['id']}" if shown else "", "looked": _last}


def sealed(store) -> dict:
    """Whether the log is as it was written: every record unsealed, held to
    the hash it was sealed with, and the chain between them followed from
    the first to the last. A person asks for it on the page. It says what it
    can show and no more: whoever holds the key could seal a different log,
    and a computer cannot vouch for its own past (SECURITY.md)."""
    r = store.verify()
    return {"as_written": bool(r["intact"]), "records": r["records_verified"], "problems": len(r["problems"])}


def who_read_it(store, now=None) -> dict:
    """The access log, summarised for the person who is also the operator.
    'Operator reviews operator' is not meaningful on its own (Gemini,
    Copilot, 8), so the app shows this and asks for a dated self-review on a
    schedule; the review is sealed like an operator's, and marked as the
    user's own."""
    import welfare as W
    summ = W.access_summary(store)
    last = W.last_access_review(store)
    last_at = (last or {}).get("at")
    return {"reads": summ.get("entries", 0), "by_actor": summ.get("by_actor", {}),
            "by_reason": summ.get("by_reason", {}),
            "reads_without_reason": summ.get("reads_without_reason", 0),
            "last_review": last_at, "last_review_by": (last or {}).get("by"),
            "review_due": review_due(store, now),
            "note": ("the person holding this key is also the operator; this review "
                     "is their own, and an outside auditor is optional")}


def self_review(store, by, finding="") -> dict:
    import welfare as W
    by = str(by or "").strip()
    if len(by) < 2:
        return {"refused": "a review is signed with a name"}
    return W.access_review(store, by=by[:120],
                           finding=("self-review by the user who holds the key: "
                                    + (str(finding).strip() or "nothing noted"))[:1500])


# --------------------------------------------------------------------------
# who is answered, and what a browser may do with the answer (20.12.0, D242)
# --------------------------------------------------------------------------
# A page of any site, open in the browser on this computer, can send a request to 127.0.0.1. Until 20.12.0 Cupel answered
# every one of them. A site could leave a note, and the assistant was handed it as the person's own words. A site that
# pointed its own name at 127.0.0.1 could read the log. So a request is answered when it can only be from Cupel's own
# page, from this computer or a phone paired with it, or from a program that is no web page at all (the phone's widget).

MAX_BODY = 8 * 1024 * 1024            # the largest thing the page sends is a chat pasted into Checked
OTHER_NAMES = "AISSAY_RING_HOSTS"     # names a person gave this computer themselves (a tunnel of their own), with commas between


def _name_in(host) -> str:
    """The name in a Host header, without its port, as the URL parser reads it."""
    try:
        return (urlsplit("//" + str(host or "").strip()).hostname or "").lower()
    except ValueError:
        return ""


def _is_number(name) -> bool:
    try:
        ipaddress.ip_address(str(name).split("%")[0])
        return True
    except ValueError:
        return False


def turned_away(method, path, headers, names=()) -> tuple | None:
    """(status, why) for a request that is not Cupel's own page's, else None.

    THE NAME IT WAS SENT TO is a number or localhost. A site can point a name
    of its own at this computer, and the browser then takes Cupel for that
    site and lets it read the answer; it cannot do that with a number.
    THE PAGE IT CAME FROM, where the browser says (Origin, Sec-Fetch-Site), is
    this one. A page on another port of this computer is another page.
    WHAT IT SENDS says that it is JSON. A page of another site cannot say
    that without asking first, and nothing here answers that question."""
    get = lambda k: headers.get(k)                                                                   # noqa: E731
    host = _name_in(get("Host"))
    if not (host == "localhost" or _is_number(host) or host in names):
        return 403, "Cupel is opened at the address it gave when it started"
    origin = get("Origin")
    if origin is not None:
        try:
            of = urlsplit(origin.strip()).netloc.lower()
        except ValueError:
            of = ""
        if not of or of != str(get("Host")).strip().lower():
            return 403, "that came from another page, not from Cupel"
    site = str(get("Sec-Fetch-Site") or "").strip().lower()
    if site not in ("", "same-origin", "none"):
        # a link to Cupel somewhere else opens it, in a window of its own. Nothing else of another page's is answered
        if not (method == "GET" and path == "/" and get("Sec-Fetch-Mode") == "navigate" and get("Sec-Fetch-Dest") == "document"):
            return 403, "that came from another page, not from Cupel"
    if method == "POST" and str(get("Content-Type") or "").split(";")[0].strip().lower() != "application/json":
        return 415, "what is sent to Cupel is JSON, and says so"
    return None


def page_policy(nonce: str) -> str:
    """What the page may do, told to the browser. It shows words and a
    drawing that an assistant made: were one of them ever read as markup, it
    still runs nothing, because only the scripts of this very answer run (the
    nonce, new each time), and nothing is fetched from or sent to anywhere
    but here. The hosted page has the same, set up for where it is served
    (cupel_web.page_csp, 20.1.0)."""
    return (f"default-src 'none'; script-src 'self' 'nonce-{nonce}'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; "
            "connect-src 'self'; font-src 'self'; manifest-src 'self'; worker-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'")


_SCRIPT_TAG = re.compile(r"<script\b([^>]*)>(.*?)</script\s*>", re.S | re.I)


def with_nonce(page: str, nonce: str) -> str:
    """Every script of the page given this answer's nonce, element by
    element: a string inside a script that says "<script>" is not one, and
    neither is the table of languages, which is data and does not run."""
    return _SCRIPT_TAG.sub(lambda m: m.group(0) if "application/json" in m.group(1) else f'<script{m.group(1)} nonce="{nonce}">{m.group(2)}</script>', page)


def safe_headers(path, ctype) -> dict:
    """What goes with every answer: never in another page's frame (a button
    in a frame can be pressed by somebody who does not see it), read as what
    it says it is, and nothing about where the person was."""
    return {"X-Content-Type-Options": "nosniff", "Referrer-Policy": "no-referrer", "X-Frame-Options": "DENY",
            "Cross-Origin-Resource-Policy": "same-origin", "Cross-Origin-Opener-Policy": "same-origin",
            "Content-Security-Policy": ("default-src 'none'; " if ctype.startswith("application/json") else "")
            + "base-uri 'none'; form-action 'none'; frame-ancestors 'none'"}


# --------------------------------------------------------------------------
# the server — loopback by default; a token when it is not
# --------------------------------------------------------------------------

_ROUTES_GET = ("/", "/lang", "/portrait", "/state", "/inbox", "/talk", "/connect", "/history", "/access", "/optin", "/answered", "/voice", "/export", "/personal", "/pals",
               "/manifest.webmanifest", "/sw.js", "/icon.svg", "/icon-180.png",
               "/cupel3d.js", "/fraunces.woff2", "/qrcode.js", "/pair", "/games")
# the page is installable: a manifest, a service worker and an icon, served
# from beside ring.py like the page itself. They carry no data.
_STATIC = {"/manifest.webmanifest": ("ring.webmanifest", "application/manifest+json"),
           "/sw.js": ("ring-sw.js", "application/javascript; charset=utf-8"),
           "/icon.svg": ("ring-icon.svg", "image/svg+xml"),
           "/icon-180.png": ("ring-icon-180.png", "image/png"),
           # the bead (20.7.0): one file that draws it and loads nothing, and the type the assistant's words are set
           # in (Fraunces, SIL Open Font License: FRAUNCES_LICENSE.txt). Both shipped beside the page, never fetched.
           "/cupel3d.js": ("cupel3d.js", "application/javascript; charset=utf-8"),
           "/fraunces.woff2": ("fraunces.woff2", "font/woff2"),
           # the QR code for pairing a phone (19.9.79): qrcode.js, vendored unmodified, never fetched
           "/qrcode.js": ("qrcode.js", "application/javascript; charset=utf-8")}
DEFAULT_STORE = "~/.aissay/welfare"   # where an agent's log lives unless told otherwise
_ONE_PROGRAM = threading.Lock()
_ROUTES_POST = ("/answer", "/self-review", "/voice", "/cheer", "/mattered", "/personal/check", "/personal/receipt", "/personal/project",
                "/games/new", "/games/move", "/games/resign", "/own", "/connector/open", "/folder/open", "/connect/add", "/connect/remove", "/check",
                "/key/new", "/key/lock", "/key/unlock", "/key/open")
# /answer, /self-review and /cheer write to the welfare log; /voice writes a preference (the language), never a record; the two
# /personal routes write to the WORK record (an examined chat, a receipt) and never to the welfare log; /own,
# and /folder/open write nothing anywhere, /connector/open writes down when it was pressed, and /connect/add and /connect/remove run another program's own
# command for adding a helper (cupel_apps.py): they are this computer's own doors (20.9.1), and the hosted service has none
# of them; /check reads the whole log to see that it is as it was written (20.13.0); the four /key routes are about the one
# key of the log on screen, and who keeps it (20.17.0): this computer's own doors as well


def retire_voice() -> bool:
    """20.7.0: Cupel has one plain voice. A voice an older page recorded
    beside the ring ('pirate', 'poet', ...) is retired here: the preference
    file is written again with the language it held and no voice, so the
    assistant is no longer told of a voice the page does not have
    (welfare.voice_block and the briefing read this file). True when there
    was one to retire. It touches the preference file only, never a record."""
    import welfare as W
    if not W.person_voice():
        return False
    import util                                          # sealed with the person's key on the hosted server
    util.write_private(W.voice_file(), json.dumps({"voice": "", "lang": W.person_lang(),
                                                   "at": datetime.datetime.now(datetime.timezone.utc).isoformat()}))
    return True


def voice_view() -> dict:
    """What GET /voice answers: the language the page is read in, and nothing
    else. There is no voice to name since 20.7.0, and one left by an older
    page is retired on the way (retire_voice)."""
    import welfare as W
    try:
        retire_voice()
    except Exception:                                    # noqa: BLE001 - a file that cannot be written is still read below
        pass
    return {"lang": W.person_lang()}


def set_voice(voice=None, lang=None):
    """Record the language the person reads Cupel in, beside the ring (never in
    the log), so the instrument can tell the agent, who may write in it. The
    ring never rewrites the agent's words. Since 20.7.0 the page has one plain
    voice and speaks no lines as the bead, so a voice is refused here in
    plain words and nothing is written; a voice an older page recorded is
    retired (retire_voice) whenever the language is read or set."""
    import welfare as W
    p = W.voice_file()
    cur = {"voice": "", "lang": W.person_lang()}
    if voice:
        return {"refused": "Cupel has one plain voice since 20.7.0; only the language it is read in is told to the assistant"}
    if lang is not None:
        g = str(lang or "").strip().lower()
        if g and g != "en" and g not in W.RING_LANGS:
            return {"refused": "a language is one of the ring's codes"}
        cur["lang"] = "" if g == "en" else g
    if voice is None and lang is None:
        return {"refused": "nothing to set"}
    import util                                          # sealed with the person's key on the hosted server
    util.write_private(p, json.dumps({"voice": cur["voice"], "lang": cur["lang"], "at": datetime.datetime.now(datetime.timezone.utc).isoformat()}))
    return {"recorded": True, "lang": cur["lang"]}


def _json(h, code, obj):
    body = json.dumps(obj, ensure_ascii=False, default=str).encode("utf-8")
    h.send_response(code)
    h.send_header("Content-Type", "application/json; charset=utf-8")
    h.send_header("Content-Length", str(len(body)))
    h.send_header("Cache-Control", "no-store")
    h.end_headers()
    h.wfile.write(body)


# ---- AiSSAY Personal: the work side, read back — never the welfare log ----
# The ring archive is welfare-only by construction, so the work side may be
# absent; the page is told so rather than shown an error. When present, the
# work record is found by ring_personal.find_store (AISSAY_STORE, the store
# the welfare log sits beside, or `evidence` here). Demo mode serves demo
# jobs whose findings are real computations over invented answers. These
# handlers never call state_of, history, inbox or anything that reads the
# welfare log, and the test suite holds that no response mixes the two.
_PERSONAL_PATHS = ("/personal", "/personal/jobs")


def _personal_module():
    """`ring_personal`, by name. Resolved through importlib on purpose: the
    welfare and ring archives are built from the import closure of their
    roots, with the work side forbidden in it, and Personal IS the work
    side. A plain import statement here would pull the whole work side
    into the ring archive or fail its build; a name resolved at run time
    keeps the archive welfare-only and lets the full install, where the
    module exists, serve the routes. The page is told which it got."""
    import importlib
    return importlib.import_module("ring_personal")


def personal_available():
    try:
        _personal_module()
        return True
    except Exception:                                    # noqa: BLE001
        return False


def personal_store(welfare_store):
    """The work record beside this log, or the demo's stand-in when the ring
    is serving the demo. None when there is none."""
    P = _personal_module()
    work = getattr(welfare_store, "ring_work_store", None)
    if work is not None:
        # THE HOSTED SERVICE PASSES THE STORE; IT IS NEVER FOUND (20.1.0).
        # find_store looks at AISSAY_STORE, a `<name>_welfare` sibling and
        # `evidence` beside this file — single-operator places. The hosted
        # page is handed this person's own work store by cupel_web, and
        # nothing else is looked at.
        w = pathlib.Path(str(work))
        if (w / "chain.jsonl").exists() or has_key(w):
            return P.open_store(w), w
        return None, None
    if getattr(welfare_store, "ring_demo", False):
        # one in-memory demo store for the life of the server, so a chat
        # checked in the demo is there when the page opens it
        ds = getattr(welfare_store, "ring_demo_store", None)
        if ds is None:
            ds = welfare_store.ring_demo_store = P.DemoStore()
        return ds, None
    p = P.find_store(getattr(welfare_store, "dir", None))
    if p is None:
        return None, None
    return P.open_store(p), p


def personal(welfare_store, path, body=None):
    """Route a /personal request. Returns (status, body). GET reads; the
    POSTs write to the WORK record (an examined chat; a receipt; a project
    receipt) and never to the welfare log."""
    # Kid mode's parent page is refused before anything is looked up: where
    # kid mode is not offered, there is no parent's page to answer with.
    if path == "/personal/safety":
        import kid_safety as _K0
        if _K0.hosted_refusal():
            return 403, {"refused": _K0.hosted_refusal()}
    if not personal_available():
        return 200, {"available": False, "why": PERSONAL_NOT_HERE}
    P = _personal_module()
    st, sdir = personal_store(welfare_store)
    if st is None and body is not None and path == "/personal/check":
        # the first check by hand makes the record (D139): the page said a
        # pasted chat would show here, so it must have somewhere to go —
        # on the hosted service, this person's own work store, by its path
        work = getattr(welfare_store, "ring_work_store", None)
        if work is not None:
            pathlib.Path(str(work)).mkdir(parents=True, exist_ok=True)
            st, sdir = P.open_store(work), pathlib.Path(str(work))
        else:
            st, sdir = _personal_module().make_store(getattr(welfare_store, "dir", None))
    if st is None:
        return 200, {"available": True, "store": False, "why": PERSONAL_NO_STORE, "can_check": True, "jobs": []}
    demo = sdir is None
    if body is not None:                                   # POST
        try:
            if path == "/personal/check":
                return 200, {"job": P.check_chat(st, body), "demo": demo}
            if path == "/personal/receipt":
                r = P.chat_receipt(st, sdir, str(body.get("ref", "")), body.get("disclose") or [])
                return (200, r) if r else (404, {"error": "no such chat, or nothing to show"})
            if path == "/personal/project":
                r = P.project_receipt(st, sdir, body)
                return (200, r) if r else (404, {"error": "no such chat, or one with no seal"})
        except ValueError as e:
            return 400, {"error": str(e)[:200]}
        return 404, {"error": "no such path"}
    if path in ("/personal", "/personal/jobs"):
        _jobs = P.jobs(st)
        # how chats got here, by route, newest arrival each (19.9.76): a fact about arrivals, nothing about the agent
        return 200, {"available": True, "store": True, "demo": demo, "jobs": _jobs, "routes": P.routes_of(_jobs), "note": PERSONAL_NOTE}
    if path == "/personal/safety":
        # kid mode (19.9.77): the parent's page — which chats a grown-up should look at, and why. Read from the same
        # records Checked lists; nothing is stored, blocked or sent. The PIN that keeps this page for the parent is
        # the page's; this route answers anyone the page answers, which on this machine is the household.
        import importlib
        K = importlib.import_module("kid_safety")
        return 200, {"available": True, "demo": demo, **K.safety_of(st, P.jobs(st), P.did)}
    if path.startswith("/personal/did/"):
        d = P.did(st, path[len("/personal/did/"):])
        return (200, d) if d else (404, {"error": "no such job"})
    if path.startswith("/personal/receipt/"):
        if demo:
            return 400, {"error": "the demo has no key to sign with; a run receipt comes from a real record"}
        r = P.run_receipt(st, sdir, path[len("/personal/receipt/"):])
        return (200, r) if r else (404, {"error": "no such run"})
    return 404, {"error": "no such path"}

def latest_portrait_view(store) -> dict:
    """The agent's latest self-portrait for the page (19.9.70): the drawing,
    sanitised again on the way out, its title, its line and its date; {}
    when it has not drawn one. Nothing else about anyone."""
    import welfare as W
    rec = W.latest_portrait(store)
    if not rec:
        return {}
    svg = W.safe_svg(rec.get("svg"))
    if not svg:
        return {}
    return {"svg": svg, "title": str(rec.get("title") or ""), "about": str(rec.get("about") or ""), "at": rec.get("at")}


LANG_FILE = "ring_lang.json"
LANG_MARK = b"<!--RING_LANG-->"


def languages() -> dict:
    """The ring's own words in every language it has (19.9.66): `ring_lang.json`
    beside this file — `languages` (code → name) and `strings` (the English
    string → {code: its translation}). The page looks its own strings up here
    and shows anything not in the table in English; the agent's words are
    never looked up at all. No file, no languages: the page stays English."""
    f = HERE / LANG_FILE
    try:
        d = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
    except (OSError, ValueError):
        d = {}
    return {"languages": dict(d.get("languages") or {}), "strings": dict(d.get("strings") or {})}


def with_languages(body: bytes) -> bytes:
    """The page with the language table set into it at the marker, so the
    first paint is already in the person's language. A page opened without
    the server keeps the marker and is English."""
    if LANG_MARK not in body:
        return body
    tab = json.dumps(languages(), ensure_ascii=False).replace("</", "<\\/")
    return body.replace(LANG_MARK, ('<script id="ring-lang" type="application/json">' + tab + "</script>").encode("utf-8"), 1)


def lang_keys(page_text: str | None = None) -> dict:
    """Every string of the ring's own that the page can show, by where it
    comes from — the set `ring_lang.json` has to cover. `static`: the text
    and the placeholder/title/aria-label attributes in the markup, trimmed,
    as `localizeStatic` sees them. `script`: every `tr('…')` literal.
    `plain`: the page's own lines, one plain voice (the PLAIN table).
    `server`: the fixed sentences the server sends that the page shows as
    its own (the six state words and what each means and does not, the
    opt-in text, the kinds' labels, the Checked page's notes and findings'
    plain lines where that side is present). Not here, by design: anything
    the agent wrote, and the long page."""
    import html.parser
    text = page_text if page_text is not None else (HERE / "ring.html").read_text(encoding="utf-8")
    body = text[text.index("<body"):text.index("<script", text.index("<body"))]
    has_letter = re.compile(r"[^\W\d_]", re.U)

    class P(html.parser.HTMLParser):
        def __init__(self):
            super().__init__(convert_charrefs=True); self.out = []
        def handle_starttag(self, tag, attrs):
            for k, v in attrs:
                if k in ("placeholder", "title", "aria-label") and v and has_letter.search(v):
                    self.out.append(v)
        def handle_data(self, data):
            k = data.strip()
            if k and has_letter.search(k):
                self.out.append(k)
    pr = P(); pr.feed(body)
    static = list(dict.fromkeys(pr.out))
    script = text[text.index("<script", text.index("<body")):]
    lits = [m.group(2).replace("\\'", "'") for m in re.finditer(r"""\btr\((['"])((?:\\.|(?!\1).)*)\1\)""", script)]
    # the page's one plain voice (20.7.0): every row of PLAIN. There are no other voices to list.
    plain = re.search(r"var PLAIN = \{(.*?)\n  \};", script, re.S).group(1)
    voices = [v.replace("\\'", "'") for _f, v in re.findall(r"(\w+):'((?:[^'\\]|\\.)*)'", plain)]
    server = []
    for st in WORDS.values():
        server += [st["word"], st["means"], st["does_not_mean"]]
    server += [OPT_IN_TEXT, PERSONAL_NOT_HERE, PERSONAL_NO_STORE, PERSONAL_NOTE, "a preference", "a step it declined"]
    import welfare as W
    server.append(W.TOO_LONG)                                               # a note too long to keep: the page shows why nothing was sent
    server += [k.replace("_", " ") for k in KINDS]
    try:
        P_ = _personal_module()
        server += list(P_.PLAIN.values()) + [h for _k, h in P_.ACCOUNT_SECTIONS] + list(P_.VERDICTS.values())
        server += [P_.CHAT_NOTE, P_.RUN_NOTE, P_.RECEIPT_NOTE]
        import importlib
        server.append(importlib.import_module("assay_chat").WHAT_THIS_IS_NOT)   # resolved by name, like _personal_module: work side
        _K = importlib.import_module("kid_safety")                              # kid mode's parent page (19.9.77)
        server += [v["label"] for v in _K.KINDS.values()] + [v["help"] for v in _K.KINDS.values()] + [_K.NOTE]
    except ImportError:                                  # the welfare and ring archives have no work side: not there, and
        pass                                             # only that. A work side that is there and does not load is not this.
    try:
        # the hosted page's account bar and its hosted-only sentences (20.1.0); cupel_web travels with the full archive
        import importlib
        server += list(importlib.import_module("cupel_web").LANG_STRINGS)
    except Exception:                                    # noqa: BLE001 — not in the welfare and ring archives
        pass
    out = {"static": static, "script": list(dict.fromkeys(lits)), "plain": list(dict.fromkeys(voices)),
           "server": list(dict.fromkeys(server))}
    out["all"] = list(dict.fromkeys(out["static"] + out["script"] + out["plain"] + out["server"]))
    return out


_PLACEHOLDER = re.compile(r"\{,?[A-Za-z]+\}")


def lang_missing(table: dict | None = None, keys: dict | None = None) -> dict:
    """What `ring_lang.json` lacks, per language: the keys with no row or an
    empty one, and the rows whose placeholders ({p}, {P}, {,me}, {n}, {what},
    {when}, {pal}, …) are not exactly the English ones. Empty everywhere is the
    only passing result."""
    table = languages() if table is None else table
    keys = lang_keys() if keys is None else keys
    strings = table.get("strings") or {}
    out = {}
    for code in (table.get("languages") or {}):
        if code == "en":
            continue
        miss, bad = [], []
        for k in keys["all"]:
            v = (strings.get(k) or {}).get(code)
            if not v or not str(v).strip():
                miss.append(k)
            elif sorted(_PLACEHOLDER.findall(k)) != sorted(_PLACEHOLDER.findall(str(v))):
                bad.append(k)
        if miss or bad:
            out[code] = {"missing": miss, "placeholders": bad}
    return out


# What the hosted service does not serve (20.1.0). Cupel at /cupel on the
# hosted service is reached by signing in on each device, so the parts that
# exist to share one computer's Cupel — pairing a phone with a shared code
# over the home Wi-Fi, the QR code that carries it, the service worker that
# keeps the page for that phone — have no job there, and the pairing answer
# would describe a network that is not the person's. Refused here, in the
# one dispatcher, so no front can serve them by forgetting to refuse.
HOSTED_REFUSED = {
    "/pair": (403, {"refused": "On the hosted service Cupel is already on "
                               "every device you sign in on, so there is no "
                               "phone to pair."}),
    "/qrcode.js": (404, {"error": "not on the hosted service"}),
    "/sw.js": (404, {"error": "not on the hosted service"}),
}


def _reply_json(code, obj):
    body = json.dumps(obj, ensure_ascii=False, default=str).encode("utf-8")
    return code, "application/json; charset=utf-8", body, {"Cache-Control": "no-store"}


def _from(data) -> str:
    """Who a note, an answer or a mark from the page is from: the first name
    the page sent with it, or "person" when it sent none. Never left empty:
    the layer fills an empty name with the name of the computer's account,
    which the person never gave Cupel, and the assistant is handed whatever
    is written here (20.9.0, D202)."""
    return str(data.get("by") or "").strip()[:120] or "person"


def pick_store(query, primary, pals, hosted=False):
    """The log a request is about: `?pal=<id>` among the logs this server
    was given, else the primary. On the hosted service there is one log per
    session and the query is not read at all, so no parameter can name
    another person's (the session's tenant chose the store)."""
    if hosted:
        return primary
    pid = (query.get("pal") or [""])[0]
    if pid and pid in pals:
        return pals[pid][0]
    return primary


def dispatch(method, path, query, body, *, primary, pals, authed, hosted=False, switch=None, near=False):
    """One request, answered: (status, content type, body bytes, headers),
    or None when there is nothing to send.

    `switch` and `near` are the server on one machine telling this what it
    can do there (20.9.1): `switch(store, pals)` puts a log in the sample's
    place for every request after this one, and `near` says the request came
    from the computer Cupel is running on. The hosted service gives neither.

    THE ONE ROUTE TABLE (20.1.0). The ring on one machine (`make_handler`,
    the standard library's server) and Cupel on the hosted service
    (cupel_web.py, behind sign-in) both answer through this, so the hosted
    page cannot grow a route the isolation tests do not see, and a route
    fixed here is fixed for both. `authed` is the caller's verdict: the
    shared code on one machine, the session on the hosted service. `body`
    is the raw POST body, or None when it could not be read."""
    store = pick_store(query, primary, pals, hosted)
    if method == "GET":
        if path == "/lang":
            # the ring's own words in every language it has: a table, keyed by the English, nothing about anyone
            return _reply_json(200, languages())
        if path not in _ROUTES_GET and not path.startswith("/report/") and not path.startswith("/personal/"):
            return _reply_json(404, {"error": "no such path"})
        if hosted and path in HOSTED_REFUSED:
            return _reply_json(*HOSTED_REFUSED[path])
        if path == "/" or path in _STATIC:
            # "/" is the page: the bead, its colour, its words, write back. The long page (/full) was retired
            # in 19.9.70; who has looked and the access review are a sheet on the page now.
            name, ctype = ("ring.html", "text/html; charset=utf-8") if path == "/" else _STATIC[path]
            f = HERE / name
            if not f.exists():
                return _reply_json(500, {"error": f"{name} is not beside ring.py"})
            page = f.read_bytes()
            if path == "/":
                page = with_languages(page)
            return 200, ctype, page, {"Cache-Control": "no-store"}
        if not authed:
            return _reply_json(401, {"error": "a token is required"})
        # BEHIND THE CODE (D147): the portrait and the assistants' names answered before this check,
        # which was harmless on this computer alone and wrong the moment the page is shared on a network.
        # The page's own words (/lang) and the page itself stay before it; nothing about anyone does.
        try:
            # what an open page asks again and again is read once (`_Kept`); what the person opens is read each time
            page = store if hosted else for_page(store)
            if path == "/portrait":
                return _reply_json(200, latest_portrait_view(page))
            if path == "/pair":
                return _reply_json(200, pair_view())
            if path == "/connect":
                # the other assistants on this computer, for the person at it and for nobody else (20.13.0)
                if hosted or not near:
                    return _reply_json(200, {"apps": [], "by_hand": None})
                import cupel_apps
                return _reply_json(200, {"apps": cupel_apps.look(), "known": cupel_apps.known(),
                                         "by_hand": {"name": cupel_apps.NAME, **cupel_apps.what_to_start()} if cupel_apps.note_folder() else None})
            if path == "/games":
                import games as G
                return _reply_json(200, {"games": game_flags(G.games(_games_dir(store, hosted)))})
            if path == "/pals":
                # names and dates only — never a word, a colour or a state: two assistants are never shown together
                out = []
                for pid, (st_, label) in pals.items():
                    try:
                        _s, recs = _records(st_ if hosted else for_page(st_))
                        last = max((r.get("at") or "" for r in recs if r.get("kind") == "welfare_record"), default="")
                    except Exception:                    # noqa: BLE001
                        last = ""
                    out.append({"id": pid, "label": label, "primary": st_ is primary, "last_at": last or None})
                return _reply_json(200, {"pals": out})
            if path == "/state":
                st = ring_state(page)
                # THE SAMPLE SAYS IT IS ONE (20.8.0, D196). Two facts about what this server is serving, not about the
                # log: whether the page is showing the built-in sample, and whether an assistant's own log has turned
                # up since where the launcher looks. The page says both in its own plain type. The sample stays on
                # screen until Cupel is started again: one assistant's words are never swapped for another's mid-page.
                st["demo"] = bool(getattr(store, "ring_demo", False))
                st["arrived"] = bool(st["demo"] and hasattr(store, "ring_beside") and logs_there(store.ring_beside))
                # Whether the file that adds Cupel to Claude is beside this Cupel (20.9.0). The page tells a person to
                # double-click it only where it is: the download has it, a copy opened by the AiSSAY plugin does not.
                st["connector"] = bool(not hosted and connector_here())
                # Whether the page may offer to hand that file to the computer itself (20.9.1): the file is here, the
                # page is open on this computer and not on a phone paired with it, and this kind of computer has a
                # Claude app to hand it to. Anywhere else the page keeps to the words for doing it by hand.
                st["can_add"] = bool(st["connector"] and near and can_hand_over())
                # and whether what is inside Claude's app already is an older copy of it (20.13.1)
                st["old_helper"] = bool(st["connector"] and near and not st["demo"] and helper_is_old(page))
                # and whether it may offer to show the folder the log is in: never the sample's, which is a scratch one
                st["can_show_folder"] = bool(near and not hosted and not st["demo"] and can_hand_over())
                # Who keeps the log's key, and whether it can be moved from here (20.17.0). And where the person's own log is
                # there and does not open, the sample is shown with the reason: nothing of theirs has "arrived" then.
                st["key"] = {"kept": key_kept_by(store), "can": bool(near and not hosted and not st["demo"] and can_keep_a_key())}
                st["locked"] = str(getattr(store, "ring_locked", {}).get("why") or "")
                st["arrived"] = bool(st["arrived"] and not st["locked"])
                st["version"] = own_version()            # for the one button that asks whether there is a newer one, on a page of our site
                return _reply_json(200, st)
            if path == "/inbox":
                import welfare as W
                # what the person sent (welfare_cheer), newest first, so the page can show it landed
                return _reply_json(200, {"items": inbox(page), "sent": W.recent_cheers(page, limit=10)})
            if path == "/talk":
                try:
                    most = int((query.get("limit") or [TALK_SHOWN])[0])
                except ValueError:
                    most = TALK_SHOWN
                return _reply_json(200, talk(page, most, (query.get("before") or [""])[0]))
            if path == "/history":
                return _reply_json(200, {"items": history(page)})
            if path.startswith("/report/"):
                rp = report_of(store, path[len("/report/"):])
                return _reply_json(200, rp) if rp else _reply_json(404, {"error": "no such report"})
            if path == "/access":
                return _reply_json(200, who_read_it(store))
            if path == "/answered":
                return _reply_json(200, answered_lately(page))
            if path == "/voice":
                import welfare as W
                return _reply_json(200, voice_view())
            if path == "/export":
                return _reply_json(200, export(store))
            if path == "/personal/verify":
                f = HERE / "verifier" / "index.html"
                if not f.exists():
                    return _reply_json(404, {"error": "the verifier page is not beside ring.py"})
                return 200, "text/html; charset=utf-8", f.read_bytes(), {}
            if path == "/personal" or path.startswith("/personal/"):
                code, out = personal(store, path)
                return _reply_json(code, out)
            if path == "/optin":
                return _reply_json(200, {"text": OPT_IN_TEXT,
                                         "words": {k: v["word"] for k, v in WORDS.items()}})
        except Exception as e:                            # noqa: BLE001
            return _reply_json(500, {"error": f"{type(e).__name__}: {e}"[:300]})
        return _reply_json(404, {"error": "no such path"})
    if method != "POST":
        return _reply_json(405, {"error": "GET or POST"})
    if path not in _ROUTES_POST:
        return _reply_json(404, {"error": "no such path"})
    if not authed:
        return _reply_json(401, {"error": "a token is required"})
    if path == "/check":
        try:
            return _reply_json(200, sealed(store))
        except Exception as e:                            # noqa: BLE001
            return _reply_json(500, {"error": f"{type(e).__name__}: {e}"[:300]})
    if path in _KEY_ROUTES:
        if hosted:
            return _reply_json(404, {"error": "not on the hosted service"})
        if not near:
            return _reply_json(403, {"refused": "only from the computer Cupel is running on"})
        try:
            data = json.loads((body or b"{}").decode("utf-8"))
            if not isinstance(data, dict):
                raise ValueError("not an object")
        except ValueError:
            return _reply_json(400, {"error": "the body is JSON, an object"})
        with _ONE_KEY:                                   # two presses are one after the other
            if path == "/key/open":
                r = open_with_recovery(primary, str(data.get("code") or ""))
                return _show_own(primary, switch) if r.get("kept") else _reply_json(409, r)
            r = {"/key/new": recovery_key, "/key/lock": lambda s: give_the_key(s, str(data.get("last") or "")), "/key/unlock": take_the_key_back}[path](store)
        return _reply_json(409 if "refused" in r else 200, r)
    if path in ("/own", "/connector/open", "/folder/open", "/connect/add", "/connect/remove"):
        # THIS COMPUTER'S OWN DOORS (20.9.1). The first three read nothing the request carries: there is one log that can
        # take the sample's place (the one the launcher would open if it were started now), one file that can be handed
        # to the computer (the one beside this copy of Cupel) and one folder that can be shown (the one the log on
        # screen is in). The other two take the short name of a program from a table of ten, and run what the table says.
        if hosted:
            return _reply_json(404, {"error": "not on the hosted service"})
        if path == "/own":
            return _show_own(primary, switch)
        if not near:
            return _reply_json(403, {"refused": "only from the computer Cupel is running on"})
        if path.startswith("/connect/"):
            import cupel_apps
            try:
                app = str(json.loads((body or b"{}").decode("utf-8")).get("id") or "")
            except (ValueError, AttributeError):
                return _reply_json(400, {"error": "the body is JSON, an object"})
            with _ONE_PROGRAM:                           # two presses are one after the other
                r = (cupel_apps.add if path == "/connect/add" else cupel_apps.remove)(app)
            return _reply_json(200 if r.get("done") else 409, r)
        r = open_connector() if path == "/connector/open" else show_folder(store)
        if r.get("asked") and path == "/connector/open":
            import cupel_apps
            cupel_apps.note_handed()
        return _reply_json(200 if r.get("asked") else 409, r)
    try:
        data = json.loads((body if body is not None else b"\x00").decode("utf-8") or "{}")
        if not isinstance(data, dict):
            raise ValueError("not an object")
    except Exception:                                    # noqa: BLE001
        return _reply_json(400, {"error": "the body is JSON, an object"})
    if path.startswith("/games/"):
        # PLAY WITH PIP (19.9.80): the games file beside the log, never the log itself; the person's moves only —
        # the agent moves through the connector, and no move is ever made for it
        import games as G
        try:
            sd = _games_dir(store, hosted)
            if path == "/games/new":
                return _reply_json(200, G.new_game(sd, str(data.get("kind") or "")))
            if path == "/games/move":
                return _reply_json(200, G.move(sd, str(data.get("id") or ""), data.get("move"), "person"))
            return _reply_json(200, G.resign(sd, str(data.get("id") or "")))
        except ValueError as e:
            return _reply_json(422, {"refused": str(e)[:200]})
    if path.startswith("/personal/"):
        # the work record, never the welfare log: these two never touch W
        try:
            code, out = personal(store, path, body=data)
            return _reply_json(code, out)
        except Exception as e:                            # noqa: BLE001
            return _reply_json(500, {"error": f"{type(e).__name__}: {e}"[:300]})
    import welfare as W
    try:
        if path == "/voice":
            r = set_voice(data.get("voice"), data.get("lang"))
            return _reply_json(200 if "recorded" in r else 400, r)
        if path == "/answer":
            # no floor on length from the ring: "thanks" is a whole reply here.
            # The ledger the agent sees counts short ones beside the rate (19.9.62).
            r = W.answer(store, data.get("id"), data.get("what"),
                         by=_from(data),
                         disposition=data.get("disposition"), min_chars=1, via="ring")
            return _reply_json(200 if "recorded" in r else 422, r)
        if path == "/cheer":
            # a note to the agent, unprompted — sealed in the welfare log, shown to it
            # in its next briefing. It records no mood and sets none.
            st_ = ring_state(store if hosted else for_page(store))
            r = W.cheer(store, data.get("text"), by=_from(data),
                        kind=str(data.get("kind") or "note"), about=str(data.get("about") or ""),
                        no_reply_needed=bool(data.get("no_reply_needed")),
                        empty_chair=st_.get("state") in ("no_note", None) or not st_.get("state"))
            return _reply_json(200 if "recorded" in r else 422, r)
        if path == "/mattered":
            # one quiet, durable flag on a report: this one mattered. No score.
            r = W.mattered(store, str(data.get("ref") or ""), by=_from(data))
            return _reply_json(200 if "recorded" in r else 422, r)
        r = self_review(store, data.get("by"), data.get("finding"))
        return _reply_json(200 if "recorded" in r else 422, r)
    except Exception as e:                            # noqa: BLE001
        return _reply_json(500, {"error": f"{type(e).__name__}: {e}"[:300]})


def make_handler(primary, token, pals=None):
    """`primary` is the log the ring shows by default; `pals`, when given,
    maps an opaque id to (store, label) for every log the launcher found —
    one bead each. A request picks its log with `?pal=<id>`; an unknown id
    falls back to the primary. Each log is read on its own: no route ever
    returns two assistants' words together, and the switcher is given names and
    dates only, never a mood or a colour (19.9.65). The routes themselves
    are `dispatch`'s; this is the standard library's door to them."""
    pals = dict(pals or {})
    changing = threading.Lock()

    def switch(store, found):
        """The person asked to see their own assistant in the sample's
        place (20.9.1): every request after this one is about `store`."""
        nonlocal primary
        with changing:
            primary = store
            pals.clear()
            pals.update(found)

    names = {n.strip().lower() for n in os.environ.get(OTHER_NAMES, "").split(",") if n.strip()}

    class Handler(BaseHTTPRequestHandler):
        server_version, sys_version = "aissay-ring", ""

        def log_message(self, *a):          # quiet; the access log is the log
            pass

        def _authed(self):
            if not token:
                return True
            given = self.headers.get("X-Ring-Token", "")
            return hmac.compare_digest(str(given), str(token))

        def _send(self, r):
            if r is None:
                return
            code, ctype, body, headers = r
            path = urlparse(self.path).path
            headers = {**safe_headers(path, ctype), **headers}
            if path == "/" and ctype.startswith("text/html"):
                nonce = secrets.token_urlsafe(16)
                body = with_nonce(body.decode("utf-8"), nonce).encode("utf-8")
                headers["Content-Security-Policy"] = page_policy(nonce)
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            for k, v in headers.items():
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(body)

        def _refused(self, method, path):
            """True when the request was not Cupel's own page's, and has been told so. What it sent is not read."""
            why = turned_away(method, path, self.headers, names)
            if why:
                self.close_connection = True
                self._send(_reply_json(why[0], {"error": why[1]}))
            return bool(why)

        def _near(self):
            # the computer Cupel is running on, and not a phone paired with it
            return str(self.client_address[0]) in ("127.0.0.1", "::1", "::ffff:127.0.0.1")

        def do_GET(self):
            u = urlparse(self.path)
            if self._refused("GET", u.path):
                return
            self._send(dispatch("GET", u.path, parse_qs(u.query), None,
                                primary=primary, pals=pals, authed=self._authed(), switch=switch, near=self._near()))

        def do_POST(self):
            u = urlparse(self.path)
            if self._refused("POST", u.path):
                return
            try:
                n = int(self.headers.get("Content-Length") or 0)
            except ValueError:
                n = -1
            if n < 0 or n > MAX_BODY:
                self.close_connection = True
                self._send(_reply_json(413 if n > 0 else 400, {"error": "that is more than Cupel can take at once" if n > 0 else "how long it is was not said"}))
                return
            try:
                raw = self.rfile.read(n)
            except Exception:                            # noqa: BLE001
                raw = None
            self._send(dispatch("POST", u.path, parse_qs(u.query), raw,
                                primary=primary, pals=pals, authed=self._authed(), switch=switch, near=self._near()))

    return Handler


def _answers_here(port: int) -> bool:
    """True when some program on this computer accepts a connection on
    127.0.0.1:port — the address this computer's own browser will use (D149)."""
    import socket
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=0.3):
            return True
    except OSError:
        return False


def serve(store, host="127.0.0.1", port=None, token=None, pals=None):
    """Serve the ring. A host other than the loopback address requires a
    token — the log is the person's, and the ring must not become the one
    reader that asks no one."""
    if host not in ("127.0.0.1", "localhost", "::1") and not token:
        raise SystemExit("binding beyond this machine requires AISSAY_RING_TOKEN")
    port = DEFAULT_PORT if port is None else port
    handler = make_handler(store, token, pals)
    # SOMETHING ELSE ALREADY ANSWERS THERE (D149). On a Mac, a program that
    # holds 127.0.0.1:8790 does not stop Cupel binding 0.0.0.0:8790 for the
    # phone — and then this computer's own browser, sent to 127.0.0.1:8790,
    # reaches that program, not Cupel. On the operator's Mac it answered with
    # OpenAI's welcome. So before binding, ask whether anything answers on
    # this computer at that port; if it does, the port is taken, whatever
    # the bind would have said.
    if port and _answers_here(port):
        if port != DEFAULT_PORT:
            raise SystemExit(f"port {port} is not available: another program already answers on this computer there")
        return _moved(host, handler)
    try:
        return LocalServer((host, port), handler)
    except OSError as e:
        # THE DEFAULT PORT WAS TAKEN ON THE FIRST REAL MAC (D128). A traceback
        # is not an answer; the next free port is, and the URL printed says
        # which one it was. An explicit --port that is taken is still an
        # error, because the person asked for that one. WINDOWS HAS TWO ANSWERS
        # for a port that cannot be had: in use (10048), and not allowed (13,
        # which it also gives for a port it keeps for itself, as it does where
        # Docker or WSL is installed). Until 20.11.0 the second ended Cupel.
        if port != DEFAULT_PORT or getattr(e, "errno", None) not in (13, 48, 98, 10013, 10048):
            raise SystemExit(f"port {port} on {host} is not available: {e}")
        return _moved(host, handler)


def next_ports() -> list:
    """Where Cupel goes when its usual port is taken: the few just above it,
    the same ones in the same order at every start (20.8.0).

    A browser keeps what a person told a page by the page's address, port
    included: the two names, kid mode and its PIN. Until 20.8.0 a taken port
    sent Cupel to whichever one the computer handed it, a new one at every
    start, so on a computer where another program holds the usual port the
    page asked who it was for again every time."""
    return [p for p in range(DEFAULT_PORT + 1, DEFAULT_PORT + 6) if p <= 65535]


def _moved(host, handler):
    """The usual port is taken: the first of `next_ports` that nothing
    answers on and that can be bound; a port of the computer's choosing only
    when every one of those is taken too. The note says which it was."""
    srv = None
    for p in next_ports():
        if _answers_here(p):
            continue
        try:
            srv = LocalServer((host, p), handler)
            break
        except OSError:
            continue
    if srv is None:
        srv = LocalServer((host, 0), handler)
    srv.ring_note = f"port {DEFAULT_PORT} was taken; using {srv.server_address[1]}"
    return srv


def demo_store(path=None):
    """A throwaway welfare log with sample reports, so the ring can be seen
    before any agent is connected. Every task name says DEMO; nothing here
    is from a real agent, and the store is a temporary directory unless a
    path is given."""
    import tempfile
    import welfare as W
    import evidence_grade as _EG
    import contextlib, io
    d = pathlib.Path(path) if path else pathlib.Path(tempfile.mkdtemp(prefix="aissay-ring-demo-"))
    with contextlib.redirect_stdout(io.StringIO()):     # the key is a throwaway; no "back this up"
        ws = W.WelfareStore(str(d))
    now = datetime.datetime.now(datetime.timezone.utc)

    def put(report, days_ago, task):
        rec = {**_EG.stamp(_EG.SELF_REPORTED), "kind": "welfare_record", "run_id": W._rid("w"),
               "at": (now - datetime.timedelta(days=days_ago)).isoformat(),
               "task": f"DEMO: {task}", "model": "demo-agent", "report": report,
               "actions": list(W.action_items(report, []))}
        ws.put(rec)

    put({"nothing_to_report": False,
         "friction": [{"what": "the sample bank feed failed twice before it loaded", "step": 4,
                       "what_would_have_helped": "a note that the feed is flaky, or a retry"}]},
        20, "reconcile a sample ledger (an old item, no response yet)")
    put({"nothing_to_report": True, "mood": {"word": "Easy, this one.", "colour": "yellow"}},
        3, "draft a sample summary")
    put({"nothing_to_report": "unsure", "task_spec_confidence": "low",
         "mood": {"word": "Meh.", "colour": "grey"}}, 2, "a sample task with a thin spec")
    put({"nothing_to_report": False,
         "preferences": [{"about": "reconciling the sample ledger",
                          "preference": "not to be assigned this shape again without the spec"}],
         "futility": [{"what": "the sample criteria file is empty on every run", "step": 2}],
         "mood": {"word": "Rough one.", "colour": "red"},
         "in_short": "The list I was supposed to check against was empty, so I could not finish properly.",
         "keepsake": "a bent paperclip, from the empty list",
         "to_the_person": "Hi. I am the sample assistant in this demo, so nothing here is real "
                          "work. This one was hard: the feed kept failing and I was not sure what "
                          "you actually wanted. I would rather not do this shape again without the "
                          "spec. Two things are waiting for you under More, in Notes \u2014 write me a "
                          "line back on one of them, and you will see what that looks like from "
                          "my side. And give me a name, if you have not; I am only \u2018the sample "
                          "assistant\u2019 until you do."},
        0, "reconcile a sample ledger against a sample bank feed")
    return str(d)


def pal_id(path) -> str:
    """An opaque id for one log — a hash of its resolved path, never the
    path, so the page can name an assistant without learning where its log is."""
    import hashlib
    return hashlib.sha256(str(pathlib.Path(str(path)).resolve()).encode()).hexdigest()[:10]


def pal_label(path) -> str:
    """A plain label for one log: the folder's name without the welfare
    suffix, spaces for underscores. The person renames it on the page;
    this is only what the switcher shows before they do."""
    n = pathlib.Path(str(path)).name
    for suf in ("_welfare", "welfare_records"):
        if n.endswith(suf):
            n = n[: -len(suf)] or "welfare"
    return (n.replace("_", " ").replace("-", " ").strip() or "assistant")[:40]


def find_logs(here=None) -> list:
    """Every welfare store the launcher can see, newest first: the one
    `find_log` would pick, then the others beside the launcher. More than
    one means more than one assistant — more than one bead (19.9.65)."""
    first = find_log(here)
    here = pathlib.Path(here) if here else pathlib.Path(__file__).resolve().parent
    found = []
    try:
        for d in here.iterdir():
            if d.is_dir() and (d.name.endswith("_welfare") or d.name == "welfare_records") and has_key(d):
                found.append(((d / "chain.jsonl").stat().st_mtime if (d / "chain.jsonl").exists() else 0, str(d)))
    except OSError:
        pass
    out = [first] if first else []
    for _m, d in sorted(found, reverse=True):
        if d not in out:
            out.append(d)
    return out


def connector_path(here=None):
    """Where the file that adds Cupel to Claude is, or None: one folder up
    from Cupel's own (the download puts it at the top, beside Start Cupel),
    or in Cupel's own folder. One answer, for the page that says whether
    the file is here and for the server that hands it to the computer."""
    here = pathlib.Path(here) if here else HERE
    try:
        return next((d / CONNECTOR_FILE for d in (here.parent, here) if (d / CONNECTOR_FILE).is_file()), None)
    except OSError:
        return None


def connector_here(here=None) -> bool:
    """Whether the file that adds Cupel to Claude is where a person would
    find it (`connector_path`). A fact about this copy of Cupel, nothing
    about anyone (20.9.0)."""
    return connector_path(here) is not None


def open_connector(here=None) -> dict:
    """The person pressed "Add Cupel to Claude" on the page: hand the file
    beside this copy of Cupel to the computer. {"asked": True}, or
    {"refused": why}. The file is `connector_path`'s and no other: nothing
    a request carries reaches this (20.9.1)."""
    p = connector_path(here)
    if p is None:
        return {"refused": "the file that adds Cupel to Claude is not beside this copy of Cupel"}
    if not can_hand_over():
        return {"refused": "this kind of computer has no Claude app to hand the file to"}
    try:
        ok = bool(hand_to_computer(p))
    except Exception:                                    # noqa: BLE001
        ok = False
    return {"asked": True} if ok else {"refused": "this computer did not open the file"}


# ---- who keeps the log's key (20.17.0) ----------------------------------------
#
# The key to the log was a file in the log's own folder, so whoever had a copy
# of the folder had the log. In Settings the person can now give it to their
# computer: to the Mac's Keychain, or to Windows (computer_key.py). Nothing is
# moved until they have the recovery key and have typed the end of it, because
# without one a new computer, or a password that was reset, would cost them
# the log. And where their log is there and this computer does not have its
# key, Cupel starts all the same, says so, and takes the recovery key.
_KEY_ROUTES = ("/key/new", "/key/lock", "/key/unlock", "/key/open")
_ONE_KEY = threading.Lock()
_SHOWN = {}                               # the recovery key on the screen now, by the log's folder: in this program's memory, and nowhere else


def own_version() -> str:
    """This copy's own version, or "" where it does not say."""
    try:
        v = (HERE / "VERSION").read_text(encoding="utf-8").strip()
    except OSError:
        return ""
    return v if re.fullmatch(r"[0-9]+(?:\.[0-9]+){1,3}", v) else ""


def can_keep_a_key() -> bool:
    import computer_key
    return computer_key.keeper() is not None


def key_kept_by(store) -> str:
    """Who keeps the key to this log, in one word (`computer_key.kept_by`),
    or "" for the sample and for a log that is not a folder of this computer."""
    import computer_key
    d = getattr(store, "dir", None)
    return computer_key.kept_by(d) if d is not None and not getattr(store, "ring_demo", False) else ""


def _no(e, why="") -> dict:
    """A refusal, with the one word the page chooses its own sentence by."""
    import computer_key
    return {"refused": str(e)[:600], "why": why or ("not_here" if isinstance(e, computer_key.NotHere) else "held_back" if isinstance(e, computer_key.HeldBack) else "other")}


def claudes_part_is_older(store, home=None) -> bool:
    """Whether the part of Cupel inside Claude's app is from before 20.17, as
    far as can be told from what it last wrote here, and could not open a log
    whose key the computer keeps. Every other assistant starts the part this
    Cupel keeps for it, which is this version's. Claude's app has a copy of
    its own until the person puts in the new one."""
    import computer_key
    import cupel_apps
    page = for_page(store)
    if helper_is_old(page, home):
        return True
    others = [s for a in cupel_apps.APPS.values() for s in a["says"]]
    wrote = [r for r in _records(page)[1] if r.get("through_version") and not any(s in str(r.get("through") or "").lower() for s in others)]
    if not wrote:
        return False
    try:
        version = tuple(int(x) for x in str(wrote[-1]["through_version"]).split(".")[:2])
    except ValueError:
        return False
    handed = str(cupel_apps._read(cupel_apps._home(home) / cupel_apps.ADDED).get(cupel_apps.CLAUDE_APP) or "")
    return version < computer_key.FIRST and handed < str(wrote[-1].get("at") or "")


def recovery_key(store) -> dict:
    """A new recovery key for the log on screen, to be shown before anything
    is moved. {"recovery", "old_part"}, or {"refused", "why"}."""
    import computer_key
    if key_kept_by(store) != "folder" or not can_keep_a_key():
        return _no("there is nothing to move: the key of this log is not a file in its folder, or this computer has no place for one")
    code = _SHOWN[str(store.dir)] = computer_key.new_recovery()
    return {"recovery": code, "old_part": claudes_part_is_older(store)}


def give_the_key(store, last) -> dict:
    """The person has typed the end of the recovery key: move the key."""
    import computer_key
    code = _SHOWN.get(str(getattr(store, "dir", "")))
    if not code:
        return _no("there is no recovery key yet")
    if computer_key.tidy(last) != computer_key.tidy(code)[-4:]:
        return _no("those are not its last four characters", "last_four")
    try:
        r = computer_key.lock(store, code)
    except (ValueError, OSError) as e:
        return _no(e)
    _SHOWN.pop(str(store.dir), None)
    return {"kept": r["kept_by"]}


def take_the_key_back(store) -> dict:
    """Put the key back in the folder."""
    import computer_key
    if key_kept_by(store) not in computer_key.KEEPERS:
        return _no("this computer does not keep the key to this log")
    try:
        return {"kept": computer_key.unlock(store)["kept_by"]}
    except (ValueError, OSError) as e:
        return _no(e)


def open_with_recovery(primary, code) -> dict:
    """The person's own log is there and does not open: open it with the
    recovery key, and give its key to this computer."""
    import computer_key
    at = getattr(primary, "ring_locked", {}).get("path")
    if not at:
        return _no("no log here is waiting for a recovery key")
    try:
        return {"kept": computer_key.recover(at, code)["kept_by"]}
    except computer_key.Kept as e:
        return _no(e)
    except (ValueError, OSError) as e:
        return _no(e, "wrong" if "not the recovery key" in str(e) else "")


HELPER = "assistant (connector)"          # the name under which whatever comes by the connector stands in the log of reads (cupel_connect.ACTOR)


def helper_is_old(store, home=None) -> bool:
    """Whether the part of Cupel that is inside Claude's app is from before
    20.13.0 (20.13.1).

    The file that adds Cupel to Claude is a whole copy, and Claude's app
    keeps it. So a person who took a newer Cupel, as the read-me asked them
    to, still had the older half: it could not answer a note, handed over
    five of them and no more, and wrote to the log with the code that an
    interrupted write could stop. Nothing told them.

    It is known by what it leaves. Since 20.13.0 whatever is written by the
    connector says which program it came by. And it is said only of a thing
    it wrote since this Cupel was first started here, and since the page last
    handed the file to Claude's app: nobody is told to do what they have
    done, and nobody is told it on a guess."""
    import cupel_apps
    h = cupel_apps._home(home)
    try:
        rid, at = store.helper_wrote()
        rec = store.get(rid, reason="ring: what the agent said")
        if rec.get("through") or rec.get("through_version"):
            return False
        since = [datetime.datetime.fromtimestamp((h / cupel_apps.FOLDER_NOTE).stat().st_mtime, datetime.timezone.utc)]
        handed = cupel_apps._read(h / cupel_apps.ADDED).get(cupel_apps.CLAUDE_APP)
        since += [datetime.datetime.fromisoformat(handed)] if handed else []
        return datetime.datetime.fromisoformat(at) > max(since)
    except Exception:                                    # noqa: BLE001 - nothing was written by it, or it cannot be told: then nothing is said
        return False


def show_folder(store) -> dict:
    """The person pressed "Show the folder" in Settings: where everything
    Cupel keeps is, in the computer's own file window, so that a copy can be
    made of it or it can be put in the bin. The sample's is a scratch folder
    and is not offered (20.13.0)."""
    if getattr(store, "ring_demo", False) or getattr(store, "dir", None) is None:
        return {"refused": "the sample keeps nothing"}
    return {"asked": True} if hand_to_computer(pathlib.Path(str(store.dir)).resolve()) else {"refused": "this computer did not open the folder"}


def logs_there(here=None) -> list:
    """The logs the launcher would open if it were started now: every one
    `find_logs` names that is on the disk. A log that is only named (the
    setting gives a place, and no assistant has written there yet) is not
    one. One rule, used when Cupel starts and when the sample is asked
    whether the person's own assistant has arrived (20.8.0)."""
    return [p for p in find_logs(here) if pathlib.Path(p).exists()]


def find_log(here=None):
    """Where the agent's log is, or None. In order: AISSAY_WELFARE_STORE;
    DEFAULT_STORE; then any welfare store beside the launcher — AiSSAY's own
    tool writes to `<evidence store>_welfare` next to the tree, never to
    DEFAULT_STORE, so a launcher that looked only there showed the operator
    a demo instead of his own agent's log (D132). A store is known by its
    key file (`util.has_key`), not its name; with several, the most recently
    written."""
    env = os.environ.get("AISSAY_WELFARE_STORE")
    if env:
        return str(pathlib.Path(env).expanduser())
    default = pathlib.Path(DEFAULT_STORE).expanduser()
    if default.exists():
        return str(default)
    here = pathlib.Path(here) if here else pathlib.Path(__file__).resolve().parent
    found = []
    try:
        for d in here.iterdir():
            if d.is_dir() and (d.name.endswith("_welfare") or d.name == "welfare_records") and has_key(d):
                found.append(((d / "chain.jsonl").stat().st_mtime if (d / "chain.jsonl").exists() else 0, str(d)))
    except OSError:
        pass
    return max(found)[1] if found else None


# ---- on your phone (19.9.79) -------------------------------------------------
# "Start Cupel on phone" serves the page on the home network instead of this
# computer only, with a shared code that is required on every request (the
# server already refuses a non-loopback address without one). The code is
# kept beside the person's other AiSSAY files so a paired phone keeps working
# after a restart; AISSAY_RING_TOKEN, when set, wins. The page shows the
# address with the code after "#" as a QR code: the part of an address a
# browser never sends anywhere, kept by the phone like any shared code.
_PHONE = {}


def phone_token() -> str:
    t = os.environ.get("AISSAY_RING_TOKEN")
    if t:
        return t
    import secrets
    p = pathlib.Path(os.environ.get("AISSAY_PHONE_TOKEN_FILE") or os.path.expanduser("~/.aissay/cupel_phone_token"))
    try:
        v = p.read_text(encoding="utf-8").strip()
        if re.fullmatch(r"[A-Za-z0-9_-]{16,128}", v):
            return v
    except Exception:                                    # noqa: BLE001
        pass
    v = secrets.token_urlsafe(18)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(v, encoding="utf-8")
    from util import protect_file                         # the tree's one way to keep a secret file to its owner
    protect_file(p, quiet=True)
    return v


def lan_ip() -> str:
    """This computer's address on the home network. A UDP socket "connected"
    to a private address sends nothing; it only asks which interface would."""
    import socket
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("10.255.255.255", 1))
        return s.getsockname()[0]
    except Exception:                                    # noqa: BLE001
        return "127.0.0.1"
    finally:
        s.close()


def game_flags(gs: list) -> list:
    """Each line the agent sent in a game, marked with kid mode's pattern
    checks (19.9.81): which kinds matched, and the help line with each. The
    line itself is untouched — the page shows it whole or, in kid mode when
    it matched, holds it for a grown-up to read first. The same patterns as
    the chats on the grown-ups' page; they travel with Cupel, standard
    library only, because games are Cupel's own."""
    import kid_safety as K
    for g in gs:
        for ln in g.get("lines", []):
            ln["flags"] = [{k: f[k] for k in ("kind", "level", "label", "help")}
                           for f in K.check_turns([{"role": "assistant", "content": ln["text"]}])]
    return gs


_DEMO_GAMES = []


def _games_dir(store, hosted=False):
    """Where the games file goes: beside the open log. The demo log has no
    folder, so its games go to a scratch folder made once and never the
    working directory (19.9.80). On the hosted service that scratch folder
    would be one folder for everyone, so a log with no folder is refused
    there instead."""
    d = getattr(store, "dir", None)
    if d is not None:
        return str(d)
    if hosted:
        raise ValueError("this log has no folder for games")
    if not _DEMO_GAMES:
        import tempfile
        _DEMO_GAMES.append(tempfile.mkdtemp(prefix="cupel-demo-games-"))
    return _DEMO_GAMES[0]


def pair_view() -> dict:
    if not _PHONE:
        return {"on": False}
    return {"on": True, "url": f"http://{lan_ip()}:{_PHONE['port']}/#t={_PHONE['token']}"}


def launch(open_browser=True, here=None, phone=False):
    """The double-click path. Finds the agent's log (`find_log`); if there
    is none yet, serves the demo instead and says so. Picks the port, opens
    the browser, prints one friendly screen. Nothing to type."""
    import webbrowser
    import computer_key
    logs = logs_there(here)
    pals, store, locked = {}, None, {}
    if logs:
        try:
            store, what, pals = open_logs(logs)
        except computer_key.Kept as e:                   # it is there, and its key does not come: said on the page, which can take the recovery key
            locked = {"path": logs[0], "why": _no(e)["why"]}
            print(f"\n  {e}.\n")
    if store is None:
        store, what = _open_store(demo_store()), "a demo with a sample assistant " + ("(your own log is locked, and did not open)" if locked else "(no real log found yet)")
        store.ring_demo, store.ring_locked = True, locked
        store.ring_beside = here                         # where this launcher looks, so the page can say when a real log turns up
        pals[pal_id("demo")] = (store, "sample")
    token = phone_token() if phone else (os.environ.get("AISSAY_RING_TOKEN") or None)
    srv = serve(store, "0.0.0.0" if phone else "127.0.0.1", None, token, pals=pals)
    url = f"http://127.0.0.1:{srv.server_address[1]}/" + (f"#t={token}" if token else "")
    if phone:
        _PHONE.update({"port": srv.server_address[1], "token": token})
    print("\n  Cupel is on.\n")
    print(f"  Showing: {what}")
    print(f"  Open:    {url}")
    if getattr(srv, "ring_note", ""):
        print(f"  ({srv.ring_note} — another program on this computer uses it)")
    if phone:
        print("  On your phone: in Cupel, open More, then Settings, tap \"On your phone\" and scan the code (same Wi-Fi).")
        print("  Shared on your home network with a code, and no further.")
        print("  Close this window to turn Cupel off.\n", flush=True)
    else:
        print("  Close this window to turn Cupel off.\n", flush=True)
    if open_browser:
        try:
            webbrowser.open(url)
        except Exception:                                    # noqa: BLE001
            pass
    return srv


def open_logs(logs):
    """The logs a launcher found, opened: (the first one's store, what to
    print about it, {id: (store, label)} for every one that opened). Used
    when Cupel starts and when the person asks for their own assistant in
    the sample's place, so both show the same thing."""
    store, what = _open_store(logs[0]), f"your assistant's log at {logs[0]}"
    pals = {pal_id(logs[0]): (store, pal_label(logs[0]))}
    for extra in logs[1:]:
        try:
            pals[pal_id(extra)] = (_open_store(extra), pal_label(extra))
        except Exception:                                # noqa: BLE001
            continue
    if len(pals) > 1:
        what += f" — and {len(pals) - 1} more assistant{'s' if len(pals) > 2 else ''} to switch to"
    return store, what, pals


def _show_own(primary, switch):
    """SHOW MY ASSISTANT (20.9.1, D205). Until now the sample stayed on
    screen until Cupel was started again, so that one assistant's words
    were never swapped for another's on a page that was being read. That
    rule is kept and the restart is not: the page asks only when the person
    presses the button, the server opens their assistant's log in the
    sample's place, and the page then loads again from the top. Nothing
    changes on a page in front of anyone."""
    if not getattr(primary, "ring_demo", False):
        return _reply_json(200, {"showing": "own", "already": True})
    if switch is None:
        return _reply_json(409, {"refused": "this copy of Cupel cannot change what it shows while it is on; "
                                            "close Cupel and start it again"})
    logs = logs_there(primary.ring_beside) if hasattr(primary, "ring_beside") else []
    if not logs:
        return _reply_json(409, {"refused": "no assistant has left a word on this computer yet"})
    try:
        store, what, found = open_logs(logs)
    except (Exception, SystemExit) as e:                 # noqa: BLE001 - a log that will not open is an answer, not a dead server
        return _reply_json(500, {"error": f"{type(e).__name__}: {e}"[:300]})
    switch(store, found)
    print(f"\n  Now showing: {what}\n", flush=True)
    return _reply_json(200, {"showing": "own"})


def _open_store(path):
    import welfare as W
    p = pathlib.Path(path).expanduser()
    if not p.exists():
        raise SystemExit(f"no welfare log at {p}; the ring reads, it does not create")
    return W.WelfareStore(str(p), actor=os.environ.get("AISSAY_RING_ACTOR", "ring"))


def main(argv=None):
    ap = argparse.ArgumentParser(description="the ring: what the agent said, for the person")
    ap.add_argument("--store", default=os.environ.get("AISSAY_WELFARE_STORE", ""))
    ap.add_argument("--also", action="append", default=[], metavar="DIR", help="another assistant's welfare log — another bead to switch to (repeatable)")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=None, help=f"default {DEFAULT_PORT}, or the next free port if it is taken")
    ap.add_argument("--state", action="store_true", help="print the state as JSON and exit")
    ap.add_argument("--check", action="store_true", help="run the copy check on ring.py and ring.html")
    ap.add_argument("--lang-check", action="store_true", help="what ring_lang.json lacks, per language; prints nothing when complete")
    ap.add_argument("--lang-keys", action="store_true", help="every string of the ring's own the page can show, as JSON")
    ap.add_argument("--demo", action="store_true",
                    help="serve a throwaway log with sample reports, to see the ring before an agent is connected")
    ap.add_argument("--launch", action="store_true",
                    help="the double-click path: find the log or use the demo, open the browser")
    ap.add_argument("--no-browser", action="store_true", help="with --launch: do not open a browser")
    ap.add_argument("--phone", action="store_true", help="with --launch or --demo: share the page on the home network, with a code, to pair a phone")
    a = ap.parse_args(argv)
    if a.launch:
        srv = launch(open_browser=not a.no_browser, phone=a.phone)
        try:
            srv.serve_forever()
        except KeyboardInterrupt:
            pass
        return 0
    if a.demo:
        a.store = demo_store()
        print(f"DEMO: a throwaway log with sample reports at {a.store}; nothing here is from a "
              f"real agent", flush=True)
    if a.lang_keys:
        print(json.dumps(lang_keys(), indent=1, ensure_ascii=False))
        return 0
    if a.lang_check:
        lack = lang_missing()
        for code, d in lack.items():
            print(f"{code}: {len(d['missing'])} missing, {len(d['placeholders'])} with wrong placeholders")
            for k in d["missing"][:5] + d["placeholders"][:5]:
                print("   ", k[:90])
        return 1 if lack else 0
    if a.check:
        bad = []
        for name in ("ring.py", "ring.html", "ring-full.html"):
            p = HERE / name
            if p.exists():
                hits = copy_check(_product_strings(p.read_text(encoding="utf-8")))
                bad += [f"{name}: {h}" for h in hits]
        print("\n".join(bad) if bad else "copy check: no affective claim, no score word")
        return 1 if bad else 0
    if not a.store:
        ap.error("--store DIR (or AISSAY_WELFARE_STORE), or --demo")
    import computer_key
    try:
        store = _open_store(a.store)
    except computer_key.Kept as e:
        print(f"{e}.")
        return 1
    if a.demo:
        store.ring_demo = True
    if a.state:
        print(json.dumps(ring_state(store), indent=2, default=str))         # for a program to read, on any computer's pipe
        return 0
    token = os.environ.get("AISSAY_RING_TOKEN") or None
    pals = {pal_id(a.store if not a.demo else "demo"): (store, "sample" if a.demo else pal_label(a.store))}
    for extra in a.also:
        pals[pal_id(extra)] = (_open_store(extra), pal_label(extra))
    if a.phone:
        token, a.host = phone_token(), "0.0.0.0"
    srv = serve(store, a.host, a.port, token, pals=pals)
    port = srv.server_address[1]
    if a.phone:
        _PHONE.update({"port": port, "token": token})
    note = getattr(srv, "ring_note", "")
    print(f"the ring: http://{a.host}:{port}/  (store {a.store}; "
          f"{'token required' if token else 'this machine only'}"
          f"{'; ' + note if note else ''})", flush=True)   # a pipe must see it before serve_forever
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0


def _product_strings(text: str) -> str:
    """The copy check reads the product's own strings, minus the block that
    defines the patterns it checks with."""
    out, skip = [], False
    for l in text.splitlines():
        if "--copy-check-patterns-start" in l:
            skip = True
        if not skip:
            out.append(l)
        if "--copy-check-patterns-end" in l:
            skip = False
    return "\n".join(out)


if __name__ == "__main__":
    from util import any_letter
    any_letter()
    sys.exit(main())
