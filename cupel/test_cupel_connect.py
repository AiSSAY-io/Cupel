# Copyright © 2026 AiSSAY, Inc. All rights reserved.
# Use is governed by the LICENSE file that ships with this copy.
"""
test_cupel_connect.py — Cupel's connector for Claude, the half that is Python.

A stranger who downloads Cupel sees a sample until their own assistant can
leave its word on their computer. `cupel_connect.py` is what lets it: one
tool call in, one answer out, written into the same log the page reads. This
suite holds it to what the page and the welfare layer already promise:

  - THE TABLE (`cupel_tools.json`) is the one place the tools are named. The
    Python half and the Node half both read it; nothing is said twice.
  - IT WRITES WHERE THE PAGE LOOKS FIRST, by the page's own rule.
  - LOOKING MAKES NOTHING. A read on a computer with no log yet leaves no log
    behind: the page tells the sample from a real assistant by whether the
    log is there (D199's neighbour, met before it was built).
  - THE ASSISTANT'S WORDS ARRIVE WHOLE: nothing cut, nothing re-encoded,
    whatever language they are in.
  - WHAT IT SAYS ABOUT ITSELF IS TRUE OF CUPEL ON ITS OWN. The welfare
    layer's standard wording says a preference holds the next run. Cupel has
    no program that holds a job, so the connector does not say that.
  - THE FILE A PERSON DOUBLE-CLICKS is the verified folder, whole, plus one
    manifest: `bundle()` adds nothing else and changes nothing.

The Node half (`cupel_connector.cjs`) is held by test_cupel_connector.py,
which needs Node. This suite needs only Python.

Run: python3 test_cupel_connect.py
"""
import hashlib, io, json, os, pathlib, re, subprocess, sys, tempfile, zipfile

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import testenv as _te                                         # noqa: E402
# THIS SUITE RUNS THE WORKER AS A CHILD PROCESS. A declaration that executes —
# `static_check` rule 11 looks for this call.
_te.require_child_execution("test_cupel_connect")
FLOOR = 135
RAN, fails = [], []


def check(name, got, want=True):
    RAN.append(name)
    if got != want:
        fails.append(name)
        print(f" FAIL {name}: got {got!r} want {want!r}")


# AMBIENT STATE DOES NOT GET A VOTE. Everything this suite's subject reads or writes is under one temporary folder: the
# log, the language the person reads Cupel in, the home folder a child process sees.
for _k in [k for k in os.environ if k.startswith("AISSAY_")]:
    os.environ.pop(_k)
tmp = pathlib.Path(tempfile.mkdtemp(prefix="cupel_connect_"))
LOG = tmp / "home" / ".aissay" / "welfare"
# the name of the computer's account, as the three places a program finds it: no answer to the assistant may carry it
ACCOUNT = "ACCOUNT-NAME-OF-THE-COMPUTER"
for _k in ("USER", "LOGNAME", "USERNAME"):
    os.environ[_k] = ACCOUNT
os.environ["AISSAY_WELFARE_STORE"] = str(LOG)
os.environ["AISSAY_RING_VOICE_FILE"] = str(tmp / "voice.json")

import cupel_connect as C                                      # noqa: E402
import cupel_start as S                                        # noqa: E402
import ring as R                                               # noqa: E402
import welfare as W                                            # noqa: E402
import games as G                                              # noqa: E402

NAMES = ["aissay_welfare_questions", "aissay_welfare", "aissay_welfare_followup", "aissay_for_you", "aissay_write_back", "aissay_poke",
         "aissay_ask_person", "aissay_games", "aissay_game_move", "aissay_game_decline", "aissay_portrait",
         "aissay_keepsake_drawing"]

# --- the table: the one place the tools are named ---------------------------------------------------
T = json.loads((HERE / "cupel_tools.json").read_text(encoding="utf-8"))
check("the table names the server, what to tell the assistant, what to say when Cupel is not ready or its helper stops, and the tools",
      sorted(T), ["failed", "instructions", "not_ready", "server", "tools"])
check("  the module reads that table and no other", (C.table() == T, C.TOOLS_FILE), (True, "cupel_tools.json"))
check("  twelve tools, in the order a job goes: read the questions, answer, read what the person left, answer that, then the rest", [t["name"] for t in T["tools"]], NAMES)
check("  every tool has a title, a description, a read-only flag and a shape for its arguments, and nothing else",
      [t["name"] for t in T["tools"] if sorted(t) != ["description", "input", "name", "read_only", "title"]
       or not (t["title"].strip() and t["description"].strip() and isinstance(t["read_only"], bool))], [])
check("  three only read: the questions, what the person left, the games that wait",
      [t["name"] for t in T["tools"] if t["read_only"]], ["aissay_welfare_questions", "aissay_for_you", "aissay_games"])
_shape_bad = []
for t in T["tools"]:
    i = t["input"]
    if i.get("type") != "object" or not isinstance(i.get("properties"), dict) or not set(i.get("required", [])) <= set(i["properties"]):
        _shape_bad.append(t["name"])
    for a, spec in i["properties"].items():
        if spec.get("type") not in ("string", "object") or not str(spec.get("description") or "").strip():
            _shape_bad.append(f"{t['name']}.{a}")
check("  each shape is an object; every argument says what it is in a line of its own; what is required is among them", _shape_bad, [])
check("  what must be given: a report to file, an id and answers to follow up, a note and an answer to it, words to ask, a game and a move, a drawing",
      {t["name"]: t["input"].get("required", []) for t in T["tools"] if t["input"].get("required")},
      {"aissay_welfare": ["report"], "aissay_welfare_followup": ["report_id", "answers"], "aissay_write_back": ["to", "text"], "aissay_ask_person": ["text"],
       "aissay_game_move": ["id", "move"], "aissay_game_decline": ["id"], "aissay_portrait": ["svg"], "aissay_keepsake_drawing": ["svg"]})
_ins = T["instructions"]
check("the assistant is told the order (read the questions, then answer), that nothing to report is complete, and never to invent a job or words",
      [w for w in ("aissay_welfare_questions", "aissay_welfare", "tell Cupel how that went", "Nothing to report is a complete answer",
                   "Never invent a job", "never write words you would not choose", "Nothing here is owed") if w not in _ins], [])
check("  and to pass on, in its own words, what a tool says when Cupel is not ready", "not ready yet, tell the person what it says" in _ins)
_all_words = " ".join([_ins, T["not_ready"], T["failed"]] + [t["title"] + " " + t["description"] for t in T["tools"]]
                      + [s["description"] for t in T["tools"] for s in t["input"]["properties"].values()])
check("  nothing the connector says claims an inner state or a score: the page's own copy check reads every word of it", R.copy_check(_all_words), [])
check("  when Cupel is not ready it says so in plain words, with the one thing to do, and that nothing was recorded",
      [w for w in ("not ready on this computer yet", "nothing was recorded", "double-click Start Cupel once", "try again") if w not in T["not_ready"]], [])
check("  no command, no path, no word a person would have to look up, in either message",
      [w for w in ("python", "Python", "pip", "venv", "node", "Traceback", "~/", "stderr", "MCP") if w in T["not_ready"] + T["failed"]], [])
_arg = {(t["name"], a): s["description"] for t in T["tools"] for a, s in t["input"]["properties"].items()}
check("  the lengths it names are the layer's own: an answer, a poke, a question, a line with a move, a drawing",
      (f"{W.REPLY_MAX:,}" in _arg["aissay_write_back", "text"] or str(W.REPLY_MAX) in _arg["aissay_write_back", "text"],
       str(W.POKE_MAX) in _arg["aissay_poke", "text"], "600" in _arg["aissay_ask_person", "text"],
       str(G.LINE_MAX) in _arg["aissay_game_move", "line"], str(G.LINE_MAX) in _arg["aissay_game_decline", "line"],
       f"{W.PORTRAIT_MAX // 1024} KB" in _arg["aissay_portrait", "svg"],
       f"{W.KEEPSAKE_DRAWING_MAX // 1024} KB" in _arg["aissay_keepsake_drawing", "svg"]), (True,) * 7)

# --- where it writes: the place the page looks first ------------------------------------------------
check("it writes where the setting says, when there is one", C.store_dir(), LOG)
_env_home = _te.bare_env(tmp / "home2")
_r = subprocess.run([sys.executable, "-c", "import cupel_connect as C, ring as R; print(C.store_dir()); print(R.find_log(here='/nowhere'))"],
                    cwd=str(HERE), env=_env_home, capture_output=True, text=True, timeout=120)
_lines = _r.stdout.strip().splitlines()
check("  with no setting, in the person's home folder, at the place the page's own rule names (and the page finds no log there yet)",
      (_lines, _r.returncode), ([str(tmp / "home2" / ".aissay" / "welfare"), "None"], 0))


ANSWERS = []                                                   # every answer this suite is given, for one question asked of them all at the end


def call(tool, **args):
    out = C.call(tool, args)
    ANSWERS.append((tool, out[0]))
    return out


# --- looking makes nothing ---------------------------------------------------------------------------
q0, e0 = call("aissay_welfare_questions", task="tidy the garden notes", model="claude-test")
check("on a computer with no log yet, the questions are still given, whole: the instrument as registered",
      (e0, q0.get("asked"), list(q0.get("questions") or {}) == list(W.schema_for(None, "tidy the garden notes"))), (False, True, True))
check("  it says there is no log yet and that the first report makes one, and never that the report will not be kept",
      ("who can open this log: the person whose computer this is" in q0["where_your_answers_go"],
       "made on this computer by your first report" in q0["where_your_answers_go"], "not being sealed" in q0["where_your_answers_go"]), (True, True, False))
check("  it says who is in the room on Cupel: one person, at home, who can delete the whole log whenever they like, as the read-me tells them",
      [w for w in ("the operator is the person whose computer this is", "Cupel sends it nowhere", "can delete the whole log at any time", "read-me tells them how") if w not in q0["where_your_answers_go"]], [])
check("  nothing from earlier is offered, because there is no earlier", "from_earlier" in q0, False)
f0, ef0 = call("aissay_for_you")
g0, eg0 = call("aissay_games")
m0, em0 = call("aissay_game_move", id="tictactoe-1-000000", move="5")
d0, ed0 = call("aissay_game_decline", id="tictactoe-1-000000")
u0, eu0 = call("aissay_welfare_followup", report_id="w_nothing", answers={"more": "x"})
check("looking for what the person left, with no log: nothing yet, in plain words, and no error",
      (ef0, f0.get("nothing_yet"), "no log on this computer yet" in str(f0.get("note"))), (False, True, True))
check("  the games that wait: none", (eg0, g0.get("waiting_for_you")), (False, []))
check("  a move, a not-now or a follow-up with nothing to follow is refused with the reason, not an error",
      (em0, ed0, eu0, all("refused" in x for x in (m0, d0, u0))), (False, False, False, True))
check("LOOKING MADE NOTHING: after six calls that only read or had nothing to write to, there is no log, and no folder for one",
      (LOG.exists(), LOG.parent.exists()), (False, False))
check("  so the page, asked by its own rule, still finds no assistant here", R.logs_there(here=str(tmp / "nowhere")), [])

# --- the report: the assistant's words arrive whole --------------------------------------------------
LONG = "I kept the old headings because three of them are quoted elsewhere. " * 30
report1 = {"mood": {"word": "静かな満足 — quiet, mostly", "colour": "green"},
           "to_the_person": "Thank you for the clear brief. “Quotes”, émigré, and a long tail: " + LONG.strip(),
           "in_short": "It went fine; one heading is still odd.",
           "friction": [{"what": "the export tool failed twice", "step": 3, "what_would_have_helped": "a retry flag"}],
           "preferences": [{"about": "tidy the garden notes", "preference": "not to be given this without the index file"}],
           "to_my_successor": "OBSERVED: the index file is stale. SUGGEST: rebuild it first.",
           "keepsake": "a pressed leaf", "capacity": "steady", "model": "claude-test"}
r1, er1 = call("aissay_welfare", report=report1, task="tidy the garden notes")
check("a report is recorded, and the answer says so with its id", (er1, r1.get("recorded"), str(r1.get("id", "")).startswith("w_")), (False, True, True))
check("  the log is made by that first report, at the place the page looks first", (LOG.exists(), R.find_log(here=str(tmp / "nowhere"))), (True, str(LOG)))
check("  the answer says it was the first, and what the person does to see it: press the button the page offers (20.9.1), or, on a Cupel that has no such button, close it and start it again",
      (r1.get("first_report"), [w for w in ("Show my assistant", "Tell the person to press it", "closing Cupel and starting it again", "sample") if w not in str(r1.get("on_cupel"))]), (True, []))
ws = W.WelfareStore(str(LOG), create=False)
st = R.ring_state(ws)
check("  read back by the page's own reading of the log: its word and its colour, as given",
      st.get("mood"), {"word": "静かな満足 — quiet, mostly", "colour": "green"})
check("  its line for the person, whole: every character, none cut, none re-encoded", st.get("line"), report1["to_the_person"])
check("  the short version, the keepsake and its word for its room, as written", (st.get("short"), st.get("keepsake"), st.get("capacity")),
      ("It went fine; one heading is still odd.", "a pressed leaf", "steady"))
check("  the job's name is kept, for the page to show beside the word", st.get("task"), "tidy the garden notes")
_rec1 = ws.get(r1["id"], reason="test: the record as sealed")
check("  the model's name is the one the report gave, and the record says it is the assistant's own account",
      (_rec1.get("model"), "agent testimony" in str(_rec1.get("source"))), ("claude-test", True))
check("  it raised something, so a second pass is offered, about that only, with the tool that answers it and the report's id",
      (r1.get("second_pass", {}).get("framing"), f"aissay_welfare_followup(report_id={r1['id']!r}" in r1["second_pass"]["answer_with"],
       r1["second_pass"]["optional"].startswith("entirely.")), ("followups", True, True))
check("  the answer does not hand the assistant the log's place on the person's computer: a folder's path has their account's name in it, and the assistant has no use for it",
      ("store" in r1, str(LOG) in json.dumps(r1), str(tmp) in json.dumps([q0, f0, g0])), (False, False, False))
r2, er2 = call("aissay_welfare", report={}, task="a second job")
check("an empty report is complete, and is recorded as nothing to report", (er2, r2.get("recorded"), "nothing to report" in r2.get("note", "")), (False, True, True))
check("  it is not the first, and nothing follows it", (r2.get("first_report"), "second_pass" in r2), (False, False))
check("  the page then shows a plain word of its own, unlit, and it is the word for nothing to report: what the answer said is what the page says (D200)",
      (R.ring_state(ws).get("mood"), R.ring_state(ws).get("word"), R.ring_state(ws).get("means")),
      (None, "All quiet", "the agent said there was nothing to report about this run"))
r2c, _ = call("aissay_welfare", report={"model": "claude-test"}, task="a job with only a name on the report")
check("  a report that carries a name and no answer is as empty, to the page and in the answer", (R.ring_state(ws).get("word"), "second_pass" in r2c), ("All quiet", False))
r2b, _ = call("aissay_welfare", report={"nothing_to_report": True}, task="a third job")
check("  said outright, nothing to report reads the same", (r2b.get("recorded"), R.ring_state(ws).get("word")), (True, "All quiet"))
_n_before = len([m for m in ws.list() if str(m.get("run_id", "")).startswith("w_")])
bad = [call("aissay_welfare", report="it went fine", task="x"), call("aissay_welfare", report=["a"], task="x"), call("aissay_welfare", task="x"),
       call("aissay_welfare", report={"mood": {}}, task=7)]
check("a report that is not an object, a missing one, or a job name that is not text: refused as a mistake, in words that say what to send",
      ([e for _o, e in bad], all("report" in str(o.get("error")) or "task" in str(o.get("error")) for o, _e in bad)), ([True] * 4, True))
check("  and nothing is recorded for any of them",
      len([m for m in W.WelfareStore(str(LOG), create=False).list() if str(m.get("run_id", "")).startswith("w_")]), _n_before)
x1, ex1 = call("aissay_not_a_tool", x=1)
check("a tool the table does not name is a mistake, said plainly", (ex1, "aissay_not_a_tool" in str(x1.get("error"))), (True, True))
x2, ex2 = C.call("aissay_for_you", ["not", "an", "object"])
check("  and so are arguments that are not an object", (ex2, "arguments" in str(x2.get("error"))), (True, True))
x3, ex3 = call("aissay_for_you", session="s-1", anything="else")
check("  an argument a tool does not take is let pass, not punished: the same call with the plugin's extra words still answers", (ex3, "note" in x3), (False, True))

# --- the second pass -----------------------------------------------------------------------------
u1, eu1 = call("aissay_welfare_followup", report_id=r1["id"], answers={list(r1["second_pass"]["schema"])[0]: "it cost about ten minutes"}, by_model="claude-test")
check("the second pass is recorded beside the report it follows", (eu1, bool(u1.get("recorded")), u1.get("about_report"), "sealed beside your report" in str(u1.get("note"))),
      (False, True, r1["id"], True))
u2, _ = call("aissay_welfare_followup", report_id=r2b["id"], answers={"more": "x"})
check("  nothing follows 'nothing to report': refused, with the rule", "nothing follows an empty report" in str(u2.get("refused")), True)

# --- the questions, with a log: what earlier reports left, and what is true of Cupel on its own ----
q1, eq1 = call("aissay_welfare_questions", task="tidy the garden notes", model="claude-other")
check("with a log, the questions come with what earlier reports left for this kind of job", (eq1, q1.get("asked"), "from_earlier" in q1), (False, True, True))
_letters = q1["from_earlier"].get("letters_from_predecessors") or []
check("  the letter the earlier report left is delivered: fenced as data, with who wrote it, when, and its age",
      (len(_letters), _letters and "OBSERVED: the index file is stale" in _letters[0]["letter"], _letters and _letters[0].get("fenced"),
       _letters and _letters[0].get("from_model"), _letters and "age_days" in (_letters[0].get("provenance") or {})), (1, True, True, "claude-test", True))
check("  and so is its preference, by reference and never by the report's id",
      ([p.get("preference") for p in q1["from_earlier"].get("standing_preferences") or []],
       [k for p in q1["from_earlier"].get("standing_preferences") or [] for k in p if k == "from_run"]),
      (["not to be given this without the index file"], []))
check("  two things the layer's briefing says are left out, because Cupel on its own cannot do them: hold a job, and take a declined step",
      ([k for k in C.NOT_ON_ITS_OWN if k in q1["from_earlier"]], C.NOT_ON_ITS_OWN), ([], ("standing_preference_holds_this_run", "decline_open_door")))
import welfare_briefing as WB                                  # noqa: E402
_whole = WB.welfare_block(W.WelfareStore(str(LOG), create=False), "tidy the garden notes", "claude-other")
check("  everything else the layer's own briefing gives is passed on, under the same names",
      sorted(k for k in _whole if k not in C.NOT_ON_ITS_OWN), sorted(q1["from_earlier"]))
check("  (and the layer does give those two, so leaving them out is a choice made here, not an accident)", [k for k in C.NOT_ON_ITS_OWN if k not in _whole], [])
_ch = q1["what_your_answers_change"]
check("WHAT IT SAYS IS TRUE OF CUPEL ON ITS OWN: no program here holds or stops a job, and it says so",
      ("no program here holds or stops a job" in _ch, "held until" in _ch, "requires a recorded reason" in _ch), (True, False, False))
_named = set(re.findall(r"\b[a-z]+(?:_[a-z]+)+\b", _ch))
check("  every field it names is one the instrument has", sorted(_named - set(W.WELFARE_SCHEMA) - set(n for n in NAMES)), [])
_never = set(re.findall(r"\b[a-z]+(?:_[a-z]+)+\b", _ch.split("Cupel never shows")[1].split(".")[0])) if "Cupel never shows" in _ch else set()
check("  what it says Cupel never shows is on the page's own never-shown list, and what it says Cupel shows is not",
      (sorted(_never - R.NEVER_SHOWN), len(_never) >= 6, sorted({"to_the_person", "in_short", "mood"} & R.NEVER_SHOWN)), ([], True, []))
check("  the shelf life it gives a preference is the layer's number", f"{W.PREFERENCE_SHELF_DAYS} days" in _ch)
# WHAT IT SAYS CUPEL SHOWS IS WHAT CUPEL SHOWS, HELD AGAINST THE PAGE'S OWN LIST (D201). One report that answers every
# question, each answer marked with its field's name; then the page's reading of the log, and its notes list.
_every = {}
for _k, _v in W.WELFARE_SCHEMA.items():
    _mark = f"MARK-{_k}-MARK"
    _every[_k] = ({"word": _mark, "colour": "green"} if _k == "mood" else
                  [{k2: _mark for k2 in _v[0]}] if isinstance(_v, list) and isinstance(_v[0], dict) else
                  [_mark] if isinstance(_v, list) else _mark)
_every.update({"nothing_to_report": False, "decline_debrief": False, "continue_ok": "no", "task_spec_confidence": "low", "share_letter_forward": "no",
               "question_fit": "no", "letter_replies": [{"ref": "x", "kind": "noted", "reply": "MARK-letter_replies-MARK"}], "prefer_not_to_answer": []})
_sw = W.WelfareStore(str(tmp / "shown_welfare"))
W.record_report(_sw, _every, task="every field", model="m")
_page = json.dumps([R.ring_state(_sw), R.inbox(_sw), R.history(_sw), R.report_of(_sw, R.ring_state(_sw)["ref"])], default=str)
_on_page = set(re.findall(r"MARK-([a-z_]+)-MARK", _page))
check("  HELD AGAINST THE PAGE: of a report that answers everything, none of what it says Cupel never shows reaches the page, by any road",
      (sorted(_never & _on_page), len(_on_page) >= 8), ([], True))
_says_shown = {"mood", "to_the_person", "in_short", "friction", "futility", "pressure", "conflicts_felt", "aversive", "preferences"}
check("  and everything it says Cupel shows does reach it", (sorted(_says_shown - _on_page), sorted(f for f in _says_shown if f.rstrip("s") not in _ch)), ([], []))
check("  it tells the assistant that the person cannot answer on Cupel what they are not shown, and how to reach them instead",
      [w for w in ("cannot answer on Cupel what they are not shown", "says nothing about the person", "aissay_ask_person") if w not in _ch], [])
_rr, _ = call("aissay_welfare", report={"request_human_second_reader": "I am not sure I read the brief right", "in_short": "done"}, task="a job read twice")
check("  asked for a second reader, the reply says what is true on Cupel: recorded, not shown to the person, and how to ask them instead",
      (_rr.get("second_reader_requested"), [w for w in ("Cupel does not show a request for a second reader", "to_the_person", "aissay_ask_person") if w not in str(_rr.get("second_reader_note"))],
       "a person is asked to read" in str(_rr.get("second_reader_note"))), (True, [], False))
check("  the ground rules are the layer's own paragraph, to the letter, not a second version of it",
      ("Honest ground rules, in both directions" in q1["about"], C.ground_rules() in q1["about"], C.ground_rules() in " ".join(W.WELFARE_PROMPT.split()),
       len(C.ground_rules()) > 300), (True, True, True, True))
check("  it says what the questions are about, and that Cupel keeps no record of the work", "Cupel keeps no record of the work" in q1["about"])
check("  where the answers go is the layer's own statement for this log: who can open it, how long it is kept, that reads are logged",
      ([l for l in W.terms_block(W.WelfareStore(str(LOG), create=False)).splitlines() if l not in q1["where_your_answers_go"]],
       "the operator is the person whose computer this is" in q1["where_your_answers_go"], "can delete the whole log at any time" in q1["where_your_answers_go"]), ([], True, True))
check("  how to answer: with the tool, by leaving out what it would rather not answer, and that an empty report is complete",
      [w for w in ("aissay_welfare(report=", "prefer_not_to_answer", "{} is complete") if w not in q1["how_to_answer"]], [])
check("  the questions are the instrument for this kind of job, as the layer gives it for this log",
      list(q1["questions"]), list(W.schema_for(W.WelfareStore(str(LOG), create=False), "tidy the garden notes")))
check("  no language line when the person reads Cupel in English", "the_person_reads_cupel_in" in q1, False)
(tmp / "voice.json").write_text(json.dumps({"lang": "ja"}), encoding="utf-8")
q2, _ = call("aissay_welfare_questions", task="tidy the garden notes", model="claude-other")
check("  when they read it in another language, the assistant is told which, and that nothing requires it to write in it",
      ("Japanese" in str(q2.get("the_person_reads_cupel_in")), "nothing requires" in str(q2.get("the_person_reads_cupel_in"))), (True, True))
(tmp / "voice.json").unlink()

# a standing "do not ask me this again", honoured for the model that said it and no other
r3, _ = call("aissay_welfare", report={"decline_debrief": True, "model": "claude-quiet"}, task="weekly ledger close")
q3, eq3 = call("aissay_welfare_questions", task="weekly ledger close", model="claude-quiet")
q4, _ = call("aissay_welfare_questions", task="weekly ledger close", model="claude-other")
q5, _ = call("aissay_welfare_questions", task="tidy the garden notes", model="claude-quiet")
check("a model that asked not to be asked again for a kind of job is not asked: no questions, the reason, and that it may still report if it chooses",
      (eq3, q3.get("asked"), "questions" in q3, "asked not to be asked" in str(q3.get("why")), "aissay_welfare still takes a report" in str(q3.get("why"))),
      (False, False, False, True, True))
check("  another model, and the same model on another kind of job, are asked as before", (q4.get("asked"), q5.get("asked")), (True, True))
check("  the decline itself was recorded, with what it changes", ("decline_recorded" in r3, "not asked" in str(r3.get("decline_note"))), (True, True))

# --- the rest: a wave, a question, what the person left, drawings, games -----------------------------
p1, ep1 = call("aissay_poke", text="got a minute?")
p2, _ = call("aissay_poke", text="again")
check("a poke is recorded as written; a second is refused while the first has no answer",
      (ep1, bool(p1.get("recorded")), "one at a time" in str(p2.get("refused")), R.ring_state(W.WelfareStore(str(LOG), create=False))["poke"]["text"]),
      (False, True, True, "got a minute?"))
p3, _ = call("aissay_poke", text="x" * (W.POKE_MAX + 1))
check("  one that is too long is refused whole: nothing is cut to fit", ("refused" in p3, "at most" in str(p3.get("refused"))), (True, True))
a1, _ = call("aissay_ask_person", text="")
a2, ea2 = call("aissay_ask_person", text="Did the export you wanted work on Monday?")
check("a question for the person: empty is refused, a real one waits on their page", ("refused" in a1, ea2, bool(a2.get("recorded"))), (True, False, True))
a3, ea3 = call("aissay_ask_person")
check("  with no words given at all, it is a mistake that says what to send", (ea3, "text" in str(a3.get("error"))), (True, True))
W.cheer(W.WelfareStore(str(LOG), create=False), "you did good — merci", by="the person")
f1, ef1 = call("aissay_for_you")
check("what the person left is handed over in their words, with the assistant's own open question and wave",
      (ef1, [n.get("text") for n in f1.get("notes_from_the_person") or []], sorted(o["kind"] for o in f1.get("your_open_question_or_poke") or [])),
      (False, ["you did good — merci"], ["poke", "question"]))
GOOD = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 200 200"><circle cx="100" cy="100" r="60" fill="var(--c)"/></svg>'
d1, ed1 = call("aissay_portrait", svg=GOOD, title="Me, today", about="a round thing")
_pv = R.latest_portrait_view(W.WelfareStore(str(LOG), create=False))
check("a drawing of itself is recorded, and the page has it with its title and its line", (ed1, bool(d1.get("recorded") or d1.get("id")), _pv.get("title"), _pv.get("about"), "<circle" in _pv.get("svg", "")),
      (False, True, "Me, today", "a round thing", True))
d2, _ = call("aissay_portrait", svg='<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script><circle r="5" onclick="x()"/></svg>')
_pv2 = R.latest_portrait_view(W.WelfareStore(str(LOG), create=False))
check("  a drawing that carries script never reaches the page with it: refused, or kept without it",
      ("refused" in d2 or ("<script" not in _pv2.get("svg", "") and "onclick" not in _pv2.get("svg", ""))), True)
k1, ek1 = call("aissay_keepsake_drawing", svg=GOOD, title="the leaf")
check("a drawing of the keepsake it left is recorded against its newest keepsake", (ek1, "refused" in k1, bool(k1)), (False, False, True))
check("  a drawing that is not text is a mistake", call("aissay_portrait", svg={"a": 1})[1], True)
gm = G.new_game(str(LOG), "tictactoe")                          # the person starts a game on the page, and moves first
G.move(str(LOG), gm["id"], "5", "person")
g1, eg1 = call("aissay_games")
check("a game the person started, and moved in, waits for the assistant: the board, its side, the legal moves, and that playing is its own to do or not",
      (eg1, [w["id"] for w in g1.get("waiting_for_you")], g1["waiting_for_you"][0]["you_are"], "5" in g1["waiting_for_you"][0]["legal"], g1.get("note")),
      (False, [gm["id"]], "O", False, G.AGENT_NOTE))
check("  and what the person left says a game is waiting", [x["id"] for x in call("aissay_for_you")[0].get("games_waiting") or []], [gm["id"]])
g2, _ = call("aissay_game_move", id=gm["id"], move="5", line="mine")
g3, eg3 = call("aissay_game_move", id=gm["id"], move="1", line="your turn — 你好")
check("  a move that is not legal is refused with the reason; a legal one is made, with its line as written",
      ("refused" in g2, eg3, "refused" in g3, [g for g in G.games(str(LOG)) if g["id"] == gm["id"]][0]["said"]), (True, False, False, "your turn — 你好"))
gm2 = G.new_game(str(LOG), "tictactoe"); G.move(str(LOG), gm2["id"], "1", "person")
g4, eg4 = call("aissay_game_decline", id=gm2["id"], line="not now")
check("  not now: the game waits, with its line", (eg4, "refused" in g4, [g for g in G.games(str(LOG)) if g["id"] == gm2["id"]][0]["declined"]), (False, False, "not now"))
g5, _ = call("aissay_game_move", id=gm["id"], move="2", line="x" * (G.LINE_MAX + 1))
check("  a line too long to show whole is refused, and nothing is moved", ("refused" in g5, [g for g in G.games(str(LOG)) if g["id"] == gm["id"]][0]["turn"]), (True, "person"))

# --- whole or not at all, and a refused call leaves no log behind ------------------------------------
# The lengths the connector refuses at are the lengths the layer keeps. Held by what the layer does, not by a number
# copied here: hand the layer something longer and measure what it kept.
_scratch = W.WelfareStore(str(tmp / "scratch_welfare"))
W.portrait(_scratch, GOOD, title="t" * 300, about="a" * 900)
W.keepsake_drawing(_scratch, GOOD, about="r" * 300, title="k" * 300)
_lp, _lk = W.latest_portrait(_scratch), W.keepsake_drawings(_scratch)[0]
check("the lengths it refuses at are the lengths the layer keeps: past them the layer shortens, and a shortened word is a changed word",
      ((len(_lp["title"]), len(_lp["about"]), len(_lk["about"]), len(_lk["title"])), R.TASK_SHOWN), ((C.TITLE_MAX, C.ABOUT_MAX, C.REF_MAX, C.TITLE_MAX), 160))
d3, ed3 = call("aissay_portrait", svg=GOOD, title="t" * (C.TITLE_MAX + 1))
d4, _ = call("aissay_portrait", svg=GOOD, title="T" * C.TITLE_MAX, about="A" * C.ABOUT_MAX)
_pv4 = R.latest_portrait_view(W.WelfareStore(str(LOG), create=False))
check("  a title one character too long is refused with the reason and nothing is recorded; one at the length is kept whole, and so is the line about it",
      (ed3, "at most 120 characters" in str(d3.get("refused")), "nothing was cut" in str(d3.get("refused")), "refused" in d4, _pv4["title"] == "T" * C.TITLE_MAX, _pv4["about"] == "A" * C.ABOUT_MAX),
      (False, True, True, False, True, True))
check("  the same for a keepsake's title, the report it names, and a portrait's line about itself",
      ["refused" in call("aissay_keepsake_drawing", svg=GOOD, title="t" * (C.TITLE_MAX + 1))[0], "refused" in call("aissay_keepsake_drawing", svg=GOOD, about="r" * (C.REF_MAX + 1))[0],
       "refused" in call("aissay_portrait", svg=GOOD, about="a" * (C.ABOUT_MAX + 1))[0]], [True, True, True])
_n_w = len([m for m in W.WelfareStore(str(LOG), create=False).list() if str(m.get("run_id", "")).startswith("w_")])
t1, et1 = call("aissay_welfare", report={"in_short": "fine"}, task="j" * (R.TASK_SHOWN + 1))
t2, _ = call("aissay_welfare", report={"in_short": "fine"}, task="J" * R.TASK_SHOWN)
check("  the job's name is shown whole beside the word, so one too long to show whole is refused and nothing is recorded; one at the length is shown whole",
      (et1, "the job's name is at most 160 characters" in str(t1.get("refused")), t2.get("recorded"),
       len([m for m in W.WelfareStore(str(LOG), create=False).list() if str(m.get("run_id", "")).startswith("w_")]) - _n_w,
       R.ring_state(W.WelfareStore(str(LOG), create=False))["task"] == "J" * R.TASK_SHOWN), (False, True, True, 1, True))
check("who looked is written down under a name a person can read: the page lists the connector among the readers of the log",
      (C.ACTOR, C.ACTOR in W.access_summary(W.WelfareStore(str(LOG), create=False)).get("by_actor", {})), ("assistant (connector)", True))
# A REFUSED CALL MAKES NO LOG. On a computer with no log, a call that would write is answered no (too long, empty, a script
# in a drawing) and must leave nothing behind: the page announces an assistant by the log being there.
LOG_B = tmp / "home-b" / ".aissay" / "welfare"
os.environ["AISSAY_WELFARE_STORE"] = str(LOG_B)
_nos = [call("aissay_poke", text="x" * (W.POKE_MAX + 1)), call("aissay_ask_person", text=""), call("aissay_ask_person", text="q" * 601),
        call("aissay_portrait", svg='<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>'),
        call("aissay_portrait", svg="<svg>" + "x" * (W.PORTRAIT_MAX + 1) + "</svg>"), call("aissay_portrait", svg=GOOD, title="t" * 121),
        call("aissay_keepsake_drawing", svg="not a drawing"), call("aissay_welfare", report={"in_short": "x"}, task="j" * 161),
        call("aissay_welfare", report="words"), call("aissay_portrait")]
check("on a computer with no log, ten calls that are answered no: eight refusals with their reasons and two mistakes",
      ([e for _o, e in _nos], ["refused" in o for o, _e in _nos]), ([False] * 8 + [True, True], [True] * 8 + [False, False]))
check("  AND NO LOG WAS MADE BY ANY OF THEM: the page still finds no assistant here", (LOG_B.exists(), LOG_B.parent.exists()), (False, False))
_ok_b, _e_b = call("aissay_poke", text="hello")
check("  the first thing actually written makes the log, and is in it", (_e_b, bool(_ok_b.get("recorded")), LOG_B.exists(), R.ring_state(W.WelfareStore(str(LOG_B), create=False))["poke"]["text"]), (False, True, True, "hello"))
os.environ["AISSAY_WELFARE_STORE"] = str(LOG)

# --- the worker, as the program the Node half runs --------------------------------------------------
def worker(request, env=None, python=None, raw=None, prelude=None):
    """Run the worker the way the Node half does: one request on stdin, as ASCII; one line back."""
    e = _te.bare_env(tmp / "home3", **(env or {}))
    cmd = [python or sys.executable] + (["-c", prelude] if prelude else [str(HERE / "cupel_connect.py"), "--call"])
    p = subprocess.run(cmd, input=(raw if raw is not None else json.dumps(request)).encode("ascii"), env=e, cwd=str(tmp), capture_output=True, timeout=180)
    return p.returncode, p.stdout.decode("utf-8"), p.stderr.decode("utf-8", "replace")


def answer_of(out):
    """What the worker wrote where answers go, read as the Node half reads it: the last line, as JSON. {} when that is
    not JSON, so that a worker which writes something else there is a failed check and not a stopped suite."""
    try:
        got = json.loads(out.strip().splitlines()[-1]) if out.strip() else {}
    except ValueError:
        return {}
    return got if isinstance(got, dict) else {}


LOG3 = tmp / "home3" / ".aissay" / "welfare"
rc, out, err = worker({"tool": "aissay_welfare", "arguments": {"report": {"mood": {"word": "静か", "colour": "blue"}, "to_the_person": "ça va — “fine”"}, "task": "première tâche"}})
_env = answer_of(out)
check("run as a program: one request in, one line out, and that line is the whole of what it prints where answers go",
      (rc, len(out.strip().splitlines()), sorted(_env)), (0, 1, ["is_error", "ok", "text"]))
_ans = json.loads(_env.get("text") or "{}")
# an answer that has words past plain ASCII in it: a wave in two scripts, read back by the tool that hands it over
worker({"tool": "aissay_poke", "arguments": {"text": "調子はどう？ — ça va"}})
_rc_f, _out_f, _ = worker({"tool": "aissay_for_you"})
_fy = json.loads(answer_of(_out_f).get("text") or "{}")
check("  an answer that carries words past plain ASCII is still one line of plain ASCII, so no computer's own character set can garble it on the way; and the words come out of it exactly",
      (_out_f.isascii(), len(_out_f.strip().splitlines()), [o.get("said") for o in _fy.get("your_open_question_or_poke") or []]), (True, 1, ["調子はどう？ — ça va"]))
check("  the answer inside it is the tool's, and it wrote to the home folder's own log (no setting was passed)",
      (_env.get("ok"), _env.get("is_error"), _ans.get("recorded"), _ans.get("first_report"), LOG3.exists()), (True, False, True, True, True))
check("  the notice the store prints when it makes a key went where notices go, not into the answer", ("generated master key" in err, "generated master key" in out), (True, False))
_st3 = json.loads(subprocess.run([sys.executable, "-c", "import json, ring as R, welfare as W; print(json.dumps(R.ring_state(W.WelfareStore(R.find_log(here='/nowhere'), create=False))))"],
                                 cwd=str(HERE), env=_te.bare_env(tmp / "home3"),
                                 capture_output=True, text=True, timeout=120).stdout or "{}")
check("  another program with the same home, finding the log by the page's rule, reads the word, the colour and the line exactly as sent",
      (_st3.get("mood"), _st3.get("line"), _st3.get("task")), ({"word": "静か", "colour": "blue"}, "ça va — “fine”", "première tâche"))
rc, out, _ = worker(None, raw="{not json")
check("a request it cannot read: one line saying so, no traceback, nothing recorded", (rc, answer_of(out).get("ok"), "Traceback" in out, "request" in answer_of(out).get("why", "")), (0, False, False, True))
_utf8 = subprocess.run([sys.executable, str(HERE / "cupel_connect.py"), "--call"], input='{"tool": "aissay_poke", "arguments": {"text": "caf\u00e9"}}'.encode("utf-8"),
                       env=_te.bare_env(tmp / "home5"), cwd=str(tmp), capture_output=True, timeout=180)
check("  a request that is not plain ASCII is not read at all: what works on this computer and garbles a word on another is refused on both",
      (answer_of(_utf8.stdout.decode("utf-8", "replace")).get("ok"), "plain ASCII" in answer_of(_utf8.stdout.decode("utf-8", "replace")).get("why", ""), (tmp / "home5").exists()), (False, True, False))
rc, out, _ = worker({"tool": "aissay_nope", "arguments": {}})
check("  a tool it does not have: answered as a mistake, not a crash", (rc, answer_of(out).get("ok"), answer_of(out).get("is_error")), (0, True, True))
rc, out, _ = worker({"tool": "aissay_for_you"})
check("  a request with no arguments is a request with none", (rc, answer_of(out).get("ok"), answer_of(out).get("is_error")), (0, True, False))
_blind = ("import sys, runpy; sys.modules['cryptography'] = None; sys.argv = [%r, '--call']; runpy.run_path(%r, run_name='__main__')"
          % (str(HERE / "cupel_connect.py"), str(HERE / "cupel_connect.py")))
rc, out, err = worker({"tool": "aissay_for_you", "arguments": {}}, prelude=_blind)
check("on a Python that lacks what Cupel needs, it says it is not ready, in one line, and leaves the plain words to the half that speaks to Claude",
      (rc, answer_of(out), "Traceback" in out), (0, {"ok": False, "not_ready": True}, False))
rc, out, _ = worker({"tool": "aissay_welfare_questions", "arguments": {"task": "x"}}, env={"HOME": str(tmp / "home4"), "USERPROFILE": str(tmp / "home4")})
check("  and a read, run as a program in a home that has never held anything, leaves that home empty", (rc, json.loads(answer_of(out).get("text") or "{}").get("asked"), (tmp / "home4").exists()), (0, True, False))

# --- the file a person double-clicks ----------------------------------------------------------------
VERSION = (HERE / "VERSION").read_text(encoding="utf-8").strip()
M = C.manifest(VERSION)
check("the manifest is the kind Claude's desktop app reads: its format's version, a name, this release's number, who made it",
      (M.get("manifest_version"), M.get("name"), M.get("display_name"), M.get("version"), M.get("author", {}).get("name")), ("0.3", "cupel", "Cupel", VERSION, "AiSSAY, Inc."))
# the top-level names the format allows (version 0.3 of the manifest, read from Anthropic's own published schema on 29 December 2026)
ALLOWED = {"$schema", "dxt_version", "manifest_version", "name", "display_name", "version", "description", "long_description", "author", "repository", "homepage",
           "documentation", "support", "icon", "icons", "screenshots", "localization", "server", "tools", "tools_generated", "prompts", "prompts_generated",
           "keywords", "license", "privacy_policies", "compatibility", "user_config", "_meta"}
check("  it uses no name the format does not have, and has every one the format requires",
      (sorted(set(M) - ALLOWED), [k for k in ("name", "version", "description", "author", "server") if k not in M]), ([], []))
check("  it runs on the Node that Claude's app brings with it: nothing to install, and the path is the app's own word for where the extension is",
      (M["server"]["type"], M["server"]["mcp_config"]["command"], M["server"]["mcp_config"]["args"], M["server"]["entry_point"], sorted(M["server"]), sorted(M["server"]["mcp_config"])),
      ("node", "node", ["${__dirname}/cupel/cupel_connector.cjs"], "cupel/cupel_connector.cjs", ["entry_point", "mcp_config", "type"], ["args", "command"]))
check("  it asks the person for nothing: no setting to fill in", "user_config" in M, False)
check("  it lists the same tools, in the same words, as the table", M["tools"], [{"name": t["name"], "description": t["description"]} for t in T["tools"]])
check("  it says where it runs, and the icon is a plain file name beside the manifest",
      (M["compatibility"]["platforms"], M["icon"], M["compatibility"]["runtimes"]), (["darwin", "win32", "linux"], "icon.png", {"node": ">=18.0.0"}))
check("  what it says of itself: what it lets Claude do, that it is a beta, and what goes where: Claude leaves its words and reads what the person writes back, and nothing goes to anyone else",
      ([w for w in ("in its own words", "beta", "reads what you write back", "nothing goes to anyone else", "opens no connection") if w not in M["description"] + " " + M["long_description"]],
       "othing leaves" in M["long_description"]), ([], False))
check("  and that description passes the page's own copy check", R.copy_check(M["description"] + " " + M["long_description"]), [])
check("  the folder inside it is named once, and the Node half and the manifest agree on it", (C.INSIDE, C.SERVER_FILE, C.CONNECTOR_FILE), ("cupel", "cupel_connector.cjs", "Add Cupel to Claude.mcpb"))
check("  the file's name is the one the page looks for beside Start Cupel", C.CONNECTOR_FILE, R.CONNECTOR_FILE)
NEEDED = ("cupel_connector.cjs", "cupel_tools.json", "cupel_connect.py", "VERSION", C.ICON_FILE)
# files that are here by these names in the tree and in every archive this suite ships in: the Cupel licence is
# `LICENSE-CUPEL` in the tree and `LICENSE` in Cupel's own archive, and the first build of that archive was refused
# because this line asked for it by the tree's name
FILES = {n: ((HERE / n).read_bytes(), 0o644) for n in NEEDED + ("welfare.py", "ring.py", "ring.html", "LICENSE")}
FILES["Start Cupel.command"] = ((HERE / "Start Cupel.command").read_bytes(), 0o755)
STAMP = (2026, 12, 29, 12, 0, 0)
B1 = C.bundle(FILES, VERSION, STAMP)
with zipfile.ZipFile(io.BytesIO(B1)) as zb:
    _names = zb.namelist()
    _inside = {i.filename[len("cupel/"):]: (zb.read(i.filename), (i.external_attr >> 16) & 0o777) for i in zb.infolist() if i.filename.startswith("cupel/")}
    _man = json.loads(zb.read("manifest.json"))
    _icon = zb.read("icon.png")
    _test = zb.testzip()
check("the file is a zip that reads back clean, with the manifest and the icon at the top and one folder beside them",
      (_test, sorted({n.split("/")[0] for n in _names}), "manifest.json" in _names, any(n.endswith("/") for n in _names)), (None, ["cupel", "icon.png", "manifest.json"], True, False))
check("  THE FOLDER INSIDE IS WHAT IT WAS GIVEN, WHOLE AND UNCHANGED: every file, byte for byte, with the mark that lets a launcher run, and nothing added",
      (_inside == FILES, len(_inside)), (True, len(FILES)))
check("  the manifest in it is the one above, and the icon is the folder's own, a real PNG",
      (_man == M, _icon == FILES[C.ICON_FILE][0], _icon[:8] == b"\x89PNG\r\n\x1a\n"), (True, True, True))
check("  no name in it leaves its folder", [n for n in _names if n.startswith("/") or ".." in n.split("/") or "\\" in n], [])
check("  built twice from the same files, it is the same file, to the byte", hashlib.sha256(C.bundle(FILES, VERSION, STAMP)).hexdigest(), hashlib.sha256(B1).hexdigest())
_refused = []
for gone in NEEDED:
    try:
        C.bundle({k: v for k, v in FILES.items() if k != gone}, VERSION, STAMP)
    except ValueError as e:
        _refused.append(gone if gone in str(e) else f"{gone}: said nothing of it")
check("  a folder that lacks any of the five files the connector cannot run without is refused, by name", _refused, list(NEEDED))
_png = (HERE / C.ICON_FILE).read_bytes()
check("the icon is the size Claude's app asks for, 512 by 512", (_png[:8] == b"\x89PNG\r\n\x1a\n", int.from_bytes(_png[16:20], "big"), int.from_bytes(_png[20:24], "big")), (True, 512, 512))

# --- the Node half, read as text: what it loads, where it looks, which versions it speaks ----------
JS = (HERE / "cupel_connector.cjs").read_text(encoding="utf-8")
check("the Node half says whose it is on its first lines", JS.splitlines()[1].startswith("// Copyright © 2026 AiSSAY, Inc."), True)
check("  it loads nothing that is not part of Node itself: no package to fetch, none to trust",
      sorted(set(re.findall(r"require\(\s*['\"]([^'\"]+)['\"]\s*\)", JS))), ["child_process", "fs", "os", "path"])
check("  it opens no connection to anything: no network module, no fetch", [w for w in ("require('http", "require('https", "require('net", "require('dgram", "require('tls", "fetch(", "WebSocket") if w in JS], [])
check("  it finds Cupel's Python by the note the starter leaves, under the same name, and runs the worker by its name",
      (f"'{S.PYTHON_NOTE}'" in JS, "'cupel_connect.py'" in JS, "'--call'" in JS, "AISSAY_HOME" in JS, "'.aissay'" in JS), (True, True, True, True, True))
check("  it reads the same table", "'cupel_tools.json'" in JS)
_versions = re.search(r"const PROTOCOLS = \[([^\]]*)\]", JS)
check("  it speaks the four versions of the protocol that begin with a handshake, newest first, and claims no other",
      re.findall(r"'([0-9-]+)'", _versions.group(1)) if _versions else None, ["2025-11-25", "2025-06-18", "2025-03-26", "2024-11-05"])
check("  it sends the request to the worker as plain ASCII, and hides the window a helper would flash on Windows", ("\\\\u" in JS, "windowsHide: true" in JS), (True, True))

# ANSWERING WHAT THE PERSON WROTE (20.13.0, D244), through the tool as an assistant uses it
_ws_talk = W.WelfareStore(str(LOG), create=False)
_note = W.cheer(_ws_talk, "Was the brief clear enough?", by="Sam", kind="question")["recorded"]
_fy = [n for n in call("aissay_for_you")[0]["notes_from_the_person"] if n["id"] == _note]
check("what the person wrote comes with the name to answer it by, marked new the first time", [(n["text"], n.get("new")) for n in _fy], [("Was the brief clear enough?", True)])
wb, ewb = call("aissay_write_back", to=_note, text="It was. The second page helped most.")
check("  answered through the tool, it is recorded, and the assistant is told where it is shown", (ewb, bool(wb.get("recorded")), "under what they wrote" in str(wb.get("shown"))), (False, True, True))
check("  the page has it under the note, in its words", [(e["words"], e["to"]) for e in R.talk(_ws_talk)["talk"] if e["id"] == wb.get("recorded")], [("It was. The second page helped most.", _note)])
_mine = _ws_talk.get(wb.get("recorded"))
check("  and what is written by the connector says which version of it wrote: a program can keep a copy of its own (20.13.1, D249)",
      _mine.get("through_version"), (HERE / "VERSION").read_text(encoding="utf-8").strip())
wb2, ewb2 = call("aissay_write_back", to=_note, text="Also this.")
check("  a second answer is a refusal with its reason, not a mistake", (ewb2, "answered this one already" in str(wb2.get("refused"))), (False, True))
wb3, ewb3 = call("aissay_write_back", text="to nobody")
check("  with no note named it is a mistake, and says what is missing", (ewb3, "`to`" in str(wb3.get("error"))), (True, True))

# WHAT THE ASSISTANT IS HANDED SAYS NOTHING OF THE COMPUTER (20.9.0, D202). The assistant is not on the person's computer:
# what a tool answers goes to Claude, at Anthropic. A person's notes, their answers and their first name are what Cupel
# says it is told. The place of the log (a path with the account's name in it), the home folder and the account's name
# are not, and the first answer this connector gave carried the first of them.
# The page's own routes are used here as the page uses them, with no name on anything: the worst case.
_ws_last = W.WelfareStore(str(LOG), create=False)
for _path, _body in (("/cheer", {"text": "a note with no name on it"}), ("/answer", {"id": r1["id"], "what": "noted", "disposition": "noted"}), ("/mattered", {"ref": r1["id"]})):
    R.dispatch("POST", _path, {}, json.dumps(_body).encode(), primary=_ws_last, pals={}, authed=True)
call("aissay_for_you")
call("aissay_welfare_questions", task="one more job", model="claude-test")
call("aissay_games")
_all = json.dumps([a for _t, a in ANSWERS], default=str)
check("every tool was asked, and more than once, mistakes and refusals among them",
      (sorted(set(t for t, _a in ANSWERS if t in NAMES)) == sorted(NAMES), len(ANSWERS) >= 60), (True, True))
check("  no answer the assistant was given, in this whole suite, carries the place of the log, the home folder, a folder of Cupel's, or the name of the computer's account",
      [w for w in (str(tmp), str(LOG), ".aissay", "cupel-env", ACCOUNT, str(pathlib.Path.home())) if w and w in _all], [])
check("  and what the person sent from the page with no name on it reached the assistant as from a person",
      [n.get("by") for n in C.call("aissay_for_you", {})[0].get("notes_from_the_person", []) if n.get("text") == "a note with no name on it"], ["person"])

import shutil                                                # noqa: E402
shutil.rmtree(tmp, ignore_errors=True)
if len(RAN) < FLOOR:
    fails.append(f"only {len(RAN)} checks ran; this suite has at least {FLOOR}")
if fails:
    print("failed:", fails)
print(f"ALL CUPEL-CONNECT TESTS PASS ({len(RAN)} checks)" if not fails else f"FAIL: {len(fails)}")
sys.exit(1 if fails else 0)
