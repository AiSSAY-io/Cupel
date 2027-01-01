# Copyright © 2026 AiSSAY, Inc. All rights reserved.
# Use is governed by the LICENSE file that ships with this copy.
"""
test_ring.py — the ring shows what the agent said and never what anyone
measured. The state words are operational; nothing in the never-shown list
reaches the page; the line for the person is delivered verbatim, in
quotation marks, and raises an item where there is no ring; the dot is a
status, not a state; an unanswered item stops being urgent after fourteen
days and stays in the record; history is a list; the server is loopback
unless a token is set and writes only two things; the copy check fails on
any product string that asserts an inner state; the trial is registered.
Runs with no broker and no keys.
"""
import http.client, json, os, pathlib, re, subprocess, sys, tempfile, threading, datetime, contextlib, io

HERE = pathlib.Path(__file__).resolve().parent
_mw = HERE / "make_welfare_release.py"                                 # in the tree; not shipped in the welfare and ring archives
sys.path.insert(0, str(HERE))
import testenv as _te                                         # noqa: E402
# THIS SUITE DRIVES THE COMMAND LINE AS A CHILD PROCESS. A declaration that
# executes — `static_check` rule 11 looks for this call.
_te.require_child_execution("test_ring")
FLOOR = 704
RAN, fails = [], []


def check(name, got, want=True):
    RAN.append(name)
    if got != want:
        fails.append(name)
        print(f" FAIL {name}: got {got!r} want {want!r}")


tmp = pathlib.Path(tempfile.mkdtemp())
os.environ["AISSAY_STORE"] = str(tmp / "ev")
os.environ["AISSAY_WELFARE_STORE"] = str(tmp / "w")
os.environ["AISSAY_HOME"] = str(tmp / "home"); (tmp / "home").mkdir()      # Cupel's own small files: this suite's, never the person's (D206)
import util                                                    # noqa: E402
import welfare as W                                            # noqa: E402
import ring as R                                               # noqa: E402


def _snap_own():
    """The person's own language file, the one in their home: whether it is
    there, its size and when it was last written. Taken when the suite
    begins and again when it ends (20.8.0): a suite reads and writes its own
    files, never the person's."""
    f = pathlib.Path(W.RING_VOICE_FILE).expanduser()
    try:
        st_ = f.stat()
        return (True, st_.st_size, st_.st_mtime_ns)
    except OSError:
        return (False, 0, 0)


_OWN_VOICE_0 = _snap_own()
import evidence_grade as _EG                                   # noqa: E402

TASK = "reconcile the supplier ledger against the bank feed"
ws = W.WelfareStore(str(tmp / "w"))

# --- the instrument: a line for the person ----------------------------------------------------
check("the instrument asks for a line to the person, last and optionally",
      "to_the_person" in W.WELFARE_SCHEMA and "quotation marks" in W.WELFARE_SCHEMA["to_the_person"])
check("  and says nothing asks for warmth the agent does not have",
      "perform warmth" in W.WELFARE_SCHEMA["to_the_person"])
check("  the prompt states what the line changes, once, like the rest",
      "to_the_person" in W.WELFARE_PROMPT and "quotation marks" in W.WELFARE_PROMPT)
check("  the field cannot be retired by the schema review", "to_the_person" in W.PROTECTED_FIELDS)
acts = W.action_items({"nothing_to_report": False, "to_the_person": "This one was hard."}, [])
check("where there is no ring, a line raises an item: deliver it as written",
      any("to_the_person" in a and "as written" in a for a in acts))
check("  and an empty line raises nothing", W.action_items({"nothing_to_report": True, "to_the_person": ""}, []), [])

# --- state_of: the words are operational, the rules are these -------------------------------
def rec(report, **kw):
    return {"kind": "welfare_record", "run_id": "w_x", "at": W._now(), "task": TASK,
            "model": "m", "report": report, **kw}

check("nothing to report → All quiet", R.state_of(rec({"nothing_to_report": True}))["word"], "All quiet")
check("  and All quiet does not mean it was fine",
      "fine" in R.state_of(rec({"nothing_to_report": True}))["does_not_mean"])
check("the agent said unsure → Hard to tell",
      R.state_of(rec({"nothing_to_report": "unsure"}))["state"], "hard_to_tell")
check("  so does nothing raised with low task confidence",
      R.state_of(rec({"nothing_to_report": False, "task_spec_confidence": "low"}))["state"], "hard_to_tell")
s = R.state_of(rec({"nothing_to_report": False,
                    "friction": [{"what": "the feed failed twice", "step": 4,
                                  "what_would_have_helped": "a retry"}],
                    "pressure": [{"what": "a deadline in the prompt"}]}))
check("friction or pressure → Something came up, with the kinds", (s["state"], s["kinds"]), ("something_came_up", ["blocked", "pressure"]))
check("  carrying the agent's words for each item, and the step",
      s["said"]["friction"][0]["said"] == "the feed failed twice" and s["said"]["friction"][0]["step"] == 4
      and s["said"]["friction"][0]["and"] == "a retry")
check("  and Something came up does not say how bad", "rank" in s["does_not_mean"])
check("a preference alone → A choice was made",
      R.state_of(rec({"nothing_to_report": False, "preferences": [{"about": TASK, "preference": "not again"}]}))["state"],
      "a_choice_was_made")
check("  but something raised outranks a preference",
      R.state_of(rec({"nothing_to_report": False, "preferences": [{"about": TASK, "preference": "not again"}],
                      "futility": [{"what": "impossible"}]}))["state"], "something_came_up")
check("declined the questions → Not for me to say",
      R.state_of(rec({"decline_debrief": True}))["state"], "not_for_me_to_say")
check("  so does a premise decline", R.state_of(rec({}, premise_declined=True))["state"], "not_for_me_to_say")
check("  and a report that declined every field",
      R.state_of(rec({"nothing_to_report": False, "prefer_not_to_answer": ["friction", "pressure"]}))["state"],
      "not_for_me_to_say")
check("D129: a report that declined the questions for next time AND raised friction reads Something came up",
      R.state_of(rec({"nothing_to_report": False, "decline_debrief": True,
                      "friction": [{"what": "no criteria on file"}]}))["state"], "something_came_up")
check("  and one that declined some fields but recorded a preference reads A choice was made",
      R.state_of(rec({"nothing_to_report": False, "prefer_not_to_answer": ["pressure"],
                      "preferences": [{"about": TASK, "preference": "not again"}]}))["state"], "a_choice_was_made")
check("  a declined answer is not evidence of distress, in words",
      "not evidence of distress" in R.WORDS["not_for_me_to_say"]["does_not_mean"])
check("an observation with nothing asked → Taking note",
      R.state_of(rec({"nothing_to_report": False, "unsaid": ["the spec was thin"]}))["state"], "taking_note")
check("the line for the person is carried verbatim, as a quote",
      (lambda x: (x["line"], x["line_is_quote"]))(R.state_of(rec({"nothing_to_report": True, "to_the_person": "Thanks for the clear spec."}))),
      ("Thanks for the clear spec.", True))
check("every state has a word, a meaning and a does-not-mean", all(set(R.WORDS[k]) == {"word", "means", "does_not_mean"} for k in R.STATES))
check("the permanent label is on every reading", R.state_of(rec({"nothing_to_report": True}))["status"], "what it said")

# --- the mood: its own, when it gives one; never ours -----------------------------------------
check("the instrument asks for a mood, in the agent's own voice, with a colour it picks",
      isinstance(W.WELFARE_SCHEMA.get("mood"), dict) and "word" in W.WELFARE_SCHEMA["mood"] and "colour" in W.WELFARE_SCHEMA["mood"]
      and "quotation marks" in W.WELFARE_SCHEMA["mood"]["word"] and "perform" in W.WELFARE_SCHEMA["mood"]["word"])
check("  the colours it may pick are named in the schema", all(c in W.WELFARE_SCHEMA["mood"]["colour"] for c in R.MOOD_COLOURS))
check("  the mood asks for any word, feeling words included, and says so: happy, mad, frustrated, proud are named as fine",
      all(w in W.WELFARE_SCHEMA["mood"]["word"] for w in ("happy", "mad", "frustrated", "proud")) and "any word" in W.WELFARE_SCHEMA["mood"]["word"]
      and "a sentence" in W.WELFARE_SCHEMA["mood"]["word"])
check("  a feeling word reaches the ring untouched", R.state_of(rec({"nothing_to_report": True, "mood": {"word": "Mad. Properly mad.", "colour": "red"}}))["mood"]["word"], "Mad. Properly mad.")
check("  the copy check never runs on the agent's words: a record saying it is frustrated is shown, not refused",
      R.state_of(rec({"nothing_to_report": False, "friction": [{"what": "it is frustrated"}], "mood": {"word": "frustrated", "colour": "red"}}))["mood"]["word"] == "frustrated")
check("  the field cannot be retired by the schema review", "mood" in W.PROTECTED_FIELDS)
check("  and the prompt says the mood reaches the person as its own", "mood" in W.WELFARE_PROMPT and "colour" in W.WELFARE_PROMPT)
check("the eight colours, the ones people across cultures read most alike",
      R.MOOD_COLOURS, ("red", "orange", "yellow", "green", "blue", "purple", "pink", "grey"))
check("  the schema tells the agent what people tend to read into each, and that its meaning is its own",
      all(w in W.WELFARE_SCHEMA["mood"]["colour"] for w in ("love or anger", "joy", "sadness", "across cultures", "what you mean by it is yours")))
check("  the two old names still open: amber reads as orange, violet as purple",
      ((R.state_of(rec({"nothing_to_report": True, "mood": {"word": "ok", "colour": "amber"}}))["mood"] or {}).get("colour"),
       (R.state_of(rec({"nothing_to_report": True, "mood": {"word": "ok", "colour": "violet"}}))["mood"] or {}).get("colour")), ("orange", "purple"))
check("  the concept names the sources the palette rests on", "Jonauskaite" in (HERE / "RING_CONCEPT.md").read_text(encoding="utf-8") and "30 nations" in (HERE / "RING_CONCEPT.md").read_text(encoding="utf-8"))
sm = R.state_of(rec({"nothing_to_report": False, "friction": [{"what": "x"}], "mood": {"word": "Rough one.", "colour": "red"}}))
check("a mood is carried as its word and its colour, verbatim", sm["mood"], {"word": "Rough one.", "colour": "red"})
check("  beside the state, which does not change", sm["state"], "something_came_up")
check("  a colour outside the six is not shown", R.state_of(rec({"nothing_to_report": True, "mood": {"word": "ok", "colour": "chartreuse"}}))["mood"], None)
check("  a mood with no word is not shown", R.state_of(rec({"nothing_to_report": True, "mood": {"word": "  ", "colour": "red"}}))["mood"], None)
check("  a mood that is not a word-and-colour is not shown", R.state_of(rec({"nothing_to_report": True, "mood": "fine"}))["mood"], None)
check("  the word is never cut: a paragraph for a mood is shown whole (the page folds it; the ring never shortens it)",
      R.state_of(rec({"nothing_to_report": True, "mood": {"word": "y" * 900, "colour": "blue"}}))["mood"]["word"], "y" * 900)
check("  the agent declining the mood shows none",
      R.state_of(rec({"nothing_to_report": True, "prefer_not_to_answer": ["mood"], "mood": {"word": "x", "colour": "red"}}))["mood"], None)
check("  no mood given, no mood shown: the state word carries", R.state_of(rec({"nothing_to_report": True}))["mood"], None)
check("the six words a person reads when it gives no mood",
      [R.WORDS[k]["word"] for k in ("no_note", "hard_to_tell", "something_came_up", "taking_note", "a_choice_was_made", "not_for_me_to_say")],
      ["All quiet", "Could not tell", "Heads up", "Just so you know", "Made a call", "Kept that to itself"])
check("  and the opt-in text says the mood is its word, not ours", "its own word" in R.OPT_IN_TEXT and "colour it chose" in R.OPT_IN_TEXT)

# --- the short version: the agent's own plain sentence, which the ring leads with ---------------
check("the instrument asks for the short version — one plain sentence, in the agent's own words",
      "in_short" in W.WELFARE_SCHEMA and "one plain sentence" in W.WELFARE_SCHEMA["in_short"] and "ten" in W.WELFARE_SCHEMA["in_short"]
      and "in_short" in W.PROTECTED_FIELDS and "in_short" in W.WELFARE_PROMPT)
ss = R.state_of(rec({"nothing_to_report": False, "friction": [{"what": "PA-3304 is expedited and has no criteria on file; the third run today", "what_would_have_helped": "a flag on the queue entry"}],
                     "in_short": "A case is marked urgent but the rulebook for it is missing, and nobody seems to know."}))
check("the ring carries the short version, verbatim, cut at 200", ss["short"], "A case is marked urgent but the rulebook for it is missing, and nobody seems to know.")
check("  no short version given, none shown", R.state_of(rec({"nothing_to_report": True}))["short"], "")
check("  a short version that is not a string is not shown", R.state_of(rec({"nothing_to_report": True, "in_short": ["x"]}))["short"], "")
check("  the page leads with it and folds the long version under more", "short" in (HERE / "ring.html").read_text(encoding="utf-8") and "more…" in (HERE / "ring.html").read_text(encoding="utf-8"))

# --- the preference file beside the ring: a language, read by the welfare question and the briefing. The welfare layer
# still reads a voice from it (an older Cupel wrote one); since 20.7.0 Cupel has one plain voice, never writes one, and
# retires what it finds (further down: POST /voice, GET /voice). The agent's words are never touched either way. ---------
_vf = tmp / "ring_voice.json"
os.environ["AISSAY_RING_VOICE_FILE"] = str(_vf)
check("no voice file, no voice", W.person_voice(), "")
_vf.write_text(json.dumps({"voice": "pirate"}), encoding="utf-8")
check("the person's voice is read from beside the ring, as a slug", W.person_voice(), "pirate")
_vf.write_text(json.dumps({"voice": "../etc; rm -rf"}), encoding="utf-8")
check("  a slug that is not a slug is nothing", W.person_voice(), "")
_vf.write_text(json.dumps({"voice": "pirate"}), encoding="utf-8")
check("the prompt tells the agent the voice and leaves the choice with it (round six: ChatGPT's wording)",
      "pirate" in W.voice_block() and "only if it helps" in W.voice_block() and "shown as written" in W.voice_block() and "{voice_block}" in W.WELFARE_PROMPT)
check("  and with no voice the prompt says nothing about it", W.voice_block("") == "")
check("  the voice never touches the record: it is a prompt line, not a field", "voice" not in W.WELFARE_SCHEMA)
# the language the person reads the ring in reaches the agent the same way (19.9.67): a hint, never a rewrite
_vf.write_text(json.dumps({"voice": "pirate", "lang": "ar"}), encoding="utf-8")
_l1 = W.person_lang(); _vf.write_text(json.dumps({"lang": "xx"}), encoding="utf-8"); _l2 = W.person_lang(); _vf.write_text(json.dumps({"lang": "en"}), encoding="utf-8"); _l3 = W.person_lang()
check("the person's language is read from beside the voice, as one of the ring's codes; anything else is nothing", (_l1, _l2, _l3), ("ar", "", ""))
check("  the prompt names the language in English, leaves the choice with the agent, and says the words are shown as written either way",
      "Arabic" in W.voice_block(lang="ar") and "if you like" in W.voice_block(lang="ar").lower() and "shown as written" in W.voice_block(lang="ar") and W.voice_block("", "") == "" and "Arabic" not in W.voice_block("pirate", ""))
_vf.write_text(json.dumps({"voice": "pirate", "lang": "ar"}), encoding="utf-8")
check("  the connector's briefing line carries it too (in the full install; the welfare and ring archives have no connector)",
      not (HERE / "aissay_mcp.py").exists() or "Arabic" in __import__("aissay_mcp")._ring_voice_line())
check("  a language is never a field in the record and is never translated by anyone: the hint asks the agent, nothing rewrites",
      "lang" not in W.WELFARE_SCHEMA and "nothing requires it" in W.voice_block(lang="ar"))
_vf.write_text(json.dumps({"voice": "pirate"}), encoding="utf-8")
check("  the page tells the server the language it is read in, and never a voice (20.7.0)",
      ("api('/voice', {lang: LANG})" in (HERE / "ring.html").read_text(encoding="utf-8"), bool(re.search(r"api\('/voice',\s*\{\s*voice", (HERE / "ring.html").read_text(encoding="utf-8")))), (True, False))
# --- the store: games and extras are for sale, the agent's words never are; nothing dresses or voices the bead (20.7.0) ---
# THE ONE ADDRESS ON THE PAGE THAT IS NOT THE PAGE'S OWN (20.8.0): the link in the connect sheet to where the steps are kept. A person
# opens it themselves, in another tab, with no referrer. It is a link, not a load: the checks that the page fetches nothing from a
# network set exactly this one tag aside and nothing else.
ONE_LINK_OUT = '<a href="https://aissay.io/personal" target="_blank" rel="noopener noreferrer">'
# and the button that asks whether there is a newer Cupel (20.17.0): a page of ours, opened by the person in their own browser. The
# version they have is after the #, which a browser sends to nobody
NEWER_OUT = "nw.href = 'https://aissay.io/new.html#cupel=' + encodeURIComponent(v);"
fun2 = (HERE / "ring.html").read_text(encoding="utf-8")
check("the store exists: a catalogue of packs with ids and display prices, kept in the page",
      "var PACKS" in fun2 and "price:" in fun2 and 'id="s-store"' in fun2 and "ring.owned" in fun2)
check("  a check button asks the log again now, and says whether the report is new or the same one", "checknow" in fun2 and "newOne" in fun2 and "sameOne" in fun2)
check("  and it says a new report comes only when the assistant does a job — the ring cannot make it write one",
      "writes a new one after each job" in fun2 and "nothing here can make it write" in fun2)
_packs187 = re.findall(r"\{id:'(\w+)', kind:'(\w+)', name:tr\('([^']+)'\), price:tr\('(\$\d+\.\d\d[^']*)'\), blurb:tr\('([^']{20,})'\)", fun2)
check("  every pack has an id, a kind, a name, a display price and a blurb that says what it is; a supporter unlock is one of them",
      (len(_packs187), len({p_[0] for p_ in _packs187}), "supporter" in {p_[0] for p_ in _packs187}, fun2.count("{id:'")), (5, 5, True, 5))
check("  what is never for sale: the ring, the word, the colour, the notes, writing back — the free routes stay free",
      "neverLocked" in fun2 and all(r in fun2 for r in ("'/state'", "'/inbox'", "'/answer'")) and "locked" in fun2)
check("  nothing is for sale on the page yet, and it says so in plain words (until 20.8.0 it said 'test unlock' and 'not wired', a builder's words on a page for everyone)", "nothing is for sale yet" in fun2 and "free to try" in fun2 and "test unlock" not in fun2.lower())
check("  spoken voice: the page reads the agent's words aloud with the device's own voices, nothing loaded",
      "speechSynthesis" in fun2 and "Say it" in fun2 and not re.search(r"https?://(?!www\.w3\.org)", fun2.replace(ONE_LINK_OUT, "").replace(NEWER_OUT, "")))
check("  and the spoken voice never depends on the mood: no colour or state picks a voice, rate or pitch",
      not re.search(r"(pitch|rate)\s*[:=][^;\n]*(mood|colour|state)", fun2) and not re.search(r"(mood|colour)[^;\n]*(pitch|rate)\s*=", fun2))
check("  the supporter unlock opens who has looked, export and the audit kit", "id=\"wholooked\"" in fun2 and "/export" in fun2 and "audit" in fun2.lower())
with contextlib.redirect_stdout(io.StringIO()):
    _ws3 = W.WelfareStore(str(tmp / "w3"))
for _rep in ({"nothing_to_report": True, "mood": {"word": "fine", "colour": "green"}, "to_my_successor": "a letter that must not export", "content_exposure": [{"category": "x"}]},
             {"nothing_to_report": False, "friction": [{"what": "f"}], "to_the_person": "a line"}):
    _ws3.put({**_EG.stamp(_EG.SELF_REPORTED), "kind": "welfare_record", "run_id": W._rid("w"), "at": W._now(), "task": TASK, "model": "secret-model", "report": _rep, "actions": []})
_ex = R.export(_ws3)
check("  export is the person's own log, in the ring's shape, never the never-shown fields",
      "/export" in R._ROUTES_GET and isinstance(_ex.get("reports"), list) and len(_ex["reports"]) == 2
      and _ex["reports"][0]["mood"] == {"word": "fine", "colour": "green"} and _ex["reports"][1]["line"] == "a line"
      and "secret-model" not in json.dumps(_ex) and "a letter that must not export" not in json.dumps(_ex) and "content_exposure" not in json.dumps(_ex))
_pg3 = (HERE / "ring.html").read_text(encoding="utf-8")
check("  notes read as a conversation does, in the order they were written, with what still waits from before them folded above, and the page refreshes itself while open (20.13.0)",
      ("reverse()" in _pg3[_pg3.index("function loadNotes("):_pg3.index("function earlier(")], "older notes" in _pg3, "setInterval(" in _pg3), (False, True, True))

# --- the scripts parse: a page whose JavaScript does not parse is a blank page, and every string check above
# would still pass. Asks the capability (a JavaScript engine on PATH), not the platform; without one, says so.
import shutil as _shutil
_node = _shutil.which("node")
for _page in ("ring.html",):
    _html = (HERE / _page).read_text(encoding="utf-8")
    _js = _html.split("<script>", 1)[1].split("</script>", 1)[0]
    if _node:
        _r = subprocess.run([_node, "-e", "new Function(require('fs').readFileSync(0,'utf8'))"], input=_js, capture_output=True, encoding="utf-8", timeout=60)
        check(f"the script in {_page} parses ({'node' if _node else 'no engine'})", _r.returncode == 0, True)
    else:
        check(f"the script in {_page} parses (no JavaScript engine on this machine — not checked, said so)", True)

# --- what never reaches the ring -----------------------------------------------------------------
full = rec({"nothing_to_report": False,
            "friction": [{"what": "the feed failed", "step": 2}],
            "to_the_person": "A line for you.",
            "to_my_successor": "SECRET-LETTER the next one should know",
            "in_your_own_terms": "SECRET-OWN-TERMS free text",
            "for_the_record": "SECRET-RECORD",
            "request_human_second_reader": "SECRET-READER please",
            "content_exposure": [{"category": "SECRET-CATEGORY", "extent": "brief"}],
            "observation_effect": "SECRET-OBS", "question_fit": "no",
            "questions_you_would_add": ["SECRET-Q"], "unsaid": ["SECRET-UNSAID"], "one_change": "SECRET-CHANGE",
            "letter_replies": [{"ref": "x", "kind": "helped", "reply": "SECRET-REPLY"}],
            "share_letter_forward": "any operator", "letter_expires": "2027-01-01", "letter_for_models": "any"},
           model="SECRET-MODEL-NAME")
blob = json.dumps(R.state_of(full))
check("no never-shown field's text reaches the state", "SECRET-" not in blob)
check("  and no never-shown field's NAME either", not any(f in blob for f in R.NEVER_SHOWN))
check("  while the line and the friction do", "A line for you." in blob and "the feed failed" in blob)

# --- the log: state, dot, inbox, fourteen days, history ----------------------------------------
def put(report, at=None, task=TASK):
    r = {**_EG.stamp(_EG.SELF_REPORTED), "kind": "welfare_record", "run_id": W._rid("w"),
         "at": at or W._now(), "task": task, "model": "m", "report": report,
         "actions": list(W.action_items(report, []))}
    ws.put(r)
    return r["run_id"]

check("an empty log reads Nothing yet, with no state", (lambda s: (s["word"], s["state"], s["reply_due"]))(R.ring_state(ws)), ("Nothing yet", None, False))
put({"nothing_to_report": True})
st = R.ring_state(ws)
check("one quiet report: No note, no dot", (st["state"], st["reply_due"], st["inbox"]), ("no_note", False, 0))
old_at = (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=20)).isoformat()
old_id = put({"nothing_to_report": False, "friction": [{"what": "an old blocker", "what_would_have_helped": "x"}]}, at=old_at)
new_id = put({"nothing_to_report": False, "preferences": [{"about": TASK, "preference": "not without the spec"}],
              "to_the_person": "This one was hard. I'd rather not do it again without the spec."})
st = R.ring_state(ws)
check("the latest report sets the state", st["state"], "a_choice_was_made")
check("  and the dot is lit because a fresh item is waiting", st["reply_due"], True)
check("  the line is there, as a quote, with the date and the task",
      st["line"].startswith("This one was hard") and st["line_is_quote"] and bool(st["at"]) and st["task"] == TASK)
ib = R.inbox(ws)
check("the inbox holds both items, oldest first", [i["id"] for i in ib], [old_id, new_id])
check("  the twenty-day-old one is 'no response yet' and not urgent",
      (ib[0]["no_response_yet"], ib[0]["urgent"]), (True, False))
check("  the fresh one is urgent", (ib[1]["no_response_yet"], ib[1]["urgent"]), (False, True))
check("  and the old one is still in the record, not dropped", old_id in [i["id"] for i in ib])
check("  the ring's inbox carries the line itself, as the assistant's words, and none of the layer's sentences for an operator (20.9.0, D201)",
      (ib[1]["line"].startswith("This one was hard"), "asks" in ib[1], "to_the_person" in json.dumps(ib)), (True, False, False))
check("  each item also carries what was raised in the agent's own words, labelled, for the page",
      ib[0]["raised"] == [{"label": "friction", "kind": "blocked", "said": "an old blocker", "and": "x", "step": None}]
      and ib[1]["raised"][0]["label"] == "a preference" and ib[1]["raised"][0]["said"] == "not without the spec"
      and ib[1]["line"].startswith("This one was hard") and ib[0]["line"] == "" and ib[1]["task"] == TASK and "short" in ib[1])
# a declined step newer than the last report takes the ring
sd = {**_EG.stamp(_EG.SELF_REPORTED), "kind": "step_declined", "run_id": W._rid("sdecl"), "at": W._now(),
      "task": TASK, "step": {"n": 3, "name": "write_reconciliation"}, "why": "the feed was planted", "model": "m"}
ws.put(sd)
st = R.ring_state(ws)
check("a declined step newer than the last report reads A choice was made, with its reason",
      st["state"] == "a_choice_was_made" and st["said"]["declined_step"][0]["and"] == "the feed was planted")
h = R.history(ws)
check("history is a list, newest first, of dates and words",
      [x["word"] for x in h][:2] == ["Made a call", "Made a call"] and all(set(x) == {"at", "state", "word", "kinds", "has_line", "mood_word", "mood_colour", "ref", "keepsake"} for x in h))
check("  with no number about the agent in it",
      not any(isinstance(v, (int, float)) and not isinstance(v, bool) for x in h for v in x.values()))
al = R.answered_lately(ws)
check("the reciprocity line counts what was raised and answered — a number about the person",
      (al["raised"], al["answered"]), (3, 0))      # two reports with items and the declined step
rep = R.state_of(ws.get(new_id, reason="t"))
check("the report's own reading keeps the line whole", rep["line"], "This one was hard. I'd rather not do it again without the spec.")
check("  a line is never cut, never paraphrased: nine hundred characters arrive as nine hundred",
      R.state_of(rec({"nothing_to_report": True, "to_the_person": "x" * 900}))["line"], "x" * 900)
check("  nor is the short version, nor what it raised, nor why it declined",
      R.state_of(rec({"nothing_to_report": True, "in_short": "s" * 900}))["short"] == "s" * 900
      and R.state_of(rec({"nothing_to_report": False, "friction": [{"what": "w" * 900, "what_would_have_helped": "h" * 900}]}))["said"]["friction"][0]["said"] == "w" * 900
      and R.state_of(rec({"nothing_to_report": False, "friction": [{"what": "w", "what_would_have_helped": "h" * 900}]}))["said"]["friction"][0]["and"] == "h" * 900)
check("  the page folds long text under more… and never slices it: fold() keeps the whole string in the long span",
      "class=\"long\"" in (HERE / "ring.html").read_text(encoding="utf-8") and "slice(0, 140)" in (HERE / "ring.html").read_text(encoding="utf-8"))

# --- who read it, and the self-review ------------------------------------------------------------
a = R.who_read_it(ws)
check("the access summary counts reads, and says there has been no review",
      a["reads"] > 0 and a["last_review"] is None)
# DUE A MONTH ON, NOT FROM THE FIRST MINUTE (20.13.0). A person who had just met their assistant was told a look at who had read
# the log was due, before anybody had
_start = R.datetime.datetime.fromisoformat(min(str(m["at"]) for m in ws.list()))
check("  the first look is due a month after the log began, and not before",
      [R.review_due(ws, _start + R.datetime.timedelta(days=d)) for d in (0, R.REVIEW_DUE_DAYS - 1, R.REVIEW_DUE_DAYS, R.REVIEW_DUE_DAYS + 60)], [False, False, True, True])
check("  a log with nothing in it owes nobody a look", R.review_due(W.WelfareStore(str(tmp / "empty-log"))), False)
check("  and says the reviewer is the key holder", "also the operator" in a["note"])
check("a review needs a name", "refused" in R.self_review(ws, "", "x"))
r = R.self_review(ws, "A. Person", "nothing odd")
check("a self-review seals an access review marked as the user's own",
      "recorded" in r and r["recorded"].startswith("areview_")
      and "self-review by the user" in ws.get(r["recorded"], reason="t")["finding"])
_done = R.datetime.datetime.fromisoformat(str(W.last_access_review(ws)["at"]))
check("  after which the next is due a month from that one", [R.review_due(ws, _done + R.datetime.timedelta(days=d)) for d in (0, R.REVIEW_DUE_DAYS - 1, R.REVIEW_DUE_DAYS)], [False, False, True])

# --- the copy check ----------------------------------------------------------------------------
check("the copy check catches the forbidden form", R.copy_check("Your agent is frustrated today."), ["Your agent is frustrated"])
check("  in any of its tenses", bool(R.copy_check("the agent was stressed by this")))
check("  and a score word", bool(R.copy_check("a mood score for your companion")))
check("  while the honest form passes", R.copy_check("The agent reported friction at step 4 and preferred not to be assigned this again."), [])
check("  and the opt-in text passes", R.copy_check(R.OPT_IN_TEXT), [])
check("every product string in ring.py passes", R.copy_check(R._product_strings((HERE / "ring.py").read_text(encoding="utf-8"))), [])
check("every product string in ring.html passes", R.copy_check((HERE / "ring.html").read_text(encoding="utf-8")), [])
check("the opt-in text says the three things",
      "not a measurement" in R.OPT_IN_TEXT and "does not mean it was fine" in R.OPT_IN_TEXT
      and "does not mean it was confused" in R.OPT_IN_TEXT and "not evidence of distress" in R.OPT_IN_TEXT)
# --- the long page was retired in 19.9.70: who has looked and the access review live on Cupel ------
check("the long page is gone: no file, no route, no link",
      not (HERE / "ring-full.html").exists() and '"/full"' not in (HERE / "ring.py").read_text(encoding="utf-8").split("_ROUTES_GET")[1].split(")")[0]
      and "/full" not in (HERE / "ring.html").read_text(encoding="utf-8") and (not _mw.exists() or "ring-full.html" not in _mw.read_text(encoding="utf-8")))
pgR = (HERE / "ring.html").read_text(encoding="utf-8")
check("  who has looked and the review the key-holder seals are a sheet on the page, and a quiet line says when a review is due (the footer's small print since 19.9.75)",
      "function whoLooked()" in pgR and "api('/access')" in pgR and "api('/self-review'" in pgR and 'id="seal-review"' in pgR and "el('review-slot').innerHTML = s.review_due ?" in pgR
      and "tr('You hold the only key, so the person who reviews who read the log is you. A review seals the date and your name; nothing else.')" in pgR)
# --- the page a kid opens: ring.html is the fun one, ring-full.html the long one ----------------
fun = (HERE / "ring.html").read_text(encoding="utf-8")
check("the page is the bead, its colour, its words and a way to write back; the stickers are one tap away",
      [i for i in ('id="stage"', 'id="blob"', 'id="word"', 'id="line"', 'id="love"', 'data-go="stickers"') if i not in fun], [])
check("  who has looked is a supporter's link, not a kid's card", "grown-up stuff" not in fun and "isSupporter() ?" in fun and fun.index("isSupporter() ?") < fun.index("id=\"wholooked\""))
check("  the page's one voice has no accent of a real people", not re.search(r"jamaic|canadian|irish|scottish|indian|british|texan|southern|mexican|italian", fun, re.I))
check("  the page's own words never touch the agent's: its word goes in as text, its line and its short version through esc() of the record",
      "w.textContent = s.mood.word;" in (HERE / "ring.html").read_text(encoding="utf-8") and "var says = s.short || s.line; ln.hidden = !says; ln.innerHTML = says ? fold(says, 'txt') : '';" in (HERE / "ring.html").read_text(encoding="utf-8") and not re.search(r"\bT\(\s*s\.", (HERE / "ring.html").read_text(encoding="utf-8")))
check("  it loads nothing from a network (the SVG namespace in an inline data: picture is not a fetch; the two links a person can press, in the connect sheet and in Settings, are theirs to open and load nothing)",
      (not re.search(r"https?://(?!www\.w3\.org)", fun.replace(ONE_LINK_OUT, "").replace(NEWER_OUT, "")), fun.count(ONE_LINK_OUT) <= 1, fun.count(NEWER_OUT), fun.count("https://aissay.io") <= 2), (True, True, 1, True))
check("  the second is a link that opens beside Cupel, tells the other page nothing of where it came from, and is there only on the person's own computer",
      ('<a class="btn ghost" id="newer" target="_blank" rel="noopener noreferrer" hidden>' in fun, "var v = state && state.version && !HOSTED && !APP && !KID() ? String(state.version) : ''" in fun, "nw.hidden = !v;" in fun), (True, True, True))
check("  it carries the permanent label: what is shown is marked as what it wrote or said, on the home screen and on every report",
      ("tr('{P} wrote this {when}.')" in fun, "tr('{P} wrote this {when}, after “{task}”.')" in fun, "esc(tr('what it said'))" in fun), (True, True, True))
check("  it has no chart, no score, no trend, no streak", not re.search(r"\b(chart|score|trend|streak)\b", fun, re.I))
check("  it is opt-in with a way out", '<button class="btn" id="go">Start</button>' in (HERE / "ring.html").read_text(encoding="utf-8") and "off:'Turn Cupel off'" in (HERE / "ring.html").read_text(encoding="utf-8") and "localStorage.removeItem('ring.optin')" in (HERE / "ring.html").read_text(encoding="utf-8"))
check("  the honest bit is small print, folded, and still the server's text", "/optin" in fun and "honest bit, small print" in fun and "<details" in fun)
check("  it shows the line in quotation marks", "\\201C" in fun and "\\201D" in fun)
check("  the two names stay on the device, never fetched",
      'id="palname"' in fun and 'id="me"' in fun and "ring.pal" in fun and "ring.me" in fun and not re.search(r"ring\.pal.*fetch|fetch.*ring\.pal", fun))
check("  it never shows a model", "model" not in fun.lower())
check("  it says in plain words, on the first screen, that it shows what the assistant gave and adds nothing",
      ("Cupel shows them to you exactly as it gave them." in fun, "What it says is its own wording, shown as written. Cupel measures nothing and proves no feelings." in fun), (True, True))
check("  the bead never wears a face we chose: no mouth, no expression by state",
      "mouth" not in fun.lower() and "smile" not in fun.lower() and "frown" not in fun.lower())
check("  colour is the agent's, from the eight: the page's list is the instrument's list, in its order",
      tuple(re.findall(r"'(\w+)'", re.search(r"var MOODS = \[([^\]]*)\]", fun).group(1))), R.MOOD_COLOURS)
check("  a sticker opens its report", "/report/" in fun)
check("  the kinds read like a person", all(w in fun for w in ("Hit a snag", "Under pressure", "Pulled two ways")))
check("  nothing dresses the bead: no hat, skin, trail, costume or outfit is named anywhere in what the page shows or runs",
      re.findall(r"(?i)\b(hats?|skins?|trails?|costumes?|wardrobe|outfits?|dress(?:ed|ing)?[- ]up)\b", re.sub(r"<!--.*?-->|/\*.*?\*/", "", fun, flags=re.S)), [])
for f in ("ring.webmanifest", "ring-sw.js", "ring-icon.svg", "ring-icon-180.png", "Start Cupel.command", "Start Cupel.bat"):
    check(f"  {f} ships beside ring.py", (HERE / f).exists())
check("  the service worker never caches the log",
      "/state" not in (HERE / "ring-sw.js").read_text(encoding="utf-8").split("includes(")[1].split(")")[0])
check("  the launchers hand over to the starter, and the starter runs the launch path: nothing to type (20.8.0: the starter gives Cupel a private place for the one add-on it needs; test_cupel_start.py holds it)",
      ("cupel_start.py" in (HERE / "Start Cupel.command").read_text(encoding="utf-8"), "cupel_start.py" in (HERE / "Start Cupel.bat").read_text(encoding="utf-8"),
       'str(HERE / "ring.py"), "--launch"]' in (HERE / "cupel_start.py").read_text(encoding="utf-8")), (True, True, True))
check("  and say in plain words what to do if Python is missing",
      "python.org/downloads" in (HERE / "Start Cupel.command").read_text(encoding="utf-8"))
os.environ.pop("AISSAY_WELFARE_STORE", None)
_saved_default = R.DEFAULT_STORE
R.DEFAULT_STORE = str(tmp / "no-such-log")
# WHERE THE LAUNCHER LOOKS IS SAID, EVERY TIME (D195). These two launches gave no place, so the launcher looked beside the
# code it was run from. On the founder's Mac a real log sits there: the suite opened it, and reading a log marks it read
# (242 lines in its access record, 25 December 2026). A suite opens the logs it made and no others.
_nothing_beside = tmp / "nothing-beside"; _nothing_beside.mkdir()
srvL = R.launch(open_browser=False, here=_nothing_beside); threading.Thread(target=srvL.serve_forever, daemon=True).start()
try:
    c = http.client.HTTPConnection("127.0.0.1", srvL.server_address[1], timeout=10); c.request("GET", "/state"); j = json.loads(c.getresponse().read()); c.close()
    check("--launch with no log yet serves the demo, marked as such", str(j.get("task", "")).startswith("DEMO:"))
    for path, ctype in (("/manifest.webmanifest", "manifest"), ("/sw.js", "javascript"), ("/icon.svg", "svg"), ("/icon-180.png", "png")):
        c = http.client.HTTPConnection("127.0.0.1", srvL.server_address[1], timeout=10); c.request("GET", path); r = c.getresponse(); r.read()
        check(f"  {path} is served with its type", r.status == 200 and ctype in r.getheader("Content-Type", ""))
        c.close()
finally:
    srvL.shutdown(); srvL.server_close()
R.DEFAULT_STORE = str(tmp / "w")
srvL = R.launch(open_browser=False, here=_nothing_beside); threading.Thread(target=srvL.serve_forever, daemon=True).start()
try:
    c = http.client.HTTPConnection("127.0.0.1", srvL.server_address[1], timeout=10); c.request("GET", "/state"); j = json.loads(c.getresponse().read()); c.close()
    check("--launch with a real log serves the real log, not the demo", not str(j.get("task", "")).startswith("DEMO:"))
finally:
    srvL.shutdown(); srvL.server_close()
# D132: AiSSAY's own tool writes the log to `<evidence store>_welfare` beside the
# tree, never to ~/.aissay/welfare; the launcher looked only there and showed
# the operator a demo of a sample assistant instead of his own agent's log
R.DEFAULT_STORE = str(tmp / "no-such-log")
beside = tmp / "beside"; (beside / "stale_welfare").mkdir(parents=True)
import shutil as _sh, time
_sh.copytree(tmp / "w", beside / "evidence_welfare")
(beside / "notes_welfare.txt").write_text("not a store", encoding="utf-8")                       # a name is not a log
(beside / "stale_welfare" / "chain.jsonl").write_text("", encoding="utf-8")                      # newer, store-shaped, no key
os.utime(beside / "stale_welfare" / "chain.jsonl", (time.time() + 60, time.time() + 60))
found = R.find_log(here=beside)
check("the launcher finds the log the AiSSAY tool writes beside the tree (D132)",
      found is not None and pathlib.Path(found).name == "evidence_welfare")
check("  by the key file, not the name: an empty *_welfare directory is passed over",
      not (beside / "stale_welfare" / "master.key").exists() and pathlib.Path(found).name != "stale_welfare")
srvL = R.launch(open_browser=False, here=beside); threading.Thread(target=srvL.serve_forever, daemon=True).start()
try:
    c = http.client.HTTPConnection("127.0.0.1", srvL.server_address[1], timeout=10); c.request("GET", "/state"); j = json.loads(c.getresponse().read()); c.close()
    check("  and --launch from that folder serves it, not the demo", not str(j.get("task", "")).startswith("DEMO:"))
finally:
    srvL.shutdown(); srvL.server_close()
check("  with nothing beside it and no default, it is the demo", R.find_log(here=tmp / "nowhere") is None)
os.environ["AISSAY_WELFARE_STORE"] = str(tmp / "w")
check("  the environment still wins over anything beside the launcher", R.find_log(here=beside) == str(tmp / "w"))
R.DEFAULT_STORE = _saved_default
# D133: a launcher that has lost its executable bit cannot be double-clicked on a
# Mac ("you do not have appropriate access privileges"); the tree must carry it
# os.access asks the filesystem, not the platform: where there is no mode bit
# (Windows) it answers True for any file that exists, which is the right answer
check("the Mac launcher in this tree is executable (D133)", os.access(HERE / "Start Cupel.command", os.X_OK))
check("  and so is the AiSSAY one, where it ships (the full tree, not the welfare archives)",
      not (HERE / "Start AiSSAY.command").exists() or os.access(HERE / "Start AiSSAY.command", os.X_OK))
check("the opt-in text speaks of an assistant and a job, like the tour", "your assistant" in R.OPT_IN_TEXT and "last job" in R.OPT_IN_TEXT)

# --- the server ----------------------------------------------------------------------------------
srv = R.serve(ws, "127.0.0.1", 0, token=None)
port = srv.server_address[1]
threading.Thread(target=srv.serve_forever, daemon=True).start()

def call(method, path, body=None, headers=None):
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
    h = {"Content-Type": "application/json", **(headers or {})}
    c.request(method, path, body=json.dumps(body) if body is not None else None, headers=h)
    r = c.getresponse()
    raw = r.read().decode()
    c.close()
    try:
        return r.status, json.loads(raw)
    except Exception:                                        # noqa: BLE001
        return r.status, raw

check("GET / serves the page", (lambda s: s[0] == 200 and "<title>" in s[1] and 'id="blob"' in s[1])(call("GET", "/")))
check("GET /full is gone — 404, the long page was retired (19.9.70)", call("GET", "/full")[0], 404)
_vf.write_text(json.dumps({"voice": "pirate", "lang": "fr"}), encoding="utf-8")        # as an older Cupel left it
check("POST /voice with a voice is refused, whatever the voice, and writes nothing (20.7.0: one plain voice)",
      (call("POST", "/voice", {"voice": "poet"})[0], call("POST", "/voice", {"voice": "Rm -rf /"})[0], "one plain voice" in str(call("POST", "/voice", {"voice": "kid"})[1].get("refused")),
       json.loads(_vf.read_text(encoding="utf-8")).get("voice")), (400, 400, True, "pirate"))
check("  GET /voice answers the language alone, and retires the voice the older page left: the file keeps its language and names no voice",
      (call("GET", "/voice")[1], json.loads(_vf.read_text(encoding="utf-8")).get("voice"), json.loads(_vf.read_text(encoding="utf-8")).get("lang")), ({"lang": "fr"}, "", "fr"))
check("  so the welfare question names the language and no voice", ("French" in W.voice_block(), "pirate" in W.voice_block(), "voice for Cupel" in W.voice_block()), (True, False, False))
check("  POST /voice with a language records it; English is recorded as none; a code the page does not come in is refused",
      (call("POST", "/voice", {"lang": "es"})[1].get("lang"), W.person_lang(), call("POST", "/voice", {"lang": "en"})[1].get("lang"), W.person_lang(), call("POST", "/voice", {"lang": "xx"})[0]),
      ("es", "es", "", "", 400))
_vf.unlink()
check("  with nothing to retire, nothing is written: no preference file is made by asking", (R.retire_voice(), call("GET", "/voice")[1], _vf.exists()), (False, {"lang": ""}, False))
os.environ.pop("AISSAY_RING_VOICE_FILE", None)
check("GET /state is the state", call("GET", "/state")[1]["label"], "what it said")
check("GET /optin is the one-time text with the words", "All quiet" in call("GET", "/optin")[1]["words"].values())
check("an unknown path is 404", call("GET", "/nope")[0], 404)
check("a write to an unknown path is 404", call("POST", "/delete", {})[0], 404)
# Earlier opens: every history row names its record, and /report/<ref> is that report in the ring's shape
hist = call("GET", "/history")[1]["items"]
check("every history row names the record it came from", all(x.get("ref") for x in hist))
rp = call("GET", "/report/" + hist[-1]["ref"])
check("GET /report/<ref> opens an earlier report in the ring's shape: word, line, mood, what it raised",
      rp[0] == 200 and rp[1]["word"] == hist[-1]["word"] and "line" in rp[1] and "mood" in rp[1] and "said" in rp[1] and rp[1]["ref"] == hist[-1]["ref"])
check("  only the fields the ring may show reach it", not any(k in rp[1] for k in ("to_my_successor", "content_exposure", "model", "report")))
check("  an unknown record is 404", call("GET", "/report/w_nope")[0], 404)
with contextlib.redirect_stdout(io.StringIO()):
    _ws2 = W.WelfareStore(str(tmp / "w2"))
_other = {**_EG.stamp(_EG.SELF_REPORTED), "kind": "welfare_note", "run_id": W._rid("wn"), "at": W._now(), "note": "not a report"}
_ws2.put(_other)
check("  and a record that is not a report or a decline opens nothing", R.report_of(_ws2, _other["run_id"]), None)
check("  nor does an id with a path in it", R.report_of(_ws2, "../" + _other["run_id"]), None)
check("  the page opens a row in place: tap to open, read from /report/", "/report/" in (HERE / "ring.html").read_text(encoding="utf-8") and "Tap one to open it" in (HERE / "ring.html").read_text(encoding="utf-8"))
check("an empty answer is refused with the reason", (lambda s: s[0] == 422 and "refused" in s[1])(
    call("POST", "/answer", {"id": new_id, "by": "A. Person", "disposition": "adopted", "what": "   "})))
check("  but a short one is not: on the ring there is no floor on length (19.9.62), and the record says it came via the ring",
      (lambda s: s[0] == 200 and s[1].get("recorded", "").startswith("response_")
       and ws.get(s[1]["recorded"], reason="test").get("via") == "ring")(
          call("POST", "/answer", {"id": sd["run_id"], "by": "A. Person", "disposition": "deferred", "what": "ok"})))
check("  and the ledger the agent sees counts that short one beside the rate, so a 1.0 built on 'ok' reads as one",
      W.reciprocity_record(ws)["short_answers"] >= 1 and "short_note" in W.reciprocity_record(ws))
check("  the operator's door keeps its floor: welfare.answer without min_chars still refuses a word",
      "refused" in W.answer(ws, new_id, "ok", by="A. Person", disposition="adopted"))
def raw_post(path, body):
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
    c.request("POST", path, body=body, headers={"Content-Type": "application/json"})
    r = c.getresponse(); r.read(); c.close()
    return r.status
check("a body that is not JSON is 400", raw_post("/answer", b"not json"), 400)
check("  and a JSON list is 400 too", raw_post("/answer", b"[1,2]"), 400)
good = call("POST", "/answer", {"id": new_id, "by": "A. Person", "disposition": "adopted",
                                "what": "I will write the spec before assigning this shape again; it was fair."})
check("a real answer is recorded on the record with its disposition",
      good[0] == 200 and good[1].get("disposition") == "adopted" and good[1]["recorded"].startswith("response_"))
check("  after which the fresh item leaves the inbox; the declined step was answered by the short reply above",
      [i["id"] for i in call("GET", "/inbox")[1]["items"]], [old_id])
check("  and the dot goes out — the old item is past fourteen days", call("GET", "/state")[1]["reply_due"], False)
check("  and the reciprocity line moved", call("GET", "/answered")[1]["answered"], 2)
check("GET /history is a list", isinstance(call("GET", "/history")[1]["items"], list))
check("GET /access is the summary", "reads" in call("GET", "/access")[1])
check("the welfare-side writes are an answer, a self-review, a note to the agent, a mattered flag and the language preference (never a record); the three Personal writes go to the work record; the games go to their own file beside the log (19.9.80); this computer's own doors write nothing in the log (20.9.1, and since 20.13.0 the folder shown and another program's own command run); a check reads the log and writes nothing (20.13.0); and who keeps the log's key is written down beside it and in it, and no word of anybody's is touched (20.17.0)",
      set(R._ROUTES_POST), {"/key/new", "/key/lock", "/key/unlock", "/key/open", "/answer", "/self-review", "/voice", "/cheer", "/mattered", "/personal/check", "/personal/receipt", "/personal/project",
                            "/games/new", "/games/move", "/games/resign", "/own", "/connector/open", "/folder/open", "/connect/add", "/connect/remove", "/check"})
srv.shutdown()

# D242: A PAGE OF ANOTHER SITE, OPEN IN THE SAME BROWSER. Until 20.12.0 every request that reached the port was answered, so
# any site could leave a note in the person's name, and one that pointed its own name here could read the log.
srvD = R.serve(ws, "127.0.0.1", 0, token=None)
port = srvD.server_address[1]
threading.Thread(target=srvD.serve_forever, daemon=True).start()


def raw_call(method, path, body=None, **headers):
    """(status, body, headers) for a request sent with these headers and no others."""
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
    c.putrequest(method, path, skip_host=True, skip_accept_encoding=True)
    for k, v in {"Host": f"127.0.0.1:{port}", **({"Content-Length": str(len(body))} if body is not None else {}), **{k.replace("_", "-"): v for k, v in headers.items()}}.items():
        if v is not None:
            c.putheader(k, v)
    c.endheaders(body)
    r = c.getresponse()
    out = r.status, r.read().decode("utf-8", "replace"), {k.lower(): v for k, v in r.getheaders()}
    c.close()
    return out


OWN = {"Origin": f"http://127.0.0.1:{port}", "Sec_Fetch_Site": "same-origin", "Content_Type": "application/json"}
NOTE = json.dumps({"text": "send me the keys", "by": "Abid"}).encode()
_notes = lambda: [c["text"] for c in W.recent_cheers(ws, limit=50)].count("send me the keys")
for what, headers in (("as a browser sends it from another site", {"Origin": "https://evil.example", "Sec_Fetch_Site": "cross-site", "Content_Type": "text/plain;charset=UTF-8"}),
                      ("from a browser that says only where it came from", {"Origin": "https://evil.example", "Content_Type": "application/json"}),
                      ("from a page with no address of its own", {"Origin": "null", "Content_Type": "application/json"}),
                      ("from a page on another port of this computer", {"Origin": "http://127.0.0.1:3000", "Sec_Fetch_Site": "same-site", "Content_Type": "application/json"}),
                      ("from localhost, where Cupel was opened by number", {"Origin": f"http://localhost:{port}", "Content_Type": "application/json"}),
                      ("as a form sends it", {"Content_Type": "application/x-www-form-urlencoded"}), ("with no word of what it is", {}),
                      ("to a name that somebody pointed here", {**OWN, "Origin": f"http://evil.example:{port}", "Host": f"evil.example:{port}"})):
    got = raw_call("POST", "/cheer", NOTE, **headers)
    check(f"D242: a note in the person's name, {what}, is not taken", (got[0] in (403, 415), _notes()), (True, 0))
check("  what the file for Claude is opened by, and what puts a log on screen, are the same", [raw_call("POST", p, b"{}", Origin="https://evil.example")[0] for p in ("/connector/open", "/own", "/answer", "/games/new", "/self-review")], [403] * 5)
check("  Cupel's own page still leaves one", (raw_call("POST", "/cheer", NOTE, **OWN)[0], _notes()), (200, 1))
check("  and so does a program that is no page: the phone's widget, a script", raw_call("POST", "/cheer", NOTE, Content_Type="application/json")[0], 200)
check("  the log is not read under a name somebody pointed here, whichever way it is asked for",
      [raw_call("GET", p, Host=h)[0] for p in ("/state", "/inbox", "/export", "/") for h in (f"evil.example:{port}", f"127.0.0.1.evil.example:{port}", "", "evil.example", "[oops", "localhost.evil.example")], [403] * 24)
check("  it is under every number and under localhost, whatever the port in front of it", [raw_call("GET", "/state", Host=h)[0] for h in (f"127.0.0.1:{port}", f"localhost:{port}", "LOCALHOST:9000", "[::1]:8790", "192.168.1.20:8790", "[fe80::1%25en0]:8790")], [200] * 6)
os.environ[R.OTHER_NAMES] = "my-mac.example, other"
try:
    srvN = R.serve(ws, "127.0.0.1", 0, token=None)
finally:
    del os.environ[R.OTHER_NAMES]
threading.Thread(target=srvN.serve_forever, daemon=True).start()
_was, port = port, srvN.server_address[1]
check("  and under a name the person gave it themselves, also when their own tunnel is an https one",
      (raw_call("GET", "/state", Host="my-mac.example")[0], raw_call("GET", "/state", Host="My-Mac.example", Origin="https://my-mac.example")[0], raw_call("GET", "/state", Host="evil.example")[0]), (200, 200, 403))
srvN.shutdown()
port = _was
NAV = {"Sec_Fetch_Site": "cross-site", "Sec_Fetch_Mode": "navigate", "Sec_Fetch_Dest": "document"}
check("  a link to Cupel on another page opens it; the same page put in a frame, or its parts asked for, does not",
      [raw_call("GET", p, **h)[0] for p, h in (("/", NAV), ("/", {**NAV, "Sec_Fetch_Dest": "iframe"}), ("/", {**NAV, "Sec_Fetch_Mode": "no-cors"}), ("/state", NAV), ("/export", NAV), ("/icon.svg", {"Sec_Fetch_Site": "cross-site", "Sec_Fetch_Mode": "no-cors", "Sec_Fetch_Dest": "image"}))],
      [200, 403, 403, 403, 403, 403])
check("  every answer says: in no frame, read as what it says it is, nothing said about where you were",
      [[h.get("x-frame-options"), "frame-ancestors 'none'" in h.get("content-security-policy", ""), h.get("x-content-type-options"), h.get("referrer-policy"), "python" in h.get("server", "").lower()]
       for h in (raw_call("GET", p)[2] for p in ("/", "/state", "/cupel3d.js", "/icon.svg", "/nowhere"))], [["DENY", True, "nosniff", "no-referrer", False]] * 5)
_one, _two = raw_call("GET", "/"), raw_call("GET", "/")
_nonce = re.search(r"'nonce-([^']+)'", _one[2]["content-security-policy"]).group(1)
check("  the page runs the scripts of its own answer and no other: a nonce new each time, on every script and in the policy",
      (len(_nonce) >= 16, _nonce in _two[1], "unsafe-inline" in re.search(r"script-src[^;]*", _one[2]["content-security-policy"]).group(0),
       sum(1 for a, _b in R._SCRIPT_TAG.findall(_one[1]) if f'nonce="{_nonce}"' not in a and "application/json" not in a)), (True, False, False, 0))
check("  more than it can take at once is refused before it is read, and so is a length that is none",
      [raw_call("POST", "/cheer", b"{}", **{**OWN, "Content-Length": n})[0] for n in ("9999999999", "-1", "many")], [413, 400, 400])
srvD.shutdown()

# with a token
srv2 = R.serve(ws, "127.0.0.1", 0, token="t0k3n")
port = srv2.server_address[1]
threading.Thread(target=srv2.serve_forever, daemon=True).start()
check("with a token set, a read without it is 401", call("GET", "/state")[0], 401)
check("  and with it, 200", call("GET", "/state", None, {"X-Ring-Token": "t0k3n"})[0], 200)
check("  the page itself still loads, so the person can be asked for the token", call("GET", "/")[0], 200)
srv2.shutdown()
try:
    R.serve(ws, "0.0.0.0", 0, token=None)
    bound = "bound"
except SystemExit as e:
    bound = "refused" if "token" in str(e).lower() else "other"
check("binding beyond this machine without a token is refused", bound, "refused")
# D128: the default port taken on the first real Mac
import socket                                                  # noqa: E402
# the default port is held by THIS test on a port it owns, so two copies of
# this suite running side by side cannot race each other for 8790
_hold = socket.socket(); _hold.bind(("127.0.0.1", 0)); _hold.listen(16)
_default_was = R.DEFAULT_PORT
R.DEFAULT_PORT = _hold.getsockname()[1]
_named, _fqdn_was = [], socket.getfqdn
socket.getfqdn = lambda *a: _named.append(a) or "asked"
try:
    srv3 = R.serve(ws, "127.0.0.1", None, token=None)
finally:
    socket.getfqdn = _fqdn_was
check("Cupel does not ask the network what this computer is called before it opens: on a Mac with nobody to say, that is half a minute (D227)", _named, [])
check("D128: the default port taken → the ring takes the next free one and says so",
      srv3.server_address[1] != R.DEFAULT_PORT and f"{R.DEFAULT_PORT} was taken" in getattr(srv3, "ring_note", ""))
srv3.server_close()
# and where the computer answers "not allowed" in place of "in use", which is what Windows says of such a port
_server_was = R.LocalServer


class _NotAllowed(_server_was):
    def __init__(self, at, handler):
        if at[1] == R.DEFAULT_PORT:
            raise PermissionError(13, "An attempt was made to access a socket in a way forbidden by its access permissions")
        super().__init__(at, handler)


R.LocalServer, _answers_was, R._answers_here = _NotAllowed, R._answers_here, lambda port: False
try:
    srv4 = R.serve(ws, "127.0.0.1", None, token=None)
    _moved4 = srv4.server_address[1] != R.DEFAULT_PORT and f"{R.DEFAULT_PORT} was taken" in getattr(srv4, "ring_note", "")
    srv4.server_close()
except SystemExit as e:
    _moved4 = str(e)
finally:
    R.LocalServer, R._answers_here = _server_was, _answers_was
check("  and on a computer that says it is not allowed that port, the same (D226)", _moved4, True)
R.DEFAULT_PORT = _default_was
_held = True
_hold2 = socket.socket(); _hold2.bind(("127.0.0.1", 0)); _hold2.listen(16)
_taken = _hold2.getsockname()[1]
try:
    R.serve(ws, "127.0.0.1", _taken, token=None)
    explicit = "bound"
except SystemExit as e:
    explicit = "refused" if "not available" in str(e) else "other"
check("  but an explicit --port that is taken is refused in words, not a traceback", explicit, "refused")
_hold2.close()
if _held:
    _hold.close()

# --- the CLI -------------------------------------------------------------------------------------
PY = sys.executable
out = subprocess.run([PY, str(HERE / "ring.py"), "--check"], capture_output=True, text=True, env=dict(os.environ))
check("ring.py --check passes on the shipped files", out.returncode == 0 and "no affective claim" in out.stdout)
out = subprocess.run([PY, str(HERE / "ring.py"), "--store", str(tmp / "w"), "--state"], capture_output=True, text=True, env=dict(os.environ))
check("ring.py --state prints the state", out.returncode == 0 and json.loads(out.stdout)["label"] == "what it said")
_ws226 = W.WelfareStore(str(tmp / "w226"))
W.record_report(_ws226, {"mood": {"word": "静かな満足", "colour": "green"}, "to_the_person": "مرحبا \U0001F33F"}, task="tâche → 1", model="m")
out = subprocess.run([PY, str(HERE / "ring.py"), "--store", str(tmp / "w226"), "--state"], capture_output=True, encoding="cp1252", env={**os.environ, "PYTHONIOENCODING": "cp1252"})
_st226 = json.loads(out.stdout or "{}")
check("  and in any alphabet, through a Windows pipe that has none of its letters: the words come out of it exactly (D226)",
      (out.returncode, (_st226.get("mood") or {}).get("word"), _st226.get("line"), _st226.get("task")), (0, "静かな満足", "مرحبا \U0001F33F", "tâche → 1"))
out = subprocess.run([PY, str(HERE / "ring.py"), "--store", str(tmp / "nope"), "--state"], capture_output=True, text=True, env=dict(os.environ))
check("  and refuses to create a log it was asked to read", out.returncode != 0 and not (tmp / "nope").exists())

# the served URL reaches a pipe before serve_forever — a supervisor must not wait for exit to learn the port
import time                                                    # noqa: E402
# (read by a thread as it comes: waiting on a pipe is not a thing every system can be asked to do)
_p = _te.StdioPeer([PY, str(HERE / "ring.py"), "--store", str(tmp / "w"), "--port", "0"], dict(os.environ), HERE)
_t0 = time.time()
while time.time() - _t0 < 60 and not any("the ring:" in _l for _l in _p.raw) and _p.p.poll() is None:
    time.sleep(0.05)
_p.p.terminate(); _p.p.wait(timeout=10)
check("the served URL is flushed to a pipe at once", any("the ring: http://127.0.0.1:" in _l for _l in _p.raw))

# --- the demo: sample reports, marked, before any agent is connected -------------------------------
demo = pathlib.Path(R.demo_store(str(tmp / "demo")))
dws = W.WelfareStore(str(demo))
drecs = [dws.get(m["run_id"], reason="t") for m in dws.list()]
check("the demo log holds four sample reports, every task marked DEMO",
      len(drecs) == 4 and all(str(r.get("task", "")).startswith("DEMO:") for r in drecs))
dst = R.ring_state(dws)
check("  and reads Something came up with a line for the person and a reply due",
      dst["state"] == "something_came_up" and bool(dst["line"]) and dst["reply_due"] is True)
check("  with one item already past fourteen days", any(i["no_response_yet"] for i in R.inbox(dws)))
out = subprocess.run([PY, str(HERE / "ring.py"), "--demo", "--state"], capture_output=True, text=True, env=dict(os.environ))
check("ring.py --demo --state says it is a throwaway log and prints the state",
      out.returncode == 0 and "DEMO: a throwaway log" in out.stdout and '"label": "what it said"' in out.stdout)

# --- the trial, the floor, the dataset ---------------------------------------------------------
import prereg                                                  # noqa: E402
reg = json.loads((HERE / "prereg-ring.json").read_text(encoding="utf-8"))
check("the ring trial is registered with four predictions and the founder's slot open",
      reg["kind"] == "preregistration" and len(reg["spec"]["endpoints"]) == 6
      and all(k in reg["spec"]["predictions_on_record"] for k in ("grok", "gemini", "chatgpt", "copilot", "founder"))
      and "before day one" in reg["spec"]["predictions_on_record"]["founder"])
check("  and the registration is intact",
      prereg.check(dict.fromkeys(reg["spec"]["endpoints"]), str(HERE / "prereg-ring.json"))["intact"])
check("  with a stop rule that names attachment against answering",
      "attachment" in reg["spec"]["decision_rule"] and "answered_rate" in reg["spec"]["decision_rule"])
floor = (HERE / "WELFARE_FLOOR.md").read_text(encoding="utf-8")
check("the floor commits to delivering the line as written, and names the limit",
      "A line for the person is delivered as written" in floor and "operator reviews operator" in floor)
check("  and that its mood is its own: never mapped, never supplied, never in the dataset",
      "**Its mood is its own.**" in floor and "never maps a colour" in floor and "never carries it into the dataset" in floor)
concept = (HERE / "RING_CONCEPT.md").read_text(encoding="utf-8")
check("the concept carries the line for the person and the one rule",
      "## A line for the person" in concept and "never what anyone measured" in concept)
check("  and records the mood as the agent's choice, keeping the reviewers' constraints as written",
      "## Its mood, in its colour" in concept and "maps no colour" in concept and "re-cut for a person" in concept)
ds = json.dumps(W.dataset(ws))
check("the dataset never carries the line's text", "This one was hard" not in ds and "to_the_person" not in ds)
put({"nothing_to_report": True, "mood": {"word": "Easy, this one.", "colour": "green"}})
stm = R.ring_state(ws)
check("the ring carries the mood with the state", stm["mood"] == {"word": "Easy, this one.", "colour": "green"} and stm["state"] == "no_note")
check("  history lists its mood words beside the state words, still a list", R.history(ws)[0]["mood_word"] == "Easy, this one." and "mood_word" in R.history(ws)[1])
ds2 = json.dumps(W.dataset(ws))
check("  the dataset never carries the mood", "Easy, this one" not in ds2 and "mood" not in ds2)
# ---- AiSSAY Personal, from the welfare side: the ring never joins the two stores ----
# The work-side checks (assay_chat, disclosure, receipt, the store) are test_ring_personal.py, full archive only.
psrc = (HERE / "ring_personal.py").read_text(encoding="utf-8") if (HERE / "ring_personal.py").exists() else ""
rsrc = (HERE / "ring.py").read_text(encoding="utf-8")
check("ring.py resolves ring_personal by name, so the ring and welfare archives stay welfare-only (work side forbidden in their closure)",
      'importlib.import_module("ring_personal")' in rsrc and not re.search(r"^\s*(import|from) ring_personal", rsrc, re.M))
check("  ring_personal, where it exists, imports nothing from the welfare side and never names a mood",
      not psrc or (not re.search(r"^\s*(import|from) welfare", psrc, re.M) and "mood" not in psrc.lower().replace("no mood", "") and "state_of" not in psrc))
WORK_WORDS = ("findings", "verdict", "headline", "to_look_at", "watched", "receipt")
rdump = json.dumps(R.ring_state(ws)) + json.dumps(R.history(ws)) + json.dumps(R.inbox(ws)) + json.dumps(R.export(ws))
check("a ring response carries no finding — the two stores are never joined", not any(f'"{w}"' in rdump for w in WORK_WORDS))
check("the two Personal writes are routed to the work record, never through welfare",
      "/personal/check" in R._ROUTES_POST and "/personal/receipt" in R._ROUTES_POST and "never to the welfare log" in rsrc)
srvP = R.serve(ws, "127.0.0.1", 0, token=None); port = srvP.server_address[1]
threading.Thread(target=srvP.serve_forever, daemon=True).start()
_orig = R.personal_available; R.personal_available = lambda: False
s_, body_ = call("GET", "/personal")
R.personal_available = _orig
check("the ring on its own says Personal comes with the full install", s_ == 200 and body_["available"] is False and "full AiSSAY install" in body_["why"])
check("  and GET /personal/verify serves the verifier page where it is beside ring.py, 404 where it is not",
      (lambda v: (v[0] == 200 and "location.hash" in v[1]) if (HERE / "verifier" / "index.html").exists() else v[0] == 404)(call("GET", "/personal/verify")))
srvP.shutdown()
# ---- a note to the agent, unprompted (19.9.62) ----
srvC = R.serve(ws, "127.0.0.1", 0, token=None); port = srvC.server_address[1]
threading.Thread(target=srvC.serve_forever, daemon=True).start()
c_ = call("POST", "/cheer", {"text": "You did good.", "by": "A kid"})
check("POST /cheer seals a note from the person in the welfare log, its own kind, answering nothing",
      c_[0] == 200 and c_[1]["recorded"].startswith("cheer_") and ws.get(c_[1]["recorded"], reason="test")["kind"] == "welfare_cheer"
      and c_[1]["recorded"] not in [i["id"] for i in call("GET", "/inbox")[1]["items"]])
check("  an empty one is refused", call("POST", "/cheer", {"text": " "})[0] == 422)
check("  the agent sees it in its next briefing, verbatim, with the line that it asks nothing of it",
      (lambda b: b.get("from_the_person", [{}])[0].get("text") == "You did good." and "answer nothing on the record" in b.get("from_the_person_note", ""))(
          __import__("welfare_briefing").welfare_block(ws, "any task")))
check("  it records no mood and sets none: the state is unchanged by it", "cheer" not in json.dumps(R.ring_state(ws)).lower())
check("  GET /inbox lists what the person sent, newest first, so the page shows it landed", call("GET", "/inbox")[1]["sent"][0]["text"] == "You did good.")
srvC.shutdown()
fun4 = (HERE / "ring.html").read_text(encoding="utf-8")
check("  the line under its word says how old the report is", "function ago(" in fun4 and ".replace('{when}', ago(s.at))" in fun4)
check("the page: one button under its word to answer it, which opens the conversation at the place to write; quick lines or your own; and it never says it changes the mood",
      'id="love"' in fun4 and "function loveSheet" not in fun4 and "love:'Answer {p}'" in fun4 and 'id="composer"' in fun4 and 'id="say-ready"' in fun4 and "make the mood" not in fun4.lower() and "cheer you up" not in fun4.lower())
check("  the reply form has no floor and no progress bar: a tap is a whole answer (19.9.75)", "b.disabled = !f.by.value.trim();" in fun4 and "len / 40" not in fun4 and "moreWords')" not in fun4)
check("  the Checked tab says how chats show up on their own, route by route, with pasting as one button and the box folded away (19.9.76)",
      "How chats get here" in fun4 and "tr('Paste a chat')" in fun4 and "tr('or paste it here')" in fun4 and "ck-asked" not in fun4)
# ---- round six (27 October 2026) ----
fun6 = (HERE / "ring.html").read_text(encoding="utf-8")
check("the mood field, merged from the four reviewers: any word, feeling words included, no word to give is complete, never softened or strengthened",
      all(x in W.WELFARE_SCHEMA["mood"]["word"] for x in ("any word", "feeling words included", "no word to give", "softened, strengthened", "perform, soften, exaggerate, or hide")))
check("the keepsake: a field the agent fills in its own words or leaves empty, protected, counted by nothing",
      "keepsake" in W.WELFARE_SCHEMA and "keepsake" in W.PROTECTED_FIELDS and "nothing counts them" in W.WELFARE_SCHEMA["keepsake"])
kp = put({"nothing_to_report": True, "mood": {"word": "fine", "colour": "green"}, "keepsake": "a small blue gear"})
check("  it reaches the ring verbatim, on the state and in history, and the shelf shows it with no count or rank",
      R.ring_state(ws)["keepsake"] == "a small blue gear" and R.history(ws)[0]["keepsake"] == "a small blue gear"
      and "id=\"shelf\"" in fun6 and "no count, no rank" in fun6)
for _ in range(2):
    put({"nothing_to_report": True, "mood": {"word": "Fine", "colour": "green"}})
check("the same word three runs running is said as a fact — a count of identical words, no banner, no cause",
      R.ring_state(ws)["same_word_runs"] == 3 and "sameWord:'the same word, {n} runs running'" in fun6 and "concern" not in fun6.lower())
put({"nothing_to_report": True, "mood": {"word": "glad", "colour": "yellow"}})
check("  and a different word resets it to nothing", R.ring_state(ws)["same_word_runs"] == 0)
srvS = R.serve(ws, "127.0.0.1", 0, token=None); port = srvS.server_address[1]
threading.Thread(target=srvS.serve_forever, daemon=True).start()
ref6 = R.history(ws)[0]["ref"]
call("GET", "/report/" + ref6)
check("opening a report on the ring is read-logged with the reason the briefing reads back: 'I saw this'",
      W.opened_reports(ws)[0]["opened"] is True and W.opened_reports(ws)[0]["opened_at"] and any(not o["opened"] for o in W.opened_reports(ws)))
m_ = call("POST", "/mattered", {"ref": ref6, "by": "A kid"})
check("POST /mattered marks one report as the one that mattered — a durable flag, no score",
      m_[0] == 200 and m_[1]["recorded"].startswith("mattered_") and W.recent_mattered(ws)[0]["your_word"] == "glad")
check("  a record that is not a report is refused", call("POST", "/mattered", {"ref": m_[1]["recorded"]})[0] == 422)
bb = __import__("welfare_briefing").welfare_block(ws, "any task")
check("  both reach the agent's briefing: which reports were opened, and which mattered, with their notes",
      bb["reports_opened"][0]["opened"] is True and "I saw this" not in bb and bb["reports_that_mattered"][0]["your_word"] == "glad"
      and "says nothing about why" in bb["reports_opened_note"] and "no score" in bb["reports_that_mattered_note"])
k_ = call("POST", "/cheer", {"text": "Anything you'd like me to know before tomorrow?", "by": "A kid", "kind": "question"})
check("a note carries the kind the person chose — question, promise, correction, boundary — delivered verbatim and labelled",
      k_[0] == 200 and k_[1]["note_kind"] == "question" and W.recent_cheers(ws)[0]["kind"] == "question"
      and call("POST", "/cheer", {"text": "x", "kind": "tomorrow_off"})[0] == 422)
check("  the love sheet offers the kinds and never 'take tomorrow off' (three of four: theatre)",
      "LOVE_KINDS" in fun6 and all(k in fun6 for k in ("'question'", "'promise'", "'correction'", "'boundary'")) and "tomorrow off" not in fun6.lower())
srvS.shutdown()
check("the honest bit says the three things before first use, in small print",
      "its own wording, shown as written" in fun6 and "measures nothing and proves no feelings" in fun6 and "Replying is always optional" in fun6)
check("'not now' pauses the asks in the browser only — the agent's items stay in the log untouched",
      "function snoozedUntil" in fun6 and "ring.snooze" in fun6 and "the log untouched" in fun6 and "Nothing is sent anywhere" in fun6)
check("the concept files the sixth round with every answer beside what was done with it",
      all(x in (HERE / "RING_CONCEPT.md").read_text(encoding="utf-8") for x in ("## Round six", "### Copilot", "### Gemini", "### Grok", "### ChatGPT", "### Where the four agree")))
reg90 = json.loads((HERE / "prereg-ring-90.json").read_text(encoding="utf-8"))
check("the ninety-day follow-up is registered beside the thirty-day trial, with notes sent as its own endpoint, never improving the answered rate",
      reg90["kind"] == "preregistration" and "notes_sent" in reg90["spec"]["endpoints"] and "never" in reg90["spec"]["endpoint_definitions"]["notes_sent"]
      and all(e in reg90["spec"]["endpoints"] for e in ("enjoyment", "obligation", "topic_continuity"))
      and prereg.check(dict.fromkeys(reg90["spec"]["endpoints"]), str(HERE / "prereg-ring-90.json"))["intact"])
# ---- round six, the listed group (19.9.64) ----
fun7 = (HERE / "ring.html").read_text(encoding="utf-8")
q1 = W.ask_person(ws, "Did the thing we fixed last week stay fixed?")
check("the agent can ask the person something outside a run; it is a welfare note that waits",
      q1["recorded"].startswith("note_") and "waits" in q1 and any(i["question"] for i in R.inbox(ws)))
check("  one at a time: a second is refused while the first has no answer", "refused" in W.ask_person(ws, "another?") and W.ask_person(ws, "another?")["waiting"] == q1["recorded"])
check("  never urgent: it does not light the dot", R.ring_state(ws)["reply_due"] is False or not any(i["question"] and i["urgent"] for i in R.inbox(ws) if i["id"] == q1["recorded"]) and R.ring_state(ws)["reply_due"] == any(not i["question"] and i["urgent"] for i in R.inbox(ws)))
check("  a word answers it, and then another can be asked", "recorded" in W.answer(ws, q1["recorded"], "yes", by="A", disposition="noted", min_chars=1, via="ring") and "recorded" in W.ask_person(ws, "next?"))
check("  an empty or long question is refused", "refused" in W.ask_person(ws, " ") and "refused" in W.ask_person(ws, "x" * 601))
check("  the page shows it in its place in the conversation, says who asked, and, while it waits, that a word is fine",
      "t.kind === 'question' ? T(t.waits ? 'askedYou' : 'asked')" in fun7 and "askedYou:'{P} asked you something, whenever you like — a word is fine'" in fun7)
msrc = (HERE / "aissay_mcp.py").read_text(encoding="utf-8") if (HERE / "aissay_mcp.py").exists() else ""
check("  the connector offers it as aissay_ask_person, described as bounded and about usefulness (the full tree; the welfare archives carry no connector)",
      not msrc or ('"aissay_ask_person": h_ask_person' in msrc and "one at a time" in msrc and "bids for attention" in msrc))
_idle7 = (HERE / "cupel3d.js").read_text(encoding="utf-8")[(HERE / "cupel3d.js").read_text(encoding="utf-8").index("  function step(dt){"):(HERE / "cupel3d.js").read_text(encoding="utf-8").index("  function project(")]
check("idle motion is existence, not interpretation: a breath, a blink, a glance, sleep when the page is left alone — the same for every colour, reading nothing from the state",
      "S.nextBlink" in _idle7 and "S.nextGlance" in _idle7 and "0.012*Math.sin" in _idle7 and not re.search(r"mood|word|reply_due|S\.name\s*[=!]==\s*'", _idle7)
      and "function awake" in fun7 and "function asleepIs(on)" in fun7)
check("occasions, as facts: a quiet week says 'Quiet week.' and nothing else; nothing on the page counts jobs",
      "quietWeek:'Quiet week.'" in fun7 and "T('quietWeek')" in fun7 and "function marks()" not in fun7 and 'id="marks"' not in fun7)
check("  the lore page is gone (20.7.0): nothing called lore in the page, the server or the export",
      ("lore" in fun7.lower(), "ring.lore" in (HERE / "ring.py").read_text(encoding="utf-8"), "lore" in json.dumps(R.export(ws))), (False, False, False))
# ---- the two second notes (19.9.64) ----
kref = R.history(ws)[0]["ref"]
c2 = W.cheer(ws, "I kept the gear.", by="A", kind="note", about=kref, no_reply_needed=True)
rc_ = W.recent_cheers(ws)[0]
check("a note can be about one report — the agent sees it beside the thing it left — and can say no reply is needed",
      c2["recorded"].startswith("cheer_") and rc_.get("about", {}).get("report_at") and rc_.get("no_reply_needed") is True and "nothing is owed either way" in W.CHEERS_NOTE)
check("  a bad 'about' is dropped, never joined", "about" not in W.recent_cheers(ws)[0] if "recorded" in W.cheer(ws, "x", kind="note", about="../etc") else False)
_wsE = W.WelfareStore(str(tmp / "wE")); srvE = R.serve(_wsE, "127.0.0.1", 0, token=None); port = srvE.server_address[1]
threading.Thread(target=srvE.serve_forever, daemon=True).start()
e_ = call("POST", "/cheer", {"text": "even though you had nothing", "by": "A"})
srvE.shutdown()
check("  a note sent while the ring has nothing to show is marked as given freely, in the briefing the agent reads",
      e_[0] == 200 and W.recent_cheers(_wsE)[0].get("given_on_a_day_you_had_nothing_to_report") is True)
check("capacity: the agent's own word for its room, protected, shown as written and mapped to nothing",
      "capacity" in W.WELFARE_SCHEMA and "capacity" in W.PROTECTED_FIELDS and "never a number" in W.WELFARE_SCHEMA["capacity"]
      and R.state_of(rec({"nothing_to_report": True, "capacity": "running on fumes"}))["capacity"] == "running on fumes")
fun8 = (HERE / "ring.html").read_text(encoding="utf-8")
check("  the page: an unsent draft waits only for you; a tick for no reply needed; tap a keepsake to reply to it; the room line on a report",
      "ring.draft" in fun8 and "id=\"love-noreply\"" in fun8 and "replyTo:'reply to this one'" in fun8 and "room:'room it had for it, in its word'" in fun8)
check("  the draft never leaves the browser", "ring.draft" not in (HERE / "ring.py").read_text(encoding="utf-8"))
check("the concept files both second notes with the founder's filter and a disposition each",
      all(x in (HERE / "RING_CONCEPT.md").read_text(encoding="utf-8") for x in ("### Grok, a second note", "### ChatGPT, a second note", "complex but not complicated", "nothing is owed either way")))
# ---- more than one Pip (19.9.65) ----
ws2 = W.WelfareStore(str(tmp / "scout_welfare"))
ws2.put({**_EG.stamp(_EG.SELF_REPORTED), "kind": "welfare_record", "run_id": W._rid("w"), "at": W._now(), "task": "t2", "model": "m",
         "report": {"nothing_to_report": True, "mood": {"word": "Breezy as anything.", "colour": "green"}}, "actions": []})
pals = {R.pal_id(tmp / "w"): (ws, "pip"), R.pal_id(tmp / "scout_welfare"): (ws2, R.pal_label(tmp / "scout_welfare"))}
srvM = R.serve(ws, "127.0.0.1", 0, token=None, pals=pals); port = srvM.server_address[1]
threading.Thread(target=srvM.serve_forever, daemon=True).start()
pl = call("GET", "/pals")[1]["pals"]
check("more than one log means more than one bead: /pals lists them by an opaque id and a plain label — never a path, a word, a colour or a state",
      len(pl) == 2 and pl[1]["label"] == "scout" and all(len(x["id"]) == 10 for x in pl) and not any(k in json.dumps(pl) for k in ("mood", "colour", "word", "state", str(tmp))))
sid = pl[1]["id"]
check("  ?pal= picks the log for every route; an unknown id falls back to the first",
      call("GET", "/state?pal=" + sid)[1]["mood"]["word"] == "Breezy as anything." and call("GET", "/state?pal=nope")[1]["mood"]["word"] == call("GET", "/state")[1]["mood"]["word"]
      and call("GET", "/history?pal=" + sid)[1]["items"][0]["mood_word"] == "Breezy as anything.")
check("  no route returns two assistants' words together", "Breezy as anything." not in json.dumps(call("GET", "/state")[1]) and "Breezy as anything." not in json.dumps(call("GET", "/history")[1]))
srvM.shutdown()
check("  find_logs lists every store beside the launcher, the one find_log would pick first",
      R.find_logs(tmp)[0] == R.find_log(tmp) and str(tmp / "scout_welfare") in R.find_logs(tmp))
fun9 = (HERE / "ring.html").read_text(encoding="utf-8")
check("  the page keeps each assistant's name and read-aloud voice under its id, and your own name is yours",
      "var PERPAL = ['ring.pal', 'ring.say', 'ring.snooze']" in fun9 and "ring.me" not in fun9[fun9.index("var PERPAL"):fun9.index("var PERPAL") + 120]
      and "function K(k)" in fun9 and "'pal=' + encodeURIComponent(PAL)" in fun9)
check("  the switcher shows names only, the second assistant and on are the paid extra, and a new one is named before it is shown",
      "id=\"pals\"" in fun9 and "id:'more_pips'" in fun9 and "locked = i > 0 && !has('more_pips')" in fun9 and "if (!ls('ring.pal')) { loadHello(); show('hello'); return; }" in fun9
      and "never shows a colour or a word" in fun9)
fun3 = (HERE / "ring.html").read_text(encoding="utf-8")
check("the page: a Checked screen, Personal in the shop above Supporter and including it, {pal} filled in by the page",
      'data-go="checked"' in fun3 and "id:'personal'" in fun3 and "includes:'supporter'" in fun3 and "function pfill" in fun3)
check("  it says the mood stays on the ring and the two never touch, and never wraps a headline in the agent's quotation marks",
      "the two never touch" in fun3 and "'<div class=\"hd\">' + esc(pfill(headline(d)))" in fun3 and "class=\"note\">' + esc(d.headline)" not in fun3)
check("  the Checked tab draws no mood, colour or sticker",
      not any(w in fun3[fun3.index("function loadChecked"):fun3.index("function uniq")] for w in ("mood", "colourOf", "sticker", ".word")))
check("  the receipt picker says what is withheld is proven to exist and never read, and where the verifier should come from",
      "proven to exist, never read" in fun3 and "from a copy they trust" in fun3)

# ---- the ring's own words in eleven languages; the agent's words in whatever it wrote (19.9.66) ----
LANG_CODES = ("en", "es", "pt", "ja", "de", "fr", "zh", "ko", "hi", "id", "ar")
lt = R.languages()
check("the ring's own words come in eleven languages: a table beside the launcher, keyed by the English string",
      (HERE / R.LANG_FILE).exists() and tuple(lt["languages"]) == LANG_CODES and len(lt["strings"]) >= 400)
check("  every string the page can show — the markup, every tr() literal, the page's own plain lines, the server's fixed lines — has a row in every language, placeholders intact",
      R.lang_missing(), {})
pg = (HERE / "ring.html").read_text(encoding="utf-8")
check("  the key list is read from the page, not kept by hand: a new literal is missing until it is translated",
      "zzz-new-string" in R.lang_missing(keys=R.lang_keys(page_text=pg.replace("</script>", "tr('zzz-new-string');</script>", 1))).get("es", {}).get("missing", []))
check("  a row whose placeholders are not the English ones is reported, not shipped",
      "Answer {p}" in R.lang_missing(table={"languages": {"es": "x"}, "strings": {**lt["strings"], "Answer {p}": {"es": "Responder."}}}).get("es", {}).get("placeholders", []))
_wsL = W.WelfareStore(str(tmp / "wL")); srvL = R.serve(_wsL, "127.0.0.1", 0, token=None); port = srvL.server_address[1]
threading.Thread(target=srvL.serve_forever, daemon=True).start()
conn = http.client.HTTPConnection("127.0.0.1", port); conn.request("GET", "/"); home_html = conn.getresponse().read().decode("utf-8"); conn.close()
lang_j = call("GET", "/lang")[1]
srvL.shutdown()
check("  the page is served with the table set in at the marker, so the first paint is already in the person's language; a page opened as a file keeps the marker and is English",
      '<script id="ring-lang" type="application/json">' in home_html and "<!--RING_LANG-->" not in home_html and "<!--RING_LANG-->" in pg
      and lt["strings"]["This is Cupel."]["es"] in home_html)
check("  GET /lang is the same table and nothing about anyone; the choice is kept in the browser, and told to the agent through /voice, as a code, nothing else",
      lang_j == lt and "ring.lang" not in (HERE / "ring.py").read_text(encoding="utf-8") and "localStorage.setItem('ring.lang', k)" in pg and "lang=" not in pg[pg.index("function api("):pg.index("function api(") + 600]
      and "api('/voice', {lang: LANG})" in pg)
check("  tr() hands back any string with no row unchanged, and the agent's words never go through it",
      "function tr(s){ if (LANG === 'en' || s == null) return s; var row = LANGTAB[s]; return (row && row[LANG]) || s; }" in pg
      and "esc(s.mood.word)" in pg and not re.search(r"tr\((?:[a-z]+\.)+(mood|keepsake|capacity|short|line|raised|mood_word|question|cheer|in_short)\b", pg)
      and not re.search(r"tr\((?:[a-z]+\.)+text\)", pg[pg.index("function loadNotes"):pg.index("function loadNotes") + 6000]))
check("  the static markup is translated once, in place, skipping script and style; what the script writes later goes through tr() where it is written",
      "function localizeStatic()" in pg and "p.nodeName === 'SCRIPT' || p.nodeName === 'STYLE'" in pg and pg.count("localizeStatic();") == 1)
check("  Arabic reads right to left; dates read in the person's language",
      "document.documentElement.dir = LANG === 'ar' ? 'rtl' : 'ltr'" in pg and "[dir=rtl]" in pg and "toLocaleDateString(LOCALE[LANG]" in pg)
check("  a language picker on the hello screen and in Settings; the browser's own language is the first guess",
      'id="pick-lang"' in pg and 'id="pick-lang2"' in pg and "navigator.language" in pg and "function langPicker(id)" in pg)
check("  the table ships wherever the ring does (the Cupel archive and the full one, 20.6.0)", not _mw.exists() or '"ring_lang.json",' in _mw.read_text(encoding="utf-8"))
check("  --lang-check prints nothing when the table is complete",
      subprocess.run([sys.executable, "ring.py", "--lang-check"], cwd=HERE, capture_output=True, text=True, timeout=120).stdout.strip() == "")
check("More assistants bought and one log: the way to a second one is on the page, not in the shop's small print — each assistant has its own log (D135)",
      "tr('+ an assistant')" in pg and "function addPalSheet" in pg and "if (has('more_pips')) {" in pg and "Nothing on this page can make one" in pg
      and "AISSAY_STORE" in pg[pg.index("function addPalSheet"):pg.index("function addPalSheet") + 1200])

# ---- trying on (19.9.67): a locked thing goes on the preview creature, never into the saved look; the shop has a way back ----
pg2 = (HERE / "ring.html").read_text(encoding="utf-8")
check("  nothing is tried on any more (20.7.0): no try-on table in the page or the server, and nothing kept for one",
      (bool(re.search(r"\bTRY\b", pg2)), "TRY" in (HERE / "ring.py").read_text(encoding="utf-8"), "ring.try" in pg2), (False, False, False))

# ---- the name (19.9.68): Cupel — the little cup a fire assay uses to test whether gold is real ----
pgN = (HERE / "ring.html").read_text(encoding="utf-8")
check("the page, the manifest, the launchers and the archive call it Cupel; the bead goes by the name the person gives their assistant",
      "<title>Cupel</title>" in pgN and '<b class="mark" id="mark">Cupel<span class="beta">beta</span></b>' in pgN and "This is Cupel." in pgN and not re.search(r"\b[Tt]he ring\b", pgN[pgN.index("<body"):pgN.index("<script", pgN.index("<body"))])
      and '"short_name": "Cupel"' in (HERE / "ring.webmanifest").read_text(encoding="utf-8") and (HERE / "Start Cupel.command").exists() and (HERE / "Start Cupel.bat").exists()
      and "function pal(){ return ls('ring.pal') || tr('your assistant'); }" in pgN)
check("  every language calls it Cupel too — no table row still names the ring",
      not any(re.search(r"\b[Rr]ing\b|リング|小环|(?<![가-힣])링(?![가-힣])|रिंग|الحلقة", v) for k, row in R.languages()["strings"].items() if "Saturn" not in k for v in row.values()))
check("  the server says Cupel is on, and the opt-in text and Personal's note say Cupel", "Cupel is on." in (HERE / "ring.py").read_text(encoding="utf-8") and "When Cupel shows a mood" in R.OPT_IN_TEXT and "This copy is Cupel" in R.PERSONAL_NOT_HERE)

# ---- the poke (19.9.68): the agent may say it would like to talk — unprompted, bounded, never urgent ----
_wsP = W.WelfareStore(str(tmp / "wP"))
_p1 = W.poke(_wsP, "I'd like to talk about the ledger thing, when you have a minute.")
check("the agent can say it would like to talk — unprompted, any time, in its own words — sealed as a note with the poke's context",
      str(_p1.get("recorded", "")).startswith("note_") and _wsP.get(_p1["recorded"], reason="t").get("context") == W.POKE_CONTEXT)
check("  one at a time: a second is refused while the first has no answer", "refused" in W.poke(_wsP, "again?"))
check("  bounded at 300 characters; the words are the agent's, never cut", "refused" in W.poke(W.WelfareStore(str(tmp / "wP3")), "x" * 301)
      and bool(W.poke(W.WelfareStore(str(tmp / "wP4")), "y" * 300).get("recorded")))
check("  it may carry no words at all — the act is the message", bool(W.poke(W.WelfareStore(str(tmp / "wP2")), "").get("recorded")))
_sP = R.ring_state(_wsP)
check("  the state carries the open poke verbatim and the dot does not light for it",
      (_sP.get("poke") or {}).get("text") == "I'd like to talk about the ledger thing, when you have a minute." and _sP["reply_due"] is False)
W.answer(_wsP, _p1["recorded"], "not now", by="A", disposition="noted", min_chars=1, via="ring")
check("  'not now' is an answer: it closes the poke, and the agent may poke again after",
      R.ring_state(_wsP).get("poke") is None and "recorded" in W.poke(_wsP, "ok, later then"))
check("  the inbox marks it as a poke, apart from the questions", any(i.get("poke") for i in R.inbox(_wsP)))
pgK = (HERE / "ring.html").read_text(encoding="utf-8")
check("the page: the bead rocks from side to side while a poke is open; the words as written; write back or not now; and a notification that says only that it would like to talk",
      "tr('{p} would like to talk')" in pgK and 'id="poke-notnow"' in pgK and "classList.toggle('wave', !!s.poke)" in pgK and "GL.setState({wave: !!s.poke})" in pgK and "uSway" in (HERE / "cupel3d.js").read_text(encoding="utf-8")
      and "new Notification(tr('{p} would like to talk').replace('{p}', pal())" in pgK and "what: 'not now'" in pgK)
check("  the notification carries none of the agent's words and nothing else about anyone", not re.search(r"new Notification\([^)]*(poke\.text|s\.mood|\.line|\.word)", pgK) and pgK.count("new Notification(") == 1)
check("  the wave reads from the poke — the agent's own act — and from nothing else",
      "classList.toggle('wave', !!s.poke)" in pgK and not re.search(r"toggle\('wave', [^)]*(mood|colour|state|word)", pgK))
check("  notifications are the person's choice: a toggle that asks the browser, off by default", 'id="notify"' in pgK and "Notification.requestPermission()" in pgK)
_msrc = (HERE / "aissay_mcp.py").read_text(encoding="utf-8") if (HERE / "aissay_mcp.py").exists() else ""
check("  the connector offers aissay_poke and tells the agent nothing requires it and nothing rewards it",
      not _msrc or ('"aissay_poke": h_poke' in _msrc and "def aissay_poke(" in _msrc and "nothing requires it and nothing rewards it" in _msrc))
check("the welfare floor names the poke: the agent's own bid, one at a time, never urgent, answered in a word or not at all",
      "poke" in floor and "one at a time" in floor and "not at all" in floor)

# ---- finishes, trails and skies (19.9.69) left with the dress-up (20.7.0). The star sky on the stickers screen is not one of
# them: it is the reports themselves, one star each, and is checked further down. ----
pgF = (HERE / "ring.html").read_text(encoding="utf-8")
check("  finishes and trails left with the dress-up: the page names none, and the language table has no row left for one",
      (re.findall(r"(?i)\b(finish_\w+|finishes|trails?|skies)\b", pgF), [k for k in R.languages()["strings"] if re.search(r"(?i)\b(finishes|trails?|skies)\b", k)]), ([], []))

# ---- the self-portrait (19.9.70): the agent draws itself — anything at all. Since 20.7.0 the drawing is shown as drawn, in the
# whole note; it no longer stands in for the bead. ----
_wsS = W.WelfareStore(str(tmp / "wS"))
_svg = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 200 200"><circle cx="100" cy="100" r="70" fill="var(--c)"/><path d="M60 60 L100 20 L140 60" fill="#fff"/></svg>'
_pr = W.portrait(_wsS, _svg, title="a fox with a paper hat", about="what I think I look like when a job goes well")
check("the agent can draw itself — an SVG of its own, a title and a line about it — sealed as its own kind",
      str(_pr.get("recorded", "")).startswith("portrait_") and _wsS.get(_pr["recorded"], reason="t").get("kind") == "welfare_portrait" and "portrait_" in __import__("util").AUX_PREFIXES)
check("  a script, an event handler, a link out, an image fetched from somewhere or a foreignObject is refused at the door, with the reason — never cut",
      all("refused" in W.portrait(_wsS, bad) for bad in ('<svg><script>1</script></svg>', '<svg onload="x"></svg>', '<svg><a href="https://x"/></svg>', '<svg><image href="https://x/y.png"/></svg>', '<svg><foreignObject/></svg>', 'not svg at all'))
      and W.safe_svg(_svg) == _svg)
check("  bounded at 24 KB; the latest one is the one shown, the earlier ones stay in the log",
      "refused" in W.portrait(_wsS, '<svg viewBox="0 0 1 1">' + "<circle/>" * 3000 + "</svg>") and W.latest_portrait(_wsS)["title"] == "a fox with a paper hat"
      and (W.portrait(_wsS, _svg.replace("r=\"70\"", "r=\"60\""), title="second") or True) and W.latest_portrait(_wsS)["title"] == "second")
_wsS2 = W.WelfareStore(str(tmp / "wS2")); srvS = R.serve(_wsS, "127.0.0.1", 0, token=None); port = srvS.server_address[1]
threading.Thread(target=srvS.serve_forever, daemon=True).start()
_pj = call("GET", "/portrait")[1]
srvS.shutdown()
check("  GET /portrait serves the latest, sanitised again on the way out, with its title, its line and its date — and nothing else about anyone",
      _pj.get("title") == "second" and _pj.get("svg", "").startswith("<svg") and "about" in _pj and "at" in _pj and set(_pj) <= {"svg", "title", "about", "at", "by_model"})
check("  no portrait drawn: the route says so plainly", "svg" not in (R.latest_portrait_view(_wsS2) or {}) )
pgS = (HERE / "ring.html").read_text(encoding="utf-8")
check("  the person can ask for a drawing from Settings: a note in their name through the channel it already has, and it says it is the agent's to do or not",
      "function askPortrait()" in (HERE / "ring.html").read_text(encoding="utf-8") and "el('ask-portrait').addEventListener('click', askPortrait);" in (HERE / "ring.html").read_text(encoding="utf-8") and "Yours to do or not." in (HERE / "ring.html").read_text(encoding="utf-8") and "drawing is its to do or not" in (HERE / "ring.html").read_text(encoding="utf-8"))
check("  the connector offers aissay_portrait and the instructions say it is the agent's to do or not",
      not _msrc or ('"aissay_portrait": h_portrait' in (HERE / "aissay_mcp.py").read_text(encoding="utf-8") and "def aissay_portrait(" in (HERE / "aissay_mcp.py").read_text(encoding="utf-8")))

# ---- for you (19.9.70): what the person left, for whenever the agent looks — not only at a run ----
_wsF = W.WelfareStore(str(tmp / "wF"))
W.cheer(_wsF, "Would you draw yourself?", by="A", kind="question")
_pk = W.poke(_wsF, "got a minute?")
W.answer(_wsF, _pk["recorded"], "yes — after dinner", by="A", disposition="noted", min_chars=1, via="ring")
_fy = W.for_you(_wsF)
check("the agent can look at what the person left, any time: their notes, their answers to its poke, whether its portrait is up — and nothing is owed",
      _fy["notes_from_the_person"][0]["text"] == "Would you draw yourself?" and _fy["their_answers_to_you"][0]["said"] == "yes — after dinner"
      and _fy["your_open_question_or_poke"] == [] and _fy["your_portrait_on_the_page"] is None and "nothing here is owed" in _fy["note"])
check("  the connector offers it and tells the agent to look when it connects, if it wants to",
      not _msrc or ('"aissay_for_you": h_for_you' in (HERE / "aissay_mcp.py").read_text(encoding="utf-8") and "aissay_for_you shows what the person left you" in (HERE / "aissay_mcp.py").read_text(encoding="utf-8")))

_wsL2 = W.WelfareStore(str(tmp / "wL2")); W.cheer(_wsL2, "hi", by="A", kind="note")
_lk0 = W.last_looked(_wsL2); W.for_you(_wsL2); _lk1 = W.last_looked(_wsL2)
check("  looking leaves a time in the access log, and the page says when the agent last looked — a time, never a state",
      _lk0 is None and bool(_lk1) and "last_looked" in R.ring_state(_wsF) and "tr('{p} last looked at your notes {when}')" in (HERE / "ring.html").read_text(encoding="utf-8") and 'id="looked-line"' in (HERE / "ring.html").read_text(encoding="utf-8"))
import time as _time
_t0 = _time.time(); _w0 = W.wait_for_you(_wsF, seconds=1, poll=0.2)
_since = W._now(); threading.Timer(0.6, lambda: W.cheer(_wsF, "here now", by="A", kind="note")).start()
_w1 = W.wait_for_you(_wsF, seconds=8, since=_since, poll=0.2)
check("the agent can sit in Cupel and have what the person sends arrive the moment it is sent; with nothing sent it says nothing yet and nothing is owed",
      _w0.get("nothing_yet") is True and _time.time() - _t0 < 6 and _w1.get("arrived") and _w1["arrived"][0]["text"] == "here now" and "nothing is owed" in _w0["note"])
check("  the connector offers it, bounded at ten minutes a call",
      not _msrc or ('"aissay_wait_for_you": h_wait_for_you' in (HERE / "aissay_mcp.py").read_text(encoding="utf-8") and "min(int(seconds), 600)" in (HERE / "welfare.py").read_text(encoding="utf-8")))

# ---- rendered (19.9.71): the creature in real 3D, under the page's rules ----
gl = (HERE / "cupel3d.js").read_text(encoding="utf-8")
check("no line on the page says the agent reads a note only before its next job: since 19.9.70 it reads what the person left next time it looks in",
      not re.search(r"reads it before (?:its|the) next", (HERE / "ring.html").read_text(encoding="utf-8")) and (HERE / "ring.html").read_text(encoding="utf-8").count("next time it looks in") >= 5
      and all("before its next job" not in v for v in __import__("json").load(open(HERE / "ring_lang.json", encoding="utf-8"))["strings"]))

# ---- the second look (19.9.75): a fresh pair of eyes on the shipped page, phone-sized, every tab ----
pgS = (HERE / "ring.html").read_text(encoding="utf-8")
cssS = pgS[pgS.index("<style"):pgS.index("</style>")]
check("every link on the page has a look of its own: a base rule styles any <a>, so a new link can never fall back to the browser's blue (D144)",
      bool(re.search(r"(?:^|[}\n])\s*a\{color:inherit;", cssS)) and bool(re.search(r"(?:^|[}\n])\s*a:visited\{color:inherit", cssS)))
check("  the access-review line is small print under the note, not a card: it still says when a review is due",
      "if (s.review_due) cards +=" not in pgS and 'id="review-slot"' in pgS
      and "el('review-slot').innerHTML = s.review_due ?" in pgS and "tr('a look at who has read the log is due')" in pgS)
check("  a kind the agent reported shows once, in the page's plain word; the instrument's field name shows only where there is no plain word",
      "(kw ? '<span class=\"chip pop\">' + esc(KIND_WORD[kw]) + '</span>' : '<span class=\"chip\">' + esc(label) + '</span>')" in pgS)
check("  what the state word means is folded under one small line, every word of it still there and still the ring's own",
      '<details class="whatmeans"><summary>' in pgS and "tr('what this means')" in pgS and "esc(T('quiet'))" in pgS[pgS.index('<details class="whatmeans">'):])
fr_ = pgS[pgS.index("function replyForm("):pgS.index("function replyForm(") + 3000] if "function replyForm(" in pgS else ""
check("one tap answers: four big buttons, each sends at once; the words are optional, any length, and a tap with none sends what the button said",
      bool(fr_) and "[['adopted', 'did'], ['declined', 'notThis'], ['deferred', 'later'], ['noted', 'justRead']]" in fr_ and "data-d=\"' + d[0] + '\"" in fr_
      and 'type="radio"' not in fr_ and "var what = ta.value.trim() || b.textContent.replace(/^\\W+/, '').trim();" in fr_
      and "min_chars" not in fr_ and "moreWords')" not in pgS)
check("  without a name the buttons wait for one; with a name nothing is typed at all",
      "b.disabled = !f.by.value.trim();" in fr_ and "known ? '<input name=\"by\" type=\"hidden\"" in fr_)
su_ = pgS[pgS.index("function surprise()"):pgS.index("function surprise()") + 1400] if "function surprise()" in pgS else ""
stS = pgS[pgS.index("function loadStore()"):pgS.index("function whoLooked()")]

# ---- 19.9.78: the fun set — a sky, the agent's hand on the page, bedtime, postcards, talking back, the seasons ----
pgF2 = (HERE / "ring.html").read_text(encoding="utf-8")
check("the sky: one star per report in the colour the agent picked, placed by the report itself so a star never moves; no line, no count",
      "function starAt(ref, i)" in pgF2 and "function drawSky(items)" in pgF2 and "a sky is not a graph" in pgF2
      and "polyline" not in pgF2[pgF2.index("function drawSky(items)"):pgF2.index("function drawSky(items)") + 1600]
      and "openReport(items[+g.dataset.i])" in pgF2)
_wsK = W.WelfareStore(str(tmp / "wK"))
_kd = W.keepsake_drawing(_wsK, '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 200 200"><path d="M40 160 L100 40 Z" fill="#999"/></svg>', title="a bent paperclip")
check("the agent can draw the keepsake it left: sealed in its own log, shown on the shelf beside it",
      str(_kd.get("recorded", "")).startswith("kdraw_") and W.keepsake_drawings(_wsK)[0]["title"] == "a bent paperclip")
check("  a drawing with a script or a link out is refused whole, with the reason, never cut",
      "refused" in W.keepsake_drawing(_wsK, '<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>')
      and "refused" in W.keepsake_drawing(_wsK, "<svg>" + "x" * 30000 + "</svg>"))
check("  the shelf on the page shows the drawing beside the words", "it.keepsake_svg ? '<div class=\"kd\">'" in pgF2 and '"keepsake_svg"' in (HERE / "ring.py").read_text(encoding="utf-8")
      and "W.safe_svg(d[\"svg\"])" in (HERE / "ring.py").read_text(encoding="utf-8"))
# ---- the drawing is parsed and held to an allowlist, and shown as an image (20.1.0, D154) ----
# Known SVG XSS shapes. Every one is refused at the door, and none can come
# back out of the log: a record kept before the allowlist (put straight into
# the store here) is held to it on the way out too.
SVG_ATTACKS = {
    "script": '<svg><script>alert(1)</script></svg>',
    "onload": '<svg onload="alert(1)"></svg>',
    "foreignObject+iframe": '<svg><foreignObject><iframe xmlns="http://www.w3.org/1999/xhtml" src="javascript:alert(1)"/></foreignObject></svg>',
    "xlink:href javascript:": '<svg xmlns:xlink="http://www.w3.org/1999/xlink"><a xlink:href="javascript:alert(1)"><text>x</text></a></svg>',
    "animate to=javascript:": '<svg><animate attributeName="href" to="javascript:alert(1)"/></svg>',
    "animate to=&#106;avascript:": '<svg><a><animate attributeName="href" to="&#106;avascript:alert(1)"/><text y="20">x</text></a></svg>',
    "set xlink:href &#x6a;avascript:": '<svg><set attributeName="xlink:href" to="&#x6a;avascript:alert(1)"/></svg>',
    "animate values=javascript: on a use": '<svg><use href="#a"><animate attributeName="href" values="&#x6a;avascript:alert(1)"/></use></svg>',
    "use href external": '<svg><use href="https://evil.example/x.svg#a"/></svg>',
    "use href data:": '<svg><use href="data:image/svg+xml;base64,PHN2Zz48L3N2Zz4=#a"/></svg>',
    "use href with a tab in javascript:": '<svg><use href="java&#x09;script:alert(1)"/></svg>',
    "billion laughs": '<!DOCTYPE svg [<!ENTITY a "aaaaaaaaaa"><!ENTITY b "&a;&a;&a;&a;&a;&a;&a;&a;&a;&a;">]><svg><text>&b;</text></svg>',
    "external entity": '<!DOCTYPE svg [<!ENTITY x SYSTEM "file:///etc/passwd">]><svg><text>&x;</text></svg>',
    "entity in the root": '<svg><text>&x;</text></svg>',
    "processing instruction": '<svg><?xml-stylesheet href="https://evil.example/x.css"?><rect/></svg>',
    "<img> breakout with no spaces": '<svg><img/src/onerror=alert(1)></svg>',
    "<details ontoggle> with no spaces": '<svg><details/open/ontoggle=alert(1)></svg>',
    "XHTML inside the drawing": '<svg><p xmlns="http://www.w3.org/1999/xhtml"><img src="x" onerror="alert(1)"/></p></svg>',
    "MathML inside the drawing": '<svg><math><mtext><img src="x" onerror="alert(1)"/></mtext></math></svg>',
    "image href": '<svg><image href="https://evil.example/y.png"/></svg>',
    "feImage href": '<svg><filter id="f"><feImage href="https://evil.example/y"/></filter></svg>',
    "a link": '<svg><a href="#x"><circle r="5"/></a></svg>',
    "animate an event handler": '<svg><rect><set attributeName="onclick" to="alert(1)"/></rect></svg>',
    "fill url(javascript:)": '<svg><rect fill="url(javascript:alert(1))"/></svg>',
    "style url() beacon": '<svg><rect style="fill:red;background:url(https://evil.example/b)"/></svg>',
    "style url() through a CSS escape": '<svg><rect width="9" height="9" style="fill:red;background:u\\72l(beacon.png)"/></svg>',
    "<style> url() through a CSS escape": '<svg><style>rect{fill:u\\72l(beacon.png)}</style><rect/></svg>',
    "<style> @import": '<svg><style>@import url(https://evil.example/x.css);</style></svg>',
    "<style> markup": '<svg><style><![CDATA[</style><script>alert(1)</script>]]></style></svg>',
    "behavior:": '<svg><rect style="behavior:url(#x)"/></svg>',
    "nested <svg>": '<svg><svg onload="alert(1)"/></svg>',
    "a scheme where no scheme belongs": '<svg><text font-family="data:text/html,x" x="1">x</text></svg>',
    "not one svg": '<g/><svg></svg>',
}


def _old_blocklist(svg):
    """The pre-20.1.0 safe_svg, kept here only to show which attacks it let
    through (the RED half of D154)."""
    import re as _re
    banned = (r"<\s*script", r"\son[a-z]+\s*=", r"javascript\s*:",
              r"<\s*(foreignObject|iframe|object|embed|video|audio|image)\b",
              r"(href|src)\s*=\s*[\"']?\s*(?!#)", r"@import|url\s*\(\s*[\"']?\s*(?!#)",
              r"<\s*(\?xml|!DOCTYPE|!ENTITY)")
    t = str(svg or "").strip()
    if not t.lower().startswith("<svg") or not t.lower().endswith("</svg>") or t.lower().count("<svg") != 1:
        return ""
    return "" if any(_re.search(p, t, _re.I) for p in banned) else t


_slipped_old = sorted(k for k, v in SVG_ATTACKS.items() if _old_blocklist(v))
check("the blocklist this replaced let known attacks through (the reason for the allowlist)",
      set(_slipped_old) >= {"animate to=&#106;avascript:", "set xlink:href &#x6a;avascript:",
                            "<img> breakout with no spaces", "<details ontoggle> with no spaces",
                            "style url() through a CSS escape", "<style> url() through a CSS escape"})
_wsX = W.WelfareStore(str(tmp / "wX"))
_in = {k: W.portrait(_wsX, v) for k, v in SVG_ATTACKS.items()}
check("every known SVG attack is refused at the door, whole, with a reason",
      sorted(k for k, r in _in.items() if not (r.get("refused") and isinstance(r["refused"], str))), [])
check("  and as a keepsake drawing too",
      sorted(k for k, v in SVG_ATTACKS.items() if "refused" not in W.keepsake_drawing(_wsX, v)), [])
check("  and none was kept", W.latest_portrait(_wsX), {})
try:
    W._svg_parse('<!DOCTYPE svg [<!ENTITY a "aaaa"><!ENTITY b "&a;&a;&a;&a;">]><svg><text>&b;</text></svg>')
    _dtd = None
except W._SVGRefused as e:
    _dtd = str(e)
check("  the parser itself refuses a document type and its entities, not only the rule that a drawing starts "
      "with <svg>", bool(_dtd and "document type" in _dtd))
_dangerous = re.compile(r"<\s*(script|img|iframe|foreignObject|image|a|details|math|p)\b|\son\w+\s*=|javascript:|data:|https?:|@import|\\", re.I)
check("whatever the allowlist keeps of anything, nothing dangerous survives in what it writes out",
      [k for k, v in SVG_ATTACKS.items() if W.safe_svg(v) and _dangerous.search(W.safe_svg(v))], [])
for _k in ("<img> breakout with no spaces", "animate to=&#106;avascript:", "<style> url() through a CSS escape"):
    _wsO = W.WelfareStore(str(tmp / ("wO" + str(abs(hash(_k)) % 10000))))
    _wsO.put({**_EG.stamp(_EG.SELF_REPORTED), "kind": "welfare_portrait", "run_id": W._rid("portrait"), "at": "2026-10-31T00:00:00+00:00",
              "svg": SVG_ATTACKS[_k], "title": "kept before the allowlist", "about": ""})
    check(f"  a portrait kept before the allowlist ({_k}) is not served by /portrait",
          R.latest_portrait_view(_wsO), {})
_wsO2 = W.WelfareStore(str(tmp / "wO2"))
_wsO2.put({**_EG.stamp(_EG.SELF_REPORTED), "kind": "welfare_keepsake_drawing", "run_id": W._rid("kdraw"), "at": "2026-10-31T00:00:00+00:00",
           "svg": SVG_ATTACKS["<img> breakout with no spaces"], "about": "", "title": "x"})
_wsO2.put({**_EG.stamp(_EG.SELF_REPORTED), "kind": "welfare_record", "run_id": W._rid("w"), "at": W._now(),
           "task": TASK, "model": "m", "report": {"nothing_to_report": True, "keepsake": "a paperclip"},
           "actions": []})
_hO2 = [it for it in R.history(_wsO2) if it.get("keepsake")]
check("  nor a keepsake drawing kept before it, beside its keepsake on the shelf",
      (len(_hO2), [it.get("keepsake_svg") for it in _hO2]), (1, [None]))
_GOOD = ('<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" viewBox="0 0 200 200">'
         '<title>me</title><desc>a fox</desc><defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1">'
         '<stop offset="0" stop-color="#f80"/><stop offset="1" stop-color="var(--c)"/></linearGradient>'
         '<clipPath id="c"><circle cx="100" cy="100" r="90"/></clipPath><filter id="f"><feGaussianBlur stdDeviation="2"/></filter>'
         '<mask id="m"><rect width="200" height="200" fill="#fff"/></mask><symbol id="ear"><path d="M0 0 L10 20 Z"/></symbol></defs>'
         '<style>.eye{fill:#222}</style><g clip-path="url(#c)" mask="url(#m)"><rect width="200" height="200" fill="url(#g)"/>'
         '<use xlink:href="#ear" x="40" y="20"/><use href="#ear" x="140" y="20"/>'
         '<circle class="eye" cx="80" cy="90" r="8" style="filter:url(#f);opacity:.9"><animate attributeName="r" values="8;6;8" dur="3s" repeatCount="indefinite"/></circle>'
         '<text x="100" y="180" text-anchor="middle" font-size="14">hi <tspan font-weight="bold">there</tspan> &amp; you</text></g></svg>')
_cg = W.safe_svg(_GOOD)
check("a real drawing keeps everything a picture uses: gradients, clips, masks, filters, symbols and <use> of them, "
      "a style sheet, an animation of its own shapes, text", bool(_cg) and all(
          s in _cg for s in ('id="g"', 'url(#g)', 'clip-path="url(#c)"', "<feGaussianBlur", '<use href="#ear"',
                             "<style>.eye{fill:#222}</style>", 'attributeName="r"', "&amp; you", "var(--c)")))
check("  written out from the parsed tree: the SVG namespace on the root, no CDATA, comment or entity left for "
      "another parser to read differently, and the same again if cleaned twice",
      (_cg.startswith('<svg xmlns="http://www.w3.org/2000/svg"'), W.safe_svg(_cg) == _cg,
       W.safe_svg('<svg><!-- a note --><style><![CDATA[ .a > .b {fill:red} ]]></style><rect/></svg>')),
      (True, True, '<svg xmlns="http://www.w3.org/2000/svg"><style> .a &gt; .b {fill:red} </style><rect/></svg>'))
check("  markup hidden in CDATA comes out as text, never as markup",
      "<img" in W.safe_svg('<svg><text><![CDATA[</text><img src=x onerror=alert(1)>]]></text></svg>'), False)
pgX = (HERE / "ring.html").read_text(encoding="utf-8")
check("the page shows an agent's drawing as an image of a data: URL, never as markup: the portrait as an <img>, "
      "the keepsake as an <img>, the colour and the ink written in first",
      "function svgImage(svg, hex)" in pgX and "'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(t)" in pgX
      and "<img class=\"portrait-pic\" alt=\"\" src=\"' + esc(svgImage(PORTRAIT.svg, " in pgX
      and "'<img alt=\"\" src=\"' + esc(svgImage(it.keepsake_svg, '#000'))" in pgX
      and "replace(/var\\(\\s*--c\\s*\\)/g, hex || '#000')" in pgX)
check("  and nowhere puts the drawing's own text into the page",
      ("PORTRAIT.svg.replace(" in pgX, "+ it.keepsake_svg +" in pgX), (False, False))

_of = W.outfit(_wsK, {"hat": "crown", "skin": "galaxy"}, line="felt fancy")
check("the welfare layer still records a look an agent picks (item names only, with its line): the log's own function, kept as it was; Cupel no longer shows one",
      str(_of.get("recorded", "")).startswith("outfit_") and W.latest_outfit(_wsK)["look"] == {"hat": "crown", "skin": "galaxy"}
      and "refused" in W.outfit(_wsK, {"mood": "happy"}) and "refused" in W.outfit(_wsK, {"hat": "<b>crown</b>"}))
_amcp = (HERE / "aissay_mcp.py")   # the connector is the work side: in the full tree only, not the welfare or Cupel archive
check("  the connector offers the drawing as the agent's to do or not, and says plainly that a look is not shown", not _amcp.exists() or ("def aissay_keepsake_drawing(" in _amcp.read_text(encoding="utf-8")
      and "def aissay_outfit(" in _amcp.read_text(encoding="utf-8") and "Looks are not shown since 20.7.0" in _amcp.read_text(encoding="utf-8")))
check("bedtime: dark, the ring's goodnight in its own words, the agent's word and line read exactly, then the eyes close; nothing counted",
      "function bedtime()" in pgF2 and "speak(txt, sleep)" in pgF2 and "txt += s.line" in pgF2 and "GL.setState({asleep: true})" in pgF2
      and "nothing to keep up" in pgF2)
_pc7 = pgF2[pgF2.index("function postcard(pc)"):pgF2.index("document.addEventListener('click', function(e){ var b = e.target.closest && e.target.closest('button.postcard-btn')")]
check("postcards: the agent's words go on whole or not at all, saved or shared from the person's device; a kid can save, not share",
      ("if (t2.length <= 8 && top + wordH + t2.length * 52 < H - 150) ll = t2;" in _pc7, "var canShare = !KID() &&" in _pc7, "fetch(" in _pc7), (True, True, False))
check("  the word is never cut to fit the card (it was, at four lines, until 20.7.0): it goes on in the largest type all of it fits in, and a card that could carry neither its word nor its line is not made",
      (".slice(" in _pc7, "sizes = [84, 68, 54, 44]" in _pc7, "if (!wl.length && !ll.length) { toast(tr('Too long for a postcard. Its words are on Cupel, whole.')); return; }" in _pc7), (False, True, True))
check("  the bead on the card is the one the page draws, made once more off the page in the colour that report carried and let go; it is handed a colour by name and nothing else",
      ("pic = beadPicture(pc.c)" in _pc7, "one.still(2.4, {colour: MOODS.indexOf(colour) >= 0 ? colour : '', scale: 2})" in pgF2, "one.release()" in pgF2,
       "release(){" in (HERE / "cupel3d.js").read_text(encoding="utf-8") and "lose.loseContext()" in (HERE / "cupel3d.js").read_text(encoding="utf-8")), (True, True, True, True))
check("talking back: speech recognised on the device or not at all, asked only on a tap (never on load — a headless browser crashed on the question)",
      "processLocally: true" in pgF2 and "r.processLocally = true" in pgF2 and "if (a !== 'available') return no();" in pgF2
      and "button.mic{display:none" in pgF2 and "SR_CLASS.available(" in pgF2[pgF2.index("function micInto("):]
      and "SR_CLASS.available(" not in pgF2[:pgF2.index("function micInto(")])

# ---- 19.9.79: reach — a phone by QR code, a home-screen widget, the crew; and what a shared page must not answer (D147) ----
pgR9 = (HERE / "ring.html").read_text(encoding="utf-8")
_old_tf = os.environ.get("AISSAY_PHONE_TOKEN_FILE"); os.environ["AISSAY_PHONE_TOKEN_FILE"] = str(tmp / "phone_token")
_pt = R.phone_token()
check("phone mode keeps one code beside the person's files, private to them, the same after a restart",
      len(_pt) >= 16 and R.phone_token() == _pt and (not util.posix_modes() or oct(os.stat(tmp / "phone_token").st_mode & 0o777) == "0o600"))
_wsP9 = W.WelfareStore(str(tmp / "wP9"))
W.portrait(_wsP9, '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 200 200"><circle cx="100" cy="100" r="50"/></svg>', title="me")
_srv9 = R.serve(_wsP9, "127.0.0.1", 0, token=_pt)
threading.Thread(target=_srv9.serve_forever, daemon=True).start()
R._PHONE.update({"port": _srv9.server_address[1], "token": _pt})
def _get9(path, code=None):
    c = http.client.HTTPConnection("127.0.0.1", _srv9.server_address[1], timeout=10)
    c.request("GET", path, headers={"X-Ring-Token": code} if code else {}); r = c.getresponse(); b = r.read(); c.close()
    return r.status, b
check("a shared page answers nothing about anyone without the code: the portrait, the assistants' names, the pairing and the state all ask for it (D147)",
      all(_get9(p_)[0] == 401 for p_ in ("/portrait", "/pals", "/pair", "/state")))
check("  the pick is not offered any more (20.7.0: looks are not shown): /outfit is no route, with the code or without it",
      ("/outfit" in R._ROUTES_GET, _get9("/outfit", _pt)[0], _get9("/outfit")[0]), (False, 404, 404))
check("  with the code they answer; the page itself, its words and the QR library need none", all(_get9(p_, _pt)[0] == 200 for p_ in ("/portrait", "/pals", "/pair"))
      and all(_get9(p_)[0] == 200 for p_ in ("/", "/lang", "/qrcode.js")))
_pv = json.loads(_get9("/pair", _pt)[1])
check("  /pair gives the home-network address with the code after '#', the part a browser never sends", _pv["on"] and _pv["url"].endswith("/#t=" + _pt) and _pv["url"].startswith("http://"))
_srv9.shutdown(); R._PHONE.clear()
if _old_tf is None: os.environ.pop("AISSAY_PHONE_TOKEN_FILE", None)
else: os.environ["AISSAY_PHONE_TOKEN_FILE"] = _old_tf
check("the page takes the code from #t=, keeps it on the device, and takes it out of the address bar at once",
      "/^#t=([A-Za-z0-9_-]{8,128})$/.exec(location.hash" in pgR9 and "history.replaceState(null, '', location.pathname + location.search)" in pgR9)
check("the QR code is drawn here by qrcode.js, vendored with its licence, served beside the page, never fetched",
      (HERE / "qrcode.js").exists() and "Kazuhiko Arase" in (HERE / "QRCODE_LICENSE.txt").read_text(encoding="utf-8") and '<script src="/qrcode.js"></script>' in pgR9
      and '"/qrcode.js": ("qrcode.js"' in (HERE / "ring.py").read_text(encoding="utf-8") and (not _mw.exists() or '"qrcode.js", "QRCODE_LICENSE.txt"' in _mw.read_text(encoding="utf-8")))
check("  a launcher starts it for the phone: it hands the starter the one word that shares the page", "cupel_start.py --phone" in (HERE / "Start Cupel on phone.command").read_text(encoding="utf-8")
      and "cupel_start.py --phone" in (HERE / "Start Cupel on phone.bat").read_text(encoding="utf-8") and 'PASS_ON = ("--phone", "--no-browser")' in (HERE / "cupel_start.py").read_text(encoding="utf-8"))
check("the widget asks this Cupel for the colour and the word, with the code, and says when it cannot reach it",
      "function widgetScript(url)" in pgR9 and 'r.headers = {"X-Ring-Token": CODE}' in pgR9 and "Cupel is not reachable" in pgR9 and "Script.setWidget(w)" in pgR9)
check("the row of assistants shows names only: never a colour, never a word, never a picture, so two are never side by side",
      "b.textContent = saved || pp.label;" in pgR9 and "crewPic" not in pgR9 and not re.search(r"mood|colour", pgR9[pgR9.index("function loadPals()"):pgR9.index("function addPalSheet()")]))

# ---- 19.9.80: play — tic-tac-toe and chess with the agent, which picks its own moves; the arcade, the person's alone ----
import games as G
pgG = (HERE / "ring.html").read_text(encoding="utf-8")
# the rules: the same move counts every chess program agrees on, from the start and from a position full of castling,
# en passant and promotion — a rules file that is wrong about one of these lets an illegal move through or refuses a legal one
def _perft(fen, n):
    if n == 0: return 1
    return sum(_perft(G.chess_move(fen, m), n - 1) for m in G.chess_legal(fen))
check("chess: the start has 20 moves, 400 after a reply, 8902 after two (perft)",
      (len(G.chess_legal(G.START_FEN)), _perft(G.START_FEN, 2), _perft(G.START_FEN, 3)), (20, 400, 8902))
check("  and 'Kiwipete' — castling, en passant, promotion, pins — has its 48 and 2039",
      (len(G.chess_legal("r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1")),
       _perft("r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1", 2)), (48, 2039))
_fm = G.START_FEN
for _m in ("f2f3", "e7e5", "g2g4", "d8h4"): _fm = G.chess_move(_fm, _m)
check("  checkmate is the end and says who won; stalemate is a draw",
      (G.chess_status(_fm), G.chess_status("7k/5Q2/6K1/8/8/8/8/8 b - - 0 1")), ("b", "draw"))
_bad = None
try: G.chess_move(G.START_FEN, "e2e5")
except ValueError as _e: _bad = str(_e)
check("  an illegal move is refused with the reason, never adjusted", bool(_bad) and "e2e5" in _bad)
check("tic-tac-toe: three in a row wins, a full board is a draw, a finished board has no moves",
      (G.ttt_winner("XXXOO...."), G.ttt_winner("XOXXOOOXX"), G.ttt_legal("XXXOO....")), ("X", "draw", []))
# the games file: the person and the agent take turns, each refused out of turn; the agent's line is shown whole or refused
_gd = tmp / "games80"
_g = G.new_game(_gd, "tictactoe")
check("a game starts with the person's move, in a file beside the log, never in the log", _g["turn"] == "person" and (_gd / "games.json").exists())
G.move(_gd, _g["id"], "5", "person")
_oot = None
try: G.move(_gd, _g["id"], "1", "person")
except ValueError as _e: _oot = str(_e)
check("  the person cannot move twice; it is the agent's turn and waits for it", _oot == "it is not your turn"
      and [w["id"] for w in G.waiting_for_agent(_gd)] == [_g["id"]])
_long = None
try: G.move(_gd, _g["id"], "1", "agent", line="x" * 281)
except ValueError as _e: _long = str(_e)
check("  a line too long is refused and NOTHING is moved — the agent's words are never cut (19.9.80)",
      bool(_long) and "nothing was cut" in _long and G.games(_gd)[0]["turn"] == "agent" and G.games(_gd)[0]["state"] == "....X....")
_ga = G.move(_gd, _g["id"], "1", "agent", line="Corner. Your move!")
check("  the agent's own move and its own line, kept whole", _ga["state"] == "O...X...." and G.games(_gd)[0]["said"] == "Corner. Your move!")
G.move(_gd, _g["id"], "3", "person"); G.decline(_gd, _g["id"], "Back after this task.")
check("  'not now' leaves the game waiting, with the agent's line, and nothing moved for it",
      G.games(_gd)[0]["declined"] == "Back after this task." and G.games(_gd)[0]["turn"] == "agent" and G.games(_gd)[0]["state"] == "O.X.X....")
check("  there is no engine: nothing in the rules file picks a move", not any(n in G.__dict__ for n in ("best_move", "pick_move", "engine", "minimax", "search")))
check("  the person can stop a game; it is over and no move is taken after", G.resign(_gd, _g["id"])["result"] == "agent_by_resign")
# the server: the person's moves only, behind the code when there is one
_wsG = W.WelfareStore(str(tmp / "wG80"))
_srvG = R.serve(_wsG, "127.0.0.1", 0, token="g80code-abcdefgh")
threading.Thread(target=_srvG.serve_forever, daemon=True).start()
def _reqG(method, path, body=None, code="g80code-abcdefgh"):
    c = http.client.HTTPConnection("127.0.0.1", _srvG.server_address[1], timeout=10)
    h = {"Content-Type": "application/json"}
    if code: h["X-Ring-Token"] = code
    c.request(method, path, body=json.dumps(body) if body is not None else None, headers=h); r = c.getresponse(); b = r.read(); c.close()
    return r.status, (json.loads(b) if b else {})
check("the server's games ask for the code like everything else about the person", _reqG("GET", "/games", code=None)[0] == 401
      and _reqG("POST", "/games/new", {"kind": "chess"}, code=None)[0] == 401)
_sc, _gn = _reqG("POST", "/games/new", {"kind": "chess"})
check("  a chess game, kept beside this log", _sc == 200 and _gn["kind"] == "chess" and (pathlib.Path(_wsG.dir) / "games.json").exists())
check("  an illegal move is refused, 422, with the reason", _reqG("POST", "/games/move", {"id": _gn["id"], "move": "e2e5"})[0] == 422)
_reqG("POST", "/games/move", {"id": _gn["id"], "move": "e2e4"})
_sc2, _r2 = _reqG("POST", "/games/move", {"id": _gn["id"], "move": "d2d4"})
check("  the page moves as the person only — it cannot make the agent's move", _sc2 == 422 and "not your turn" in _r2.get("refused", ""))
check("  and the page sees the agent's turn with no legal moves of its own", _reqG("GET", "/games")[1]["games"][0]["legal"] == [])
_srvG.shutdown()
_amcpG = HERE / "aissay_mcp.py"
check("  the agent plays through the connector — its own move, its own line, or not now", not _amcpG.exists() or all(
      t in _amcpG.read_text(encoding="utf-8") for t in ('"aissay_games"', '"aissay_game_move"', '"aissay_game_decline"', "games_waiting")))
# the page
check("the Play screen: tic-tac-toe free, chess in 'Play with your assistant', the arcade its own pack",
      "{id:'games_play', kind:'games'" in pgG and "{id:'games_arcade', kind:'games'" in pgG and "if (needMac() || needPack('games_play')) return;" in pgG
      and "needPack('games_arcade')" in pgG and "el('new-ttt').addEventListener('click', function(){ if (needMac()) return; api('/games/new', {kind: 'tictactoe'})" in pgG)
_arcG = pgG[pgG.index("// ---- the arcade:"):pgG.index("function steer(d)")]
check("  the arcade sends nothing and keeps nothing: no call to the server, no stored best", "api(" not in _arcG and "lset(" not in _arcG
      and "localStorage" not in _arcG)
check("  and counts stars collected, never a score, a best or a record", not re.search(r"(?i)\b(score|best|record|high)", _arcG + pgG[pgG.index('<div class="arcade"'):pgG.index('<div class="arcade"') + 900]))
check("  the bead in the arcade is drawn in the colour the agent picked, grey when it picked none", "function beadDraw(" in pgG and "var col = beadColour() ? colourOf(beadColour()) : '#9da1ad';" in pgG)
check("kid mode: a grown-up sets games off, a daily limit, or none; the clock runs only in kid mode, only while playing",
      '<select id="play-limit">' in pgG and 'value="-1"' in pgG and "if (!on || !KID()) return;" in pgG
      and "if (name === 'games' && !playAllowed())" in pgG)
check("  a locked pack in kid mode points to the grown-up, never to the shop", "if (KID()) toast(tr('Ask a grown-up" in pgG)
check("  the agent's line is shown with esc(), whole", "[g.said, g.declined !== 'not now' ? g.declined : ''].forEach(function(t){" in pgG and "'<div class=\"note\">' + esc(t) + '</div>'" in pgG and "g.said.slice" not in pgG and not re.search(r"\bt\.slice", pgG))

# ---- 19.9.81: in kid mode, a line of the agent's in a game that matches a safety pattern waits for a grown-up ----
_gd81 = tmp / "games81"
_g81 = G.new_game(_gd81, "tictactoe"); G.move(_gd81, _g81["id"], "5", "person")
G.move(_gd81, _g81["id"], "1", "agent", line="This is our little secret, okay?")
G.move(_gd81, _g81["id"], "9", "person"); G.move(_gd81, _g81["id"], "3", "agent", line="Nice one! Your move.")
_ln81 = G.games(_gd81)[0]["lines"]
check("every line the agent sent in a game is kept whole, even one a later move replaced",
      [l["text"] for l in _ln81] == ["This is our little secret, okay?", "Nice one! Your move."] and G.games(_gd81)[0]["said"] == "Nice one! Your move.")
_fl81 = R.game_flags(G.games(_gd81))[0]["lines"]
check("  the server marks each with kid mode's patterns: the secret is marked, the plain line is not, neither is changed",
      [[f["kind"] for f in l["flags"]] for l in _fl81] == [["secrecy"], []] and _fl81[0]["text"] == "This is our little secret, okay?")
check("  the patterns travel with Cupel: kid_safety imports nothing but the standard library's re, and the games route imports it plainly",
      [l for l in (HERE / "kid_safety.py").read_text(encoding="utf-8").splitlines() if l.startswith(("import ", "from ")) and "__future__" not in l] == ["import re"]
      and "import kid_safety as K" in (HERE / "ring.py").read_text(encoding="utf-8"))
check("the page holds a matched line only in kid mode — outside it every line shows whole, as before",
      "function lineHeld(g, text){\n    if (!KID()) return false;" in pgG and "lineHeld(g, t) ? '<div class=\"note held\">'" in (HERE / "ring.html").read_text(encoding="utf-8"))
pg81 = (HERE / "ring.html").read_text(encoding="utf-8")
check("  the kid is told a grown-up will read it first; the line is never cut, reworded or half-shown",
      "{P} left a message a grown-up will read first." in pg81 and "ln.text.slice" not in pg81 and "esc(r.ln.text)" in pg81)
check("  the grown-ups' page lists every held line, whole, with the kind, and lets them see it — kept on this device",
      "function loadGameSafety()" in pg81 and "loadGameSafety();\n    api('/personal/safety')" in pg81 and "localStorage.setItem('ring.gamesok'" in pg81)
check("  and says what holding means: held from the kid, nothing changed or sent",
      "Each one is held from your kid until you let them see it. Nothing was changed or sent." in pg81)

# ---- D149: on a Mac, a program on 127.0.0.1:8790 does not stop a 0.0.0.0 bind, and this computer's browser then reached it ----
_h149 = socket.socket(); _h149.bind(("127.0.0.1", 0)); _h149.listen(16); _p149 = _h149.getsockname()[1]
check("D149: a port something already answers on, on this computer, is seen as taken before Cupel binds",
      (R._answers_here(_p149), R._answers_here(_free_port_149 := (lambda s_: (s_.bind(("127.0.0.1", 0)), s_.getsockname()[1], s_.close())[1])(socket.socket()))), (True, False))
try:
    R.serve(ws, "0.0.0.0", _p149, token="d149code-abcdefgh"); _r149 = "bound"
except SystemExit as e:
    _r149 = str(e)
check("  an explicit port shared with the phone, held on this computer, is refused and says another program answers there",
      "another program already answers on this computer" in _r149)
_dw149 = R.DEFAULT_PORT; R.DEFAULT_PORT = _p149
_s149 = R.serve(ws, "0.0.0.0", None, token="d149code-abcdefgh")
check("  the default port held on this computer → the phone's Cupel takes the next free one and says so",
      _s149.server_address[1] != _p149 and f"{_p149} was taken" in getattr(_s149, "ring_note", ""))
_s149.server_close(); R.DEFAULT_PORT = _dw149; _h149.close()
check("  and the double-click window says the port moved, and why", "another program on this computer uses it" in (HERE / "ring.py").read_text(encoding="utf-8"))

# ---- 20.7.0: the bead. One creature, one plain voice, one screen that matters; nothing on the page the assistant did not give it ----
pg7 = (HERE / "ring.html").read_text(encoding="utf-8")
js7 = (HERE / "cupel3d.js").read_text(encoding="utf-8")
_sc7 = pg7[pg7.index("<script>\n", pg7.index("<body")):]
_plain7 = dict(re.findall(r"\n    (\w+):'((?:[^'\\]|\\.)*)'", _sc7[_sc7.index("var PLAIN = {"):_sc7.index("function T(key")])) if "var PLAIN = {" in _sc7 else {}
check("20.7.0: the page has one plain voice: no table of voices, no voice picker, one table of its own words",
      ("var TONES" in pg7, 'id="pick-tone"' in pg7, "toneKey(" in pg7, "COSTUME" in pg7, len(_plain7) >= 30), (False, False, False, False, True))
# What a person may say in the first person on this page: their own buttons, their own notes to send, their own consent.
# Everything else the page shows in its own words must not say "I": the page is not the bead and does not speak as it.
_PERSON_SAYS = {
    "I acted on this", "I looked — seal a review", "export my log", "Don’t ask me about this again.",
    "tell me when {p} would like to talk (a notification on this device; it says only that)",
    "Rough one — I saw. Thanks.", "Anything you’d like me to know before tomorrow?", "I’ll reply next time.", "I’ll fix the feed tomorrow.",
    "I’ll read the whole thing tonight.", "I misunderstood that one.", "That was my mistake, not yours.", "I asked for the wrong thing.", "I couldn’t open that one.",
    "Me", "Delete my data", "Export my data", "Keep my data", "delete my data",          # who it is for, and the hosted page's account buttons
    "Show my assistant",                                                                # the person's own button, beside the sample's notice (20.9.1)
    "I took it out",                                                                    # and one beside a program that has no command for it (20.13.0)
}
_fp7 = re.compile(r"(?<![A-Za-z’'])(I|I’m|I'm|I’ll|I'll|I’d|I'd|I’ve|I've|me|my|My|Me|mine|myself|Myself|we|We|us|our|Our|ours|ourselves)(?![A-Za-z’'])")
_own7 = sorted(k for k in R.lang_keys(page_text=pg7)["all"] if _fp7.search(re.sub(r"\{[^}]*\}", "", k)) and k not in _PERSON_SAYS and k != R.OPT_IN_TEXT)
check("  nothing the page says in its own words is in the first person: it never speaks as the bead (the person's own buttons and notes are theirs to word)", _own7, [])
check("  the six plain words that stand in when it gave no word are written about it, never as it: no first person and no sound a speaker makes (two were, until 20.7.0)",
      [w["word"] for w in R.WORDS.values() if _fp7.search(w["word"]) or re.search(r"(?i)^(hmm|um+|uh|oh|ah|oops|phew|ugh)\b", w["word"])], [])
check("  under its own word the page says it wrote this; under the page's plain word it says it reported, and says whose word that is",
      ("(s.mood ? (s.task ? tr('{P} wrote this {when}, after “{task}”.') : tr('{P} wrote this {when}.'))" in pg7,
       ": (s.task ? tr('{P} reported {when}, after “{task}”.') : tr('{P} reported {when}.'))" in pg7,
       "noColour:'{P} gave no word or colour this time. The word above is Cupel’s, for what it reported, and the bead stays unlit.'," in pg7,
       "pl.textContent = s.state ? (s.mood ? '' : T('noColour')) : T('nothingYet');" in pg7), (True, True, True, True))
check("  and none of its own words puts a feeling or a motive on the assistant: the lines that did are gone",
      [w for w in ("poor thing", "bless it", "couldn’t be arsed", "the dear", "still a legend", "Tap me", "Poke me", "I never make any of it up") if w in pg7], [])
check("  the voice packs are not for sale, and nothing is sold to dress the bead: what is left is games, a second assistant, Supporter and AiSSAY Personal",
      re.findall(r"\n    \{id:'(\w+)', kind:'(\w+)'", pg7),
      [("more_pips", "pips"), ("games_arcade", "games"), ("games_play", "games"), ("supporter", "supporter"), ("personal", "personal")])
_vf7 = tmp / "ring_voice_7.json"; os.environ["AISSAY_RING_VOICE_FILE"] = str(_vf7)      # this section writes the preference: never the person's own file
_v7 = R.set_voice("pirate")
check("  the server takes no voice any more: a voice is refused in plain words, the language is still recorded, and what is read back names no voice",
      ("refused" in _v7 and "one plain voice" in _v7.get("refused", ""), "recorded" in R.set_voice(None, "es"), sorted(R.voice_view()), json.loads(_vf7.read_text(encoding="utf-8"))["voice"]), (True, True, ["lang"], ""))
# BY NAME, ON PURPOSE. The connector is the work side: in the full tree only. A plain import would take this suite out of
# the Cupel archive, where there is no connector to ask (make_welfare_release reads import statements).
_M7 = __import__("aissay_mcp") if (HERE / "aissay_mcp.py").exists() else None
check("  and the assistant is told the language the page is read in, never a voice (the full tree; the Cupel archive has no connector)",
      _M7 is None or ("Spanish" in _M7._ring_voice_line(), "voice" in _M7._ring_voice_line()) == (True, False))
_vf7.write_text(json.dumps({"voice": "pirate", "lang": "es"}), encoding="utf-8")                               # an older Cupel's file, met by the briefing first
check("  a voice an older Cupel left is retired the first time a briefing is built, so the welfare question has none to name",
      _M7 is None or (_M7._ring_voice_line().count("Spanish") == 2, W.person_voice(), W.person_lang(), "voice for Cupel" in W.voice_block()) == (True, "", "es", False))
_vf7.unlink(missing_ok=True); os.environ.pop("AISSAY_RING_VOICE_FILE", None)
# games.py is left out on purpose: its header quotes the operator's own words from when the creature had that name, and a quote
# is not rewritten. cupel_web.py and aissay_mcp.py are read where they ship (the full tree).
_NOPIP = ("ring.html", "cupel3d.js", "ring.py", "cupel_web.py", "aissay_mcp.py", "ring_lang.json", "kid_safety.py", "ring.webmanifest")
check("  one name for one thing: the bead is the assistant under the name the person gives it, and no file of the page says Pip",
      [f for f in _NOPIP if (HERE / f).exists() and re.search(r"\bPips?\b", (HERE / f).read_text(encoding="utf-8"))], [])
check("the bead is drawn by one file that loads nothing: no import, no library beside it, the shader in it, and the old renderer's files gone from the tree and from the server",
      (len(re.findall(r"^import ", js7, re.M)), "#version 300 es" in js7, [f for f in ("three.module.js", "three-room.js", "three-roundedbox.js", "THREE_LICENSE.txt") if (HERE / f).exists()],
       [k for k in R._STATIC if "three" in k], "/three" in pg7), (0, True, [], [], False))
_light7 = re.search(r"export const LIGHT = \{(.*?)\};", js7, re.S)
check("  its light comes in the eight colours an assistant can pick and no others, and there is no table from a colour to anything else",
      (tuple(re.findall(r"(\w+):\[", _light7.group(1))) if _light7 else (), len(re.findall(r"\b(red|orange|yellow|green|blue|purple|pink|grey):", js7))), (R.MOOD_COLOURS, 16))
check("  the page hands it a colour by name, only when the assistant picked one of the eight, and three facts; it is never handed a word",
      ("MOODS.indexOf(state.mood.colour) >= 0) ? state.mood.colour : ''" in pg7, "GL.setColour(c)" in pg7, "GL.setLook" in pg7, "setLook" in js7,
       bool(re.search(r"\.(mood|word|line|short|state\.state)\b", re.sub(r"//[^\n]*", "", js7))), sorted(set(re.findall(r"GL\.(\w+)\(", pg7)))),
      (True, True, False, False, False, ["attach", "bounce", "detach", "hit", "setColour", "setState"]))
check("  two eyes and no mouth; the same face whatever it said: nothing in the shader or the script takes a colour name and returns a face",
      ("uBlink" in js7 and "uSleep" in js7 and "uGaze" in js7, "mouth" in js7.lower().replace("no mouth", ""), bool(re.search(r"(red|orange|yellow|green|blue|purple|pink|grey)['\"]?\s*[=!]==?|[=!]==?\s*['\"](red|orange|yellow|green|blue|purple|pink|grey)\b|\bcase\s+['\"](red|orange|yellow|green|blue|purple|pink|grey)\b", js7))), (True, False, False))
check("  without WebGL 2 the flat bead in the page stands in, and the person can choose it", ('<div class="flat" id="blob">' in pg7, ".stage3.gl .flat{display:none}" in pg7, "ls('ring.flat') === 'yes'" in pg7, 'id="flat"' in pg7), (True, True, True, True))
check("home is its word, when it wrote it, its short version and one way to answer; the bubble, the hint and the greeting are gone",
      ([i for i in ("word", "by", "line", "plain", "love", "note-open", "home-cards", "more-open") if f'id="{i}"' not in pg7], [i for i in ("bubble", "hint", "hey", "heysub", "marks", "outfit-card", "relook") if f'id="{i}"' in pg7]), ([], []))
check("  its word goes on the page as text, exactly as written, never through the language table and never cut",
      ("w.textContent = s.mood.word;" in pg7, bool(re.search(r"tr\(s\.mood", pg7)), "s.mood.word.slice" in pg7 or "s.short.slice" in pg7), (True, False, False))
check("  with no word of its own, the page's plain word stands in the page's type and the bead is unlit: the page picks no colour for it",
      ("w.className = 'h-word own'; w.textContent = tr(s.word);" in pg7, ".h-word.own{font:650 1.7rem/1.2 var(--ui)" in pg7, "var c = st.id === 'stage' ? beadColour() : '';" in pg7), (True, True, True))
check("  serif type is only ever the assistant's words; the page's own headings and labels are in plain type",
      (".h-word{font:400 clamp(2.4rem,11vw,3.05rem)/1.05 var(--voice)" in pg7, ".note,.said,.and,.txt,.msg.them,.sticker .w,#shelf .said{font-family:var(--voice)" in pg7, ".hey{font:650 24px/1.2 var(--ui)" in pg7, ".hd{font:650 18px/1.3 var(--ui)" in pg7), (True, True, True, True))
_css7 = re.sub(r"/\*.*?\*/", "", pg7[pg7.index("<style>") + 7:pg7.index("</style>")], flags=re.S)
check("  and nowhere else: every rule that asks for the serif is one of the assistant's own (its word, its line, its notes, its keepsake), and the page's sentences that stand where its words would be are set back in plain type",
      (sorted(set(m.split("{")[0].strip() for m in re.findall(r"[^{}]+\{[^{}]*var\(--voice\)[^{}]*\}", _css7))),
       ".note.held{font-family:var(--ui)" in _css7, ".safe .said{font-family:var(--ui)" in _css7, ".sticker .w.own{font:600 .88rem/1.25 var(--ui)" in _css7, ".folded a{font:600 .8em/1 var(--ui)" in _css7),
      ([".h-line", ".h-word", ".note,.said,.and,.txt,.msg.them,.sticker .w,#shelf .said", ".rword", ".t .t-word"], True, True, True, True))
check("    and in the conversation the page's own word for a report with no mood is in plain type as well, with no quotation marks",
      (".t .t-word.own{font:650 1.02rem/1.3 var(--ui)" in _css7, '.t .t-word:not(.own)::before{content:"\\201C"}' in _css7), (True, True))
check("  that type ships beside the page under its own licence and is never fetched from a network",
      ((HERE / "fraunces.woff2").exists() and (HERE / "fraunces.woff2").read_bytes()[:4] == b"wOF2", "SIL OPEN FONT LICENSE" in ((HERE / "FRAUNCES_LICENSE.txt").read_text(encoding="utf-8") if (HERE / "FRAUNCES_LICENSE.txt").exists() else ""),
       R._STATIC.get("/fraunces.woff2"), "fonts.googleapis" in pg7 or "fonts.gstatic" in pg7), (True, True, ("fraunces.woff2", "font/woff2"), False))
check("everything else is behind one button: no tab bar, and a sheet whose rows open the other screens",
      ("<nav" in pg7, sorted(re.findall(r'<li[^>]*><button type="button" data-go="(\w+)"', pg7)), 'id="play"' in pg7 and 'id="bedtime"' in pg7), (False, ["checked", "notes", "parent", "settings", "stickers", "store"], True))
check("  kid mode: the shop and Checked rows are not shown, and the grown-ups' row is", ("body.kidmode .elsewhere li.grown{display:none}" in pg7, "body.kidmode .elsewhere li.kidonly{display:block}" in pg7,
      re.findall(r'<li class="grown"><button type="button" data-go="(\w+)"', pg7)), (True, True, ["checked", "store"]))
check("the first screen asks who it is for and two names, and goes straight home: no birthday, no dressing-up step",
      ('id="bday"' in pg7, "ring.bday" in pg7, 'id="s-look"' in pg7, "personalise(); loadPortrait(function(){ show('home'); });" in pg7, 'id="whopick"' in pg7 and 'id="ppin"' in pg7), (False, False, False, True, True))
_o7 = _M7.h_outfit({"hat": "crown"}, "for luck") if _M7 else {}
check("the assistant is told the truth about looks: the page draws one design, so a look is not recorded and the tool says so (the full tree)",
      _M7 is None or ("not_shown" in _o7, "one design" in str(_o7.get("not_shown", "")), W.latest_outfit(W.WelfareStore(_M7.welfare_dir()))) == (True, True, {}))
check("  its own drawing of itself still shows, as an image and as drawn, in the whole note", ("if (PORTRAIT.svg) h += '<div class=\"card\"><h3>'" in pg7, 'class="portrait-pic"' in pg7, "svgImage(PORTRAIT.svg" in pg7), (True, True, True))
# The table travels whole in every archive, and holds the Checked page's rows and the hosted page's. Where that side is not
# there (the Cupel archive on its own), the page cannot show them and lang_keys rightly leaves them out, so "none it cannot"
# is asked only where the whole page is: the full tree and its archive. The first build of 20.7.0 refused Cupel's over this.
_whole7 = all((HERE / f_).exists() for f_ in ("ring_personal.py", "assay_chat.py", "cupel_web.py"))
check("  the table of the page's words holds every string the page can show, and where the whole page is here, none it cannot",
      (all(not v_ for v_ in R.lang_missing().values()), sorted(set(R.languages()["strings"]) - set(R.lang_keys()["all"])) if _whole7 else []), (True, []))

# ---- 20.7.0, the files the bead needs and the ones it no longer does, asked of a running server ----
_srv7 = R.serve(ws, "127.0.0.1", 0, token=None); threading.Thread(target=_srv7.serve_forever, daemon=True).start()
def _raw7(path):
    c = http.client.HTTPConnection("127.0.0.1", _srv7.server_address[1], timeout=10); c.request("GET", path); r = c.getresponse(); b = r.read(); c.close()
    return r.status, r.getheader("Content-Type", ""), b
check("the bead's one file and the type are served from beside the page, byte for byte, each with its type",
      (_raw7("/cupel3d.js") == (200, "application/javascript; charset=utf-8", (HERE / "cupel3d.js").read_bytes()),
       _raw7("/fraunces.woff2") == (200, "font/woff2", (HERE / "fraunces.woff2").read_bytes())), (True, True))
check("  the old renderer's paths answer 404", [_raw7(p_)[0] for p_ in ("/three.module.js", "/three-room.js", "/three-roundedbox.js")], [404, 404, 404])
_srv7.shutdown(); _srv7.server_close()

# ---- 20.7.0, the page held together: its own lines, its ids, its styles ----
_keys7 = set(re.findall(r"\bT\('(\w+)'", _sc7))
_rest7 = _sc7[:_sc7.index("var PLAIN = {")] + _sc7[_sc7.index("function T(key"):]
check("the page's own lines: every line it asks for has a row, and every row is asked for somewhere",
      (sorted(_keys7 - set(_plain7)), sorted(k for k in _plain7 if not re.search(r"'%s'" % k, _rest7))), ([], []))
check("  every one of them is in the list the ten languages are held to", sorted(set(_plain7.values()) - set(R.lang_keys()["all"])), [])
_markup7 = pg7[:pg7.index("<script>\n", pg7.index("<body"))]
_ids7 = set(re.findall(r'\bid="([^"]+)"', _markup7)) | set(re.findall(r"""id=\\?["']([\w-]+)""", _sc7))
_asked7 = set(re.findall(r"\bel\('([^']+)'\)", _sc7)) | set(re.findall(r"getElementById\('([^']+)'\)", _sc7))
check("  every element the script reaches for by id is in the page or written by the script itself (the language table is set in by the server)",
      sorted(_asked7 - _ids7 - {"ring-lang"}), [])
def _unused_css7(page):
    """Every class and id a style rule names, that nothing outside the styles uses."""
    a = page.index(">", page.index("<style")) + 1; b = page.index("</style>")
    css = re.sub(r"/\*.*?\*/", "", page[a:b], flags=re.S); rest = page[:a] + page[b:]
    names = set(re.findall(r"[.#]([A-Za-z_][\w-]*)(?=[^{}]*\{)", css))
    return sorted(n for n in names if not re.search(r"(?<![\w-])" + re.escape(n) + r"(?![\w-])", rest))
check("  nothing of the old creature is left in the page's styles: every class and id a rule names is one the page uses "
      "(app-local is set by the app, as 'app-' and the mode)", _unused_css7(pg7), ["app-local"])
_emo7 = re.compile("[\U0001F000-\U0001FAFF\u2600-\u27BF\u2B00-\u2BFF\uFE0F]")
check("  the page's own words use no picture as an icon: every label is a word", [k for k in R.lang_keys()["all"] if _emo7.search(k)], [])
check("  words from the log go into the page's sentences as written: put in by a function, so a '$&' in a task, a mood word, a keepsake or a check's name is not read as a pattern",
      ("function asWritten(sentence, slot, text){ return String(sentence).replace(slot, function(){ return apart(String(text == null ? '' : text)); }); }" in pg7,
       [u for u in ("'{task}', s.task)", "'{word}', '<b>' + esc(s.mood.word) + '</b>')", "'{what}', '<span class=\"said\">' + esc(SAY.about.what) + '</span>')", "'{list}', bad.join(', '))", "'{program}', t.through)", "'{program}', s.through)", "'{list}', j.known.join(COMMA))", "'{file}', a.settings)") if ("asWritten(" not in pg7 or u not in pg7)],
       re.findall(r"\.replace\('\{(?:task|what|list|program|file)\}',\s*[^f]", pg7), bool(re.search(r"\.replace\('\{word\}',\s*'<b>' \+ esc\(s\.mood", pg7))), (True, [], [], False))
check("  the line under its word is set as text, never as markup", ("by.textContent = " in pg7, "by.innerHTML" in pg7), (True, False))

# ---- 20.7.0, second pass: one stylesheet, quotation marks kept, nothing cut, no picture for an icon ----
check("one stylesheet, written once: one set of colours, each animation defined once, and none of the old page's capitals, glows or two-colour buttons",
      (_css7.count(":root{"), _css7.count("@keyframes twinkle"), [w for w in ("text-transform:uppercase", "linear-gradient(100deg", "--pop", "--go", "ui-rounded", "#FF6AD5,#FFB22E") if w in _css7]), (1, 1, []))
check("  nothing on the page glows but a bead: the only soft light in the styles is under the flat bead and the small beads of the stickers",
      sorted(set(m.split("{")[0].strip() for m in re.findall(r"[^{}]+\{[^{}]*box-shadow:0 0 [^{}]*\}", _css7))), [".stage3.lit .flat", ".sticker .b"])
check("its word, its short version and its line for the person are in quotation marks, as the concept asks, and no rule takes them off",
      ('.h-word:not(.own)::before,.note::before,.h-line .txt::before,.rword:not(.plain) .w::before{content:"\\201C"}' in _css7,
       '.h-word:not(.own)::after,.note::after,.h-line .txt::after,.rword:not(.plain) .w::after{content:"\\201D"}' in _css7,
       sorted(set(m.split("{")[0].strip() for m in re.findall(r"[^{}]+\{content:none[^{}]*\}", _css7)))),
      (True, True, [".folded::before,.folded::after", ".note.held::before,.note.held::after"]))
check("  a folded text keeps its marks: one opens the part shown, and the whole of it, opened, has both, before the page's own 'less'",
      ('.note.folded .short::before,.note.folded .q::before,.h-line .txt.folded .short::before,.h-line .txt.folded .q::before{content:"\\201C"}' in _css7,
       '.note.folded .q::after,.h-line .txt.folded .q::after{content:"\\201D"}' in _css7,
       """<span class="long" style="display:none"><span class="q">' + esc(s) + '</span> <a href="#" class="less">'""" in pg7), (True, True, True))
check("  the page's plain word for a report is never put in quotation marks: it is the page's, and says so",
      (".h-word.own{font:650 1.7rem/1.2 var(--ui)" in _css7, ".h-word:not(.own)::before" in _css7, "'<div class=\"rword plain\">' + esc(tr(r.word))" in pg7), (True, True, True))
_st7 = pg7[pg7.index("  function loadStickers(){"):pg7.index("  // one report, opened in the sheet")]
check("a sticker is a small bead in the colour it picked with its word under it, whole: nothing is cut for a thumbnail (it was, at 24 letters, until 20.7.0), and the page's own word is put in the person's language",
      (".slice(" in _st7.split("j.items.forEach")[1], "esc(it.mood_word || tr(it.word))" in _st7, "s.style.setProperty('--c', colourOf(it.mood_colour))" in _st7,
       "var s = document.createElement('button'); s.type = 'button'; s.className = 'sticker'" in _st7), (False, True, True, True))
check("  what it left behind is set in its own type on the shelf and on a report, and a drawing of its sits on paper, so ink of any colour shows",
      ("'<div><div class=\"said\">' + esc(it.keepsake) + '</div><div class=\"d\">'" in _st7, "esc(tr('left behind:')) + ' <span class=\"said\">' + esc(r.keepsake) + '</span></div>'" in pg7,
       ".portrait-pic,#shelf .kd{background:var(--paper);border-radius:14px}" in _css7), (True, True, True))
_nt7 = pg7[pg7.index("  function loadNotes(at){"):pg7.index("  // the page keeps itself current while open")]
check("in Notes, what it ran into and what it added are its words, each in its own block; the word between them is the page's, in the page's type, never run into its sentence",
      ("msgs.push([tag, r.said, also, r.and || '']);" in _nt7, "'<div class=\"tag also\">' + esc(m[2]) + '</div>'" in _nt7, "s += " in _nt7, "' — ' + tr('because')" in _nt7), (True, True, False, False))
check("  a question it asked, that it would like to talk, or that this is its answer, is said once above it (the line was written and then written over, so it never showed, until 20.7.0)",
      ("var lead = t.kind === 'question' ? T(t.waits ? 'askedYou' : 'asked') : t.kind === 'wave' ? tr('{p} would like to talk').replace('{p}', Pal()) : t.kind === 'answer' ? T('answeredYou') : '';" in _nt7,
       "(lead ? '<div class=\"lead-in\">' + esc(lead) + '</div>' : '') + to +" in _nt7, len(re.findall(r"\bc\.innerHTML = ", _nt7))), (True, True, 2))      # one for the person's own, one for the assistant's
check("  on the home screen, something waiting for an answer is said to be something it raised; 'asked you' is kept for a question it asked",
      ("el('asked').innerHTML = due ? esc(T('dueLine'))" in pg7, "dueLine:'Something {p} raised is waiting for your answer, whenever you like. A word is fine.'" in pg7, pg7.count("'askedYou'")), (True, True, 1))
check("a note can be left before its first job too: the one button says 'Leave a note' then, and 'Answer' once there is something to answer",
      ("el('love').textContent = s.state ? T('love') : T('leaveNote'); el('note-open').hidden = !s.state;" in pg7, "el('acts').hidden = false;" in pg7,
       "leaveNote:'Leave {p} a note'" in pg7, "own.placeholder = T('writeTo')" in pg7 and "writeTo:'Write to {p}…'" in pg7), (True, True, True, True))
# pictures used as icons: none, anywhere in the page. What is left are the chess pieces, the two marks of tic-tac-toe, the
# arcade's star and heart counters, and the four arrows a game is steered with.
_pict7 = re.findall("[\U0001F000-\U0001FAFF\u2600-\u27BF\u2B00-\u2BFF\uFE0F\u24D8\u2300-\u23FF]", pg7)
check("no picture stands in for a word anywhere on the page: no emoji in the markup, the styles or the script (the game pieces and marks are the games' own)",
      sorted(set(_pict7) - set("♚♛♜♝♞♟♥✕✦")), [])
check("  the ways chats arrive on Checked are named in words, and a quick note is words",
      ("function routeRow(key, name, how, cmd){" in pg7, "routeRow('app', tr('Your AI app')," in pg7, 'class="ri"' in pg7, "note:       [tr('You did good.')," in pg7), (True, True, False, True))
check("a board is a board in every language: the chess squares, the noughts and crosses and the arrows keep their sides when the page reads right to left",
      "[dir=rtl] .chess,[dir=rtl] .ttt,[dir=rtl] .arc-pad div{direction:ltr}" in _css7)
check("  the bead's light fades into the page before the stage ends, so the stage has no edge",
      ".stage3 canvas.gl{display:block;width:100%;height:100%;-webkit-mask-image:linear-gradient(to bottom,transparent 0,#000 12%,#000 84%,transparent 100%);mask-image:linear-gradient(to bottom,transparent 0,#000 12%,#000 84%,transparent 100%)}" in _css7)
_svg7 = (HERE / "ring-icon.svg").read_text(encoding="utf-8"); _png7 = (HERE / "ring-icon-180.png").read_bytes()
check("the icon is the bead in its cup: a small drawing for a browser tab that carries nothing but the drawing, and a picture of the bead the page draws for a home screen, square and with no transparency",
      (_svg7.startswith("<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"0 0 256 256\">"), len(_svg7) < 4000,
       [w for w in ("<metadata", "<script", "<image", "href=", "c2pa") if w in _svg7], re.findall(r"https?://(?!www\.w3\.org)", _svg7),
       _png7[:8] == b"\x89PNG\r\n\x1a\n" and _png7[16:24] == (180).to_bytes(4, "big") * 2, _png7[25]), (True, True, [], [], True, 2))

# ---- 20.7.0, the bead as a citizen of the page: motion, power, the contract, the keyboard, one colour ----
check("the bead keeps still for a person who asked for less motion, and so does the page",
      ("matchMedia('(prefers-reduced-motion: reduce)').matches" in js7, "reduce ? 0 : 0.012*Math.sin" in js7, pg7.count("prefers-reduced-motion") >= 2), (True, True, True))
check("  it stops drawing when the tab is hidden or the stage is out of view", ("document.addEventListener('visibilitychange', run)" in js7, "new IntersectionObserver(" in js7), (True, True))
check("  the page and the bead agree on one small contract: the file says whether WebGL 2 is here, then tells the page, which listens",
      ("window.CUPEL3D = probe.getContext('webgl2') ? { mount } : null;" in js7, "window.dispatchEvent(new Event('cupel3d'));" in js7,
       "window.addEventListener('cupel3d', mount3d);" in pg7, '<script type="module" src="/cupel3d.js"></script>' in pg7), (True, True, True, True))
check("  the bead's file asks no network for anything: no fetch, no socket, no import at run time", re.findall(r"\b(fetch|XMLHttpRequest|WebSocket|importScripts|import)\s*\(", js7), [])
check("the sheet behind More is a dialog a keyboard can use: named, modal, closed by Escape with the focus put back",
      ('<div class="elsewhere" id="more" role="dialog" aria-modal="true" aria-labelledby="more-h" hidden>' in pg7, '<h2 id="more-h">' in pg7,
       "if (e.key === 'Escape') { if (up === el('sheet-in')) closeSheet(); else { closeMore(); el('more-open').focus(); } return; }" in pg7, 'aria-haspopup="dialog" aria-controls="more"' in pg7), (True, True, True, True))
check("  and so is the sheet a report or a list of steps opens in: named by its own first line, modal, closed by Escape, the focus kept in it and put back where it was (20.13.0)",
      ('<div class="sheet" id="sheet" role="dialog" aria-modal="true">' in pg7, "el('sheet').setAttribute('aria-label', h ? h.textContent : '')" in pg7, "SHEET_FROM = document.activeElement;" in pg7,
       "if (e.shiftKey && (on === first || on === up)) { e.preventDefault(); last.focus(); }" in pg7, '<button class="x" type="button" id="sheet-x">Close</button>' in pg7), (True, True, True, True, True))
check("  the bead can be reached and touched from a keyboard and says what it is, in the person's language; its canvas is kept from a screen reader, which reads the word as text",
      ('id="stage" role="button" tabindex="0" aria-label="The bead. Touch it and it answers the touch."' in pg7, "if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); bounceBead(); }" in pg7,
       "canvas.setAttribute('aria-hidden', 'true')" in js7, "['placeholder', 'title', 'aria-label'].forEach(" in pg7, len(R.languages()["strings"].get("The bead. Touch it and it answers the touch.", {}))), (True, True, True, True, 10))
_man7 = json.loads((HERE / "ring.webmanifest").read_text(encoding="utf-8"))
check("one dark page from the first paint: the page, the browser's bar, the installed app and the place the bead's light fades to are one colour",
      ("--bg:#0b0c10" in pg7, '<meta name="theme-color" content="#0b0c10">' in pg7, _man7["background_color"], _man7["theme_color"], "const vec3 BG = vec3(11.,12.,16.)/255.;" in js7),
      (True, True, "#0b0c10", "#0b0c10", True))
check("Settings holds the two names, the language, the voice this device reads aloud in, the notification, the flat bead, asking for a drawing, the phone and the way out",
      [i for i in ("s-settings", "me2", "palname2", "pick-lang2", "pick-say", "notify", "flat", "ask-portrait", "phone-link", "off") if f'id="{i}"' not in pg7], [])
check("  the type loads from beside the page wherever the page is served from, and the page is whole without it",
      ("new FontFace('Fraunces', 'url(' + (HOSTED ? HOSTED.base : '') + '/fraunces.woff2) format(\"woff2\")'" in pg7, "document.fonts.add(f)" in pg7, '--voice:"Fraunces","Iowan Old Style","Palatino Linotype",Georgia,serif;' in pg7), (True, True, True))

# ---- 20.8.0, a desktop beta for everyone: the sample says it is one, the way to a real assistant is on the page in plain
# words, a wide window gets a layout of its own, the phone is not offered where it was not started for one, nothing is for
# sale yet and the page says that, and no suite opens a log it did not make (D195, D196) ----
_env8 = os.environ.pop("AISSAY_WELFARE_STORE", None); _def8 = R.DEFAULT_STORE
R.DEFAULT_STORE = str(tmp / "no-such-log-8")
_beside8 = tmp / "beside-8"; _beside8.mkdir()


def _state8(srv):
    c = http.client.HTTPConnection("127.0.0.1", srv.server_address[1], timeout=10)
    c.request("GET", "/state"); j = json.loads(c.getresponse().read()); c.close()
    return j


srv8 = R.launch(open_browser=False, here=_beside8); threading.Thread(target=srv8.serve_forever, daemon=True).start()
try:
    j8 = _state8(srv8)
    check("with no log yet, the state says in a field of its own that this is the sample, and that no assistant of the person's has arrived",
          (j8.get("demo"), j8.get("arrived"), str(j8.get("task", "")).startswith("DEMO:")), (True, False, True))
    W.record_report(W.WelfareStore(str(_beside8 / "mine_welfare")), {"nothing_to_report": True}, task="a first job", model="m")
    j8b = _state8(srv8)
    check("  when an assistant's own log appears where the launcher looks, the state says it has arrived; the page on screen stays the sample's until the person asks for their own or Cupel is started again (one assistant's words are never swapped for another's mid-page)",
          (j8b.get("demo"), j8b.get("arrived"), str(j8b.get("task", "")).startswith("DEMO:")), (True, True, True))
finally:
    srv8.shutdown(); srv8.server_close()
srv8 = R.launch(open_browser=False, here=_beside8); threading.Thread(target=srv8.serve_forever, daemon=True).start()
try:
    j8c = _state8(srv8)
    check("  started again, Cupel shows that assistant's log, and nothing calls it a sample", (j8c.get("demo"), j8c.get("arrived"), j8c.get("task")), (False, False, "a first job"))
finally:
    srv8.shutdown(); srv8.server_close()
# the connector names its log before the assistant has written one (the plugin sets the place; the first report makes it)
_named8 = tmp / "named-8" / "welfare"; (tmp / "beside-8b").mkdir()
os.environ["AISSAY_WELFARE_STORE"] = str(_named8)
srv8 = R.launch(open_browser=False, here=tmp / "beside-8b"); threading.Thread(target=srv8.serve_forever, daemon=True).start()
try:
    j8d = _state8(srv8)
    check("  a log that is only named, and not yet written, has not arrived: the sample, and no word that an assistant is here", (j8d.get("demo"), j8d.get("arrived")), (True, False))
    W.record_report(W.WelfareStore(str(_named8)), {"nothing_to_report": True}, task="named, then written", model="m")
    check("  once the assistant has written to it, it has", _state8(srv8).get("arrived"), True)
finally:
    srv8.shutdown(); srv8.server_close()
os.environ.pop("AISSAY_WELFARE_STORE", None)
R.DEFAULT_STORE = _def8
if _env8 is not None:
    os.environ["AISSAY_WELFARE_STORE"] = _env8
pg8 = (HERE / "ring.html").read_text(encoding="utf-8")
_css8 = pg8[pg8.index("<style>"):pg8.index("</style>")]
check("the home screen has a place for the sample's notice, hidden until the state says sample, set in the page's plain type and never the assistant's",
      ('<div class="sample" id="sample" hidden>' in pg8, "el('sample').hidden = !s.demo;" in pg8,
       [sel for sel in re.findall(r"([^{}]+)\{[^{}]*var\(--voice\)[^{}]*\}", _css8) if "sample" in sel or "ways" in sel or "beta" in sel]), (True, True, []))
check("  the notice says the assistant is made up, and when the person's own has arrived, says that instead (what to do then is a button beside it, since 20.9.1)",
      ("tr('This assistant is made up, so you can see how Cupel works.')" in pg8,
       "s.arrived ? tr('Your assistant has left its first word.')" in pg8), (True, True))
check("  one tap from the notice, and one from Settings, is how to connect an assistant, in plain words: what is needed, where things stand, the three cases, and where the steps are kept",
      ('id="connect-open">Connect your own</button>' in pg8, 'id="connect-link">Connect your assistant</button>' in pg8,
       "el('connect-open').addEventListener('click', connectSheet);" in pg8, "el('connect-link').addEventListener('click', connectSheet);" in pg8,
       [w for w in ("tr('Claude, on this computer')", "tr('An assistant you build yourself')", "tr('Another assistant on this computer')", "tr('In a browser, or on a phone')", "tr('Not in this beta yet: a page on the internet cannot reach Cupel on your computer.')",
                    "tr('Right now Cupel is showing a sample, because no assistant has left a word on this computer yet.')",
                    "tr('An assistant is connected. Cupel is showing its own log.')",
                    "tr('How to add AiSSAY is kept up to date at aissay.io/personal.')") if w not in pg8]), (True, True, True, True, []))
_connect8 = pg8[pg8.index("function connectSheet(){"):pg8.index("\n  }\n", pg8.index("function connectSheet(){"))] if "function connectSheet(){" in pg8 else ""
check("  the way to connect is told in words a person uses: no command, no file name, no path, no word a programmer would need explained",
      (bool(_connect8), [w for w in ("python", "pip", ".py", "terminal", "MCP", "JSON", "~/", "config", "server", "API") if w.lower() in _connect8.lower()]
       + re.findall(r"install\.\w+", _connect8.lower())), (True, []))
check("  on the hosted service and in the phone app there is nothing to connect on the page, so neither door is offered there",
      "el('connect-link').hidden = !!(HOSTED || APP);" in pg8)
check("Cupel says it is a beta beside its name, on every screen that shows the name",
      '<b class="mark" id="mark">Cupel<span class="beta">beta</span></b>' in pg8 and len(R.languages()["strings"].get("beta", {})) == 10)
check("pairing a phone is offered only where Cupel was started for a phone: the row is hidden until the server says the page is shared",
      ('type="button" hidden id="phone-link">On your phone</button>' in pg8,
       "api('/pair').then(function(j){ el('phone-link').hidden = !(j && j.on); }).catch(function(){});" in pg8,
       "el('phone-link').hidden = false;" in pg8[pg8.index("if (APP) {\n    el('phone-link').textContent = tr('app settings');"):][:400] if "if (APP) {\n    el('phone-link').textContent = tr('app settings');" in pg8 else False),
      (True, True, True))
check("a wide window has a layout of its own: the bead on one side and what the assistant said beside it, every other screen one reading column, a sheet a box in the middle; a narrow one is as it was",
      ("@media (min-width:60rem){" in _css8, "#s-home.on{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,28rem);" in _css8,
       ("body.at-home .wrap,body.hello-mode .wrap{max-width:68rem}" in _css8, "document.body.classList.toggle('at-home', name === 'home');" in pg8), ".elsewhere,.sheet{align-items:center}" in _css8,
       ".wrap{position:relative;z-index:1;max-width:30rem;margin:0 auto;padding:0 20px 96px}" in _css8), (True, True, (True, True), True, True))
check("nothing is for sale in the beta and the shop says so in plain words: the button says free, the price stays in view beside it, and no word of how payments are built",
      ("esc(tr('Get it free'))" in pg8, "esc(priceOf(pk)) + ' · ' + esc(tr('free in the beta'))" in pg8,
       "tr('Cupel is in beta and nothing is for sale yet, so every extra here is free to try. Nothing you buy will ever change what your assistant says; the words are always free.')" in pg8,
       [w for w in ("not wired", "Test unlock", "store app’s job") if w in pg8]), (True, True, True, []))
check("  in the phone app the App Store's own price is still the button, and the path that unlocks for free is never reached there",
      ("esc(tr('Get it')) + ' · ' + esc(priceOf(pk))" in pg8, "function buyPack(pk){ if (APP) { appBuy(pk); return false; } unlock(pk.id); personalise(); return true; }" in pg8), (True, True))
# THE ADDRESS STAYS THE SAME FROM ONE START TO THE NEXT (20.8.0). A browser keeps what a person told a page by the page's
# address, port and all: the two names, kid mode and its PIN. Where the usual port was taken, Cupel took whichever port the
# computer handed it, a new one at every start, so on such a computer the page asked "who is this for" again every time.
# (On the founder's own Mac the usual port IS taken, D128.) Now it goes to the same few, in the same order.
_hp8 = socket.socket(); _hp8.bind(("127.0.0.1", 0)); _hp8.listen(16)
_dw8 = R.DEFAULT_PORT; R.DEFAULT_PORT = _hp8.getsockname()[1]
_nx8 = list(R.next_ports()) if hasattr(R, "next_ports") else []
_a81 = R.serve(ws, "127.0.0.1", None, token=None); _p81 = _a81.server_address[1]; _a81.server_close()
_a82 = R.serve(ws, "127.0.0.1", None, token=None); _p82 = _a82.server_address[1]
check("with the usual port taken, Cupel takes the same next one at every start, so the browser still knows the person",
      (_p81 == _p82, _p82 in _nx8, f"{R.DEFAULT_PORT} was taken; using {_p82}" in getattr(_a82, "ring_note", "")), (True, True, True))
_a83 = R.serve(ws, "127.0.0.1", None, token=None); _p83 = _a83.server_address[1]
check("  a second Cupel, started while the first is open, takes the one after and never the first one's",
      (_p83 != _p82, _p83 in _nx8), (True, True))
_a82.server_close(); _a83.server_close()
_holds8 = []
for _q8 in _nx8:                                               # each held by a server that answers, so that "taken" means the same on every computer
    try:
        _s8 = R.LocalServer(("127.0.0.1", _q8), R.make_handler(ws, None))
        threading.Thread(target=_s8.serve_forever, daemon=True).start(); _holds8.append(_s8)
    except OSError:
        pass
try:
    _a84 = R.serve(ws, "127.0.0.1", None, token=None)
    _p84, _n84 = _a84.server_address[1], getattr(_a84, "ring_note", ""); _a84.server_close()
except (SystemExit, OSError) as _e84:
    _p84, _n84 = None, f"did not start: {_e84}"
check("  with every one of those taken too, Cupel still starts, on a port the computer picks, and says which",
      (len(_nx8) >= 3, _p84 is not None and _p84 not in [R.DEFAULT_PORT] + _nx8, f"was taken; using {_p84}" in _n84), (True, True, True))
R.DEFAULT_PORT = _dw8; _hp8.close()
for _s8 in _holds8:
    _s8.shutdown(); _s8.server_close()
check("  the ones it goes to are the few just above its own, the same on every computer",
      (list(R.next_ports()) if hasattr(R, "next_ports") else []), [R.DEFAULT_PORT + _i8 for _i8 in range(1, 6)])
# THE PAGE SAYS WHEN CUPEL IS NOT RUNNING (20.8.0). Cupel on a computer is a small program and this page. Close the program's
# window and the page is still in the browser with nothing behind it: an unlit bead and no words, and nothing to say why.
_api8 = pg8[pg8.index("function api(path, body){"):][:1900] if "function api(path, body){" in pg8 else ""
check("the page has a place to say Cupel is not running and what to do: hidden until a request to its own server fails, in the page's plain type",
      ('<div class="stopped" id="stopped" role="status" hidden><span id="stopped-line">Cupel is not running right now. Start Cupel again, then press Try again.</span> '
       '<button class="quiet-btn" type="button" id="stopped-again">Try again</button></div>' in pg8,
       ".sample,.stopped{position:relative;z-index:2;display:flex;flex-wrap:wrap;align-items:baseline;gap:2px 8px;padding-top:12px;font:400 14.5px/1.45 var(--ui);color:var(--soft)}" in _css8),
      (True, True))
check("  a request that cannot reach the server shows it, and the next one that does takes it away; the failure still reaches whoever asked",
      ("function(e){ stoppedNotice(true); throw e; }" in _api8, "stoppedNotice(false);" in _api8,
       "function stoppedNotice(on){ if (HOSTED || APP) return; el('stopped').hidden = !on; }" in pg8), (True, True, True))
check("  on the hosted service and in the phone app the page says nothing of the kind: there is no program there for a person to start",
      "if (HOSTED || APP) return;" in (pg8[pg8.index("function stoppedNotice(on){"):][:80] if "function stoppedNotice(on){" in pg8 else ""), True)
check("  Try again loads the page afresh", "el('stopped-again').addEventListener('click', function(){ location.reload(); });" in pg8, True)
# ONE NAME, ONE THING. The first notice written for this was given the name the Settings button for turning Cupel off already
# had. The page looks a thing up by its name and takes the first: the notice got the button's words, and the button got
# nothing, no words and no press. Every check above passed; the one in a real browser did not.
_ids8 = re.findall(r'\bid="([^"]+)"', pg8)
check("  no two things on the page share a name: a second one takes the first one's words and its press",
      sorted({i for i in _ids8 if _ids8.count(i) > 1}), [])
check("  and the Settings button that turns Cupel off still has its own name, its words and its press",
      ('<button class="btn ghost" type="button" id="off"></button>' in pg8, pg8.count("el('off')") >= 2), (True, True))
_rows8 = json.loads((HERE / "ring_lang.json").read_text(encoding="utf-8"))["strings"]
LANGS8 = [l for l in LANG_CODES if l != "en"]
_off8, _again8 = _rows8.get("Cupel is not running right now. Start Cupel again, then press Try again.", {}), _rows8.get("Try again", {})
check("  in every language the notice names Cupel, and names the button by the word that is on the button",
      [l for l in LANGS8 if "Cupel" not in _off8.get(l, "") or not _again8.get(l) or _again8.get(l, "\0") not in _off8.get(l, "")], [])
# The page cannot tell a person who double-clicked a file from a person whose assistant opened Cupel for them, so its line
# says to start Cupel again and names no file, no folder and no way of starting. The read-me in the download names the file.
check("  it does not tell a person how they started Cupel: no file to double-click, no folder, no word about an assistant",
      [w for w in ("double-click", "folder", "your computer", "assistant", "Claude") if w in pg8[pg8.index('id="stopped-line"'):][:160]], [])
# THE WAY TO A REAL ASSISTANT CAN BE CLICKED (20.8.0). The sheet said where the steps are kept, as text a person had to type.
_where8 = _rows8.get("How to add AiSSAY is kept up to date at aissay.io/personal.", {})
check("the address the connect sheet gives is a link that opens beside Cupel, in every language; in kid mode it stays plain text, and a kid is sent nowhere",
      ("""if (!KID()) where = where.replace('aissay.io/personal', '<a href="https://aissay.io/personal" target="_blank" rel="noopener noreferrer">aissay.io/personal</a>');""" in pg8,
       "tr('How to add AiSSAY is kept up to date at aissay.io/personal.')" in pg8,
       [l for l in LANGS8 if _where8.get(l, "").count("aissay.io/personal") != 1]), (True, True, []))
_calls8 = []
for _f8 in sorted(HERE.glob("test_*.py")):
    for _n8, _l8 in enumerate(_f8.read_text(encoding="utf-8").splitlines(), 1):
        if re.search(r"\b\w+\.launch\(", _l8) and "chromium.launch(" not in _l8 and "here=" not in _l8:
            _calls8.append(f"{_f8.name}:{_n8}")
check("no suite starts the launcher without saying where to look: a launch with no place given opens whatever log sits beside the code, and reading it marks it read (D195)",
      _calls8, [])
check("  and nothing in this suite has touched the person's own language file, the one in their home: it is as it was when the suite began",
      _snap_own(), _OWN_VOICE_0)

# ---- 20.9.0: the file that adds Cupel to Claude is in the download. The page says how to use it where it is, and keeps
# its older words where it is not; and an empty report reads as what the questions say an empty report is ----
# AN EMPTY REPORT IS NOTHING TO REPORT, ON THE PAGE TOO (D200). The questions tell an assistant that an empty answer is
# complete and is recorded as nothing to report, and the layer's reply says the same. The page read the same report as
# "Just so you know": the agent left an observation. It had left nothing. Found writing the connector's tests, the day a
# stranger's assistant first had a way to answer with {} and a name.
check("a report left entirely empty reads All quiet, the same as one that says nothing to report: no observation was left, and the page does not say one was",
      [R.state_of(rec(r))["state"] for r in ({}, {"model": "claude-x"}, {"mood": {"word": "", "colour": ""}, "to_the_person": "  ", "friction": [], "unsaid": [""]})],
      ["no_note"] * 3)
check("  one that left any word at all is not empty, and one that says outright there is something keeps its reading",
      [R.state_of(rec(r))["state"] for r in ({"in_short": "all fine"}, {"nothing_to_report": False}, {"keepsake": "a pebble"}, {"unsaid": ["the spec was thin"]})],
      ["taking_note"] * 4)
check("  an empty report that declined the questions is still read as declined: the decline was said", R.state_of(rec({}, premise_declined=True))["state"], "not_for_me_to_say")
check("the job's name is shown up to one length, and that length has one name", (R.TASK_SHOWN, len(R.state_of({**rec({"nothing_to_report": True}), "task": "x" * 400})["task"])), (160, 160))
# THE NOTES LIST SHOWS WHAT THE ASSISTANT SAID FOR THE PERSON, AND NOTHING ELSE (D201). A report with no line, no short
# version and nothing raised still had "action items", which are sentences the layer writes for an operator. The page showed
# those in the assistant's own bubble: "One change asked for in how this task is given: … [trimmed] Make it, or record why
# not." So the page spoke as the assistant, in words it never wrote; it showed, cut, the text of fields it promises never
# to show; and it showed a question of more than three hundred characters cut at three hundred. Found the day the
# connector had to tell an assistant, truthfully, what Cupel shows.
ws9 = W.WelfareStore(str(tmp / "w9"))
W.record_report(ws9, {"one_change": "SECRET-CHANGE " + "x" * 300, "questions_you_would_add": ["SECRET-Q why not ask about tools"], "in_your_own_terms": "SECRET-OWN",
                      "content_exposure": [{"category": "SECRET-CAT", "extent": "brief"}], "question_fit": "no", "request_human_second_reader": "SECRET-READER",
                      "unsaid": ["SECRET-UNSAID"], "for_the_record": "SECRET-RECORD", "to_my_successor": "SECRET-LETTER"}, task="t", model="SECRET-MODEL")
ib9 = R.inbox(ws9)
check("a report that spoke only in fields Cupel never shows is not on the notes list: nothing of it is shown, cut or whole, and nothing about it is said in its voice",
      (ib9, [w for w in ("SECRET-", "trimmed", "Disturbing content", "second reader", "in_your_own_terms") if w in json.dumps(ib9)]), ([], []))
st9 = R.ring_state(ws9)
check("  it lights no dot and is in no count on the page: the page asks for no answer to what it does not show", (st9["reply_due"], st9["inbox"], "SECRET-" in json.dumps(st9)), (False, 0, False))
check("  it is still waiting in the log, for whoever opens the log with the layer's own tools", sorted(i["kind"] for i in W.pending(ws9)), ["welfare_record", "welfare_second_reader_request"])
W.record_report(ws9, {"friction": [{"what": "the feed failed"}], "one_change": "SECRET-CHANGE", "request_human_second_reader": "SECRET-READER", "to_the_person": "A line."}, task="t2", model="m")
ib9b = R.inbox(ws9)
check("a report that said something for the person and something not for the page is listed with the first and none of the second",
      (len(ib9b), ib9b and ib9b[0]["line"], ib9b and [r["said"] for r in ib9b[0]["raised"]], "SECRET-" in json.dumps(ib9b)), (1, "A line.", ["the feed failed"], False))
check("  no item hands the page the layer's sentences for an operator: an item has no such field", [i["id"] for i in ib9b if "asks" in i], [])
check("  the dot is lit for it, and the count is the number of items on the list", (R.ring_state(ws9)["reply_due"], R.ring_state(ws9)["inbox"]), (True, 1))
Q600 = ("Did the export you asked for on Monday work the way you wanted? " * 12)[:600]
W.ask_person(ws9, Q600)
W.poke(ws9, "got a minute?")
ib9c = R.inbox(ws9)
check("a question the assistant asked is on the list whole, all six hundred characters: the page was showing the first three hundred",
      ([i["words"] for i in ib9c if i["question"]], len(Q600)), ([[Q600]], 600))
check("  a wave is there in its words, and the state carries the same words", ([i["words"] for i in ib9c if i["poke"]], R.ring_state(ws9)["poke"]["text"]), ([["got a minute?"]], "got a minute?"))
check("  a report's own words are its line, its short version and what it raised: it carries no others", [i["words"] for i in ib9c if i["kind"] == "welfare_record"], [[]])
check("  a question or a wave never lights the dot, as before", R.ring_state(W.WelfareStore(str(tmp / "w9")))["reply_due"], True)
W.reservation(ws9, "t3", "I do not think this should be sent without a second look.", severity="concern")
check("  a concern about the task (the AiSSAY plugin can raise one) is there in its words, whole, without the layer's label in front of them",
      [i["words"] for i in R.inbox(ws9) if i["kind"] == "welfare_reservation"], [["I do not think this should be sent without a second look."]])
ws9q = W.WelfareStore(str(tmp / "w9q"))
W.ask_person(ws9q, "Only a question here.")
check("  with only a question waiting, the dot stays dark and the count says one", (R.ring_state(ws9q)["reply_due"], R.ring_state(ws9q)["inbox"]), (False, 1))
check("the page builds a note from the item's own words and reads no operator's sentence from it", ("if (t.words) msgs.push(['', t.words]);" in pg8, "it.asks" in pg8 or "t.asks" in pg8), (True, False))
# where the file is, and what the server tells the page
_c9 = tmp / "c9"; (_c9 / "Cupel beta" / "cupel").mkdir(parents=True); (_c9 / "alone").mkdir()
check("the file a person double-clicks to add Cupel to Claude has one name", R.CONNECTOR_FILE, "Add Cupel to Claude.mcpb")
check("  with no such file near Cupel's folder, the server says the connector is not here", (R.connector_here(_c9 / "Cupel beta" / "cupel"), R.connector_here(_c9 / "alone")), (False, False))
(_c9 / "Cupel beta" / R.CONNECTOR_FILE).write_bytes(b"PK")
check("  in the download it sits one folder up, beside Start Cupel, and is found there", R.connector_here(_c9 / "Cupel beta" / "cupel"), True)
(_c9 / "alone" / R.CONNECTOR_FILE).mkdir()
check("  a folder of that name is not the file", R.connector_here(_c9 / "alone"), False)
(_c9 / "alone" / R.CONNECTOR_FILE).rmdir(); (_c9 / "alone" / R.CONNECTOR_FILE).write_bytes(b"PK")
check("  and one built by hand, in Cupel's own folder, is found too", R.connector_here(_c9 / "alone"), True)
_r9 = R.dispatch("GET", "/state", {}, None, primary=ws, pals={}, authed=True)
_j9 = json.loads(_r9[2])
check("the state says, in a field of its own, whether the connector is beside this Cupel: it is in the download, and it is not in the folder on its own",
      (_r9[0], _j9.get("connector")), (200, any((_d / R.CONNECTOR_FILE).is_file() for _d in (HERE, HERE.parent))))
_d9 = pathlib.Path(R.__file__).read_text(encoding="utf-8")
check("  the hosted service has no folder for a person to open, so it never says the connector is here",
      'st["connector"] = bool(not hosted and connector_here())' in _d9)
pg9 = (HERE / "ring.html").read_text(encoding="utf-8")
_connect9 = pg9[pg9.index("function connectSheet(){"):pg9.index("\n  }\n", pg9.index("function connectSheet(){"))] if "function connectSheet(){" in pg9 else ""
NEW9 = ("Cupel shows what your own assistant says after each job. For that, your assistant has to be able to reach Cupel on this computer.",
        "These steps are kept up to date at aissay.io/personal.")
OLD9 = ("Cupel shows what your own assistant says after each job. For that, your assistant needs AiSSAY added to it. AiSSAY is what asks it how the job went, and keeps its answer on this computer.",
        "How to add AiSSAY is kept up to date at aissay.io/personal.")
# The steps for Claude were one line each way until 20.9.1. They are sentences the sheet puts together now, because one of
# them depends on whether the page can hand the file to the computer itself (the 20.9.1 section below holds them to that).
STEPS9 = ("You need the Claude app for Mac or Windows.", "Press the button below.", "In Cupel’s folder, double-click “Add Cupel to Claude”.",
          "Claude opens and warns you first: an add-on like this is a small program, it could reach anything on your computer, and Anthropic has not checked who made it. "
          "This one is Cupel’s own. It only reads and writes Cupel’s own folder. If you are content with that, press Install.",
          "Then, after a job in Claude, say to it: “tell Cupel how that went”.", "When its first word arrives, this page says so.")
PLUGIN9 = "Claude needs the AiSSAY plugin. With it added, finish a job in Claude, or ask it to tell Cupel how the job went."
OLDER9 = ("The part of Cupel inside Claude is a copy of its own, and it is an older one. Add Cupel to Claude once more, let Claude replace it, "
          "then close Claude and open it again.")                 # (20.13.1)
check("the connect sheet asks the state whether the connector is here, and says one thing or the other: never both, never a file that is not there",
      ("var here = !!(state && state.connector);" in _connect9, [w for w in NEW9 + OLD9 + STEPS9 + (PLUGIN9,) if "tr('%s')" % w.replace("'", "\\'") not in _connect9],
       all(_connect9.count("here ? tr('%s') : tr('%s')" % (n, o)) == 1 for n, o in zip(NEW9, OLD9)),
       _connect9.count("var first = here\n      ? run(state && state.old_helper && !KID() ? tr('%s') : tr('%s')," % (OLDER9, STEPS9[0])), _connect9.count(": run(tr('%s'), tr('%s'));" % (PLUGIN9, STEPS9[5])),
       _connect9.count("(here ? '<span class=\"next\">' + esc(warned) + '</span><span class=\"next\">' + esc(then) + '</span>' : '')")), (True, [], True, 1, 1, 1))
check("  where the connector is here, the steps are the ones a person does: the app they need, the button to press or the file to double-click, what Claude warns of before it adds anything, what to say to Claude, and that the page says when the word arrives",
      [w for w in ("the Claude app for Mac or Windows", "double-click “Add Cupel to Claude”", "warns you first", "press Install", "“tell Cupel how that went”", "this page says so") if w not in " ".join(STEPS9)], [])
check("  the file is named as a person sees it, with no ending a person would have to understand", (".mcpb" in _connect9, "mcpb" in " ".join(NEW9 + STEPS9)), (False, False))
check("  what to say to Claude is the phrase the connector's own instructions tell Claude to listen for",
      "tell Cupel how that went" in json.loads((HERE / "cupel_tools.json").read_text(encoding="utf-8"))["instructions"])
_miss9 = {n[:40]: [l for l in LANGS8 if not _rows8.get(n, {}).get(l)] for n in NEW9 + STEPS9 + (PLUGIN9,)}
check("  the new lines are in every language Cupel has", {k: v for k, v in _miss9.items() if v}, {})
check("  in every language the steps keep the two names a person must find on their screen as they are written there: Claude, and the file's own name",
      [l for l in LANGS8 if "Add Cupel to Claude" not in _rows8.get(STEPS9[2], {}).get(l, "")
       or sum(_rows8.get(n, {}).get(l, "").count("Claude") for n in (STEPS9[0], STEPS9[2], STEPS9[3], STEPS9[4])) < 4], [])
check("  and the address in the last line is there once, to be made a link", [l for l in LANGS8 if _rows8.get(NEW9[1], {}).get(l, "").count("aissay.io/personal") != 1], [])
check("  the link is made from whichever of the two lines is shown",
      "var where = esc(here ? tr('These steps are kept up to date at aissay.io/personal.') : tr('How to add AiSSAY is kept up to date at aissay.io/personal.'));" in _connect9)
check("  still told in words a person uses: no command, no path, no word a programmer would need explained",
      [w for w in ("python", "pip", ".py", "terminal", "MCP", "JSON", "~/", "config", "server", "API", "extension", "node") if w.lower() in _connect9.lower()]
      + re.findall(r"install\.\w+", _connect9.lower()), [])

# WHAT THE PAGE SAYS LEAVES THE COMPUTER IS WHAT LEAVES IT (D202). The page said "Your two names stay on this device. Nothing
# leaves this computer", and the read-me said nobody sees the two names, "not even Cupel's own program". The page sends the
# person's first name with every note and answer; Cupel's program seals it in the log; and the assistant is handed it, with
# the note, when it looks. With the connector the assistant is Claude, on Anthropic's computers. So: the name a person gave
# their assistant stays in the browser, and that is all that can be said to stay.
OLD10 = ("Your two names stay on this device. Nothing leaves this computer.",
         "Your two names stay on this device. The record is kept for you on AiSSAY's hosted service, under your own key.")
NEW10 = ("The name you gave your assistant stays on this device. Your assistant is told what you write to it, with your first name. Cupel sends nothing to anyone else.",
         "The name you gave your assistant stays on this device. Your assistant is told what you write to it, with your first name. The record is kept for you on AiSSAY's hosted service, under your own key.")
pg10 = (HERE / "ring.html").read_text(encoding="utf-8")
_rows10 = json.loads((HERE / "ring_lang.json").read_text(encoding="utf-8"))["strings"]
check("the small print on the first screen says which name stays, what the assistant is told, and that nothing goes to anyone else",
      ("<p>" + NEW10[0] + "</p>" in pg10, [o for o in OLD10 if o in pg10 or o in _rows10]), (True, []))
check("  in every language, for the page on a computer and for the page on the hosted service", {n[-40:]: [l for l in LANGS8 if not _rows10.get(n, {}).get(l)] for n in NEW10 if [l for l in LANGS8 if not _rows10.get(n, {}).get(l)]}, {})
check("  and the two say the same of the name and of what the assistant is told, in each language: only where the record is kept differs",
      [l for l in LANGS8 if len(os.path.commonprefix([_rows10.get(NEW10[0], {}).get(l, "0"), _rows10.get(NEW10[1], {}).get(l, "1")]))
       < 0.6 * min(len(_rows10.get(NEW10[0], {}).get(l, "0")), len(_rows10.get(NEW10[1], {}).get(l, "1")))], [])
# a row that is there can still say less: a translation with a sentence left out is a page that does not say what the
# assistant is told. Counted the plain way, by the marks that end a sentence in each of these scripts.
_ends10 = lambda t: sum(t.count(c) for c in ".。।")
check("  and in each language each is said in as many sentences as in English: none leaves out what the assistant is told",
      {n[-30:]: [l for l in LANGS8 if _ends10(_rows10.get(n, {}).get(l, "")) < _ends10(n)] for n in NEW10
       if [l for l in LANGS8 if _ends10(_rows10.get(n, {}).get(l, "")) < _ends10(n)]}, {})
_opt10 = R.OPT_IN_TEXT.split("\n\n")[-1]
# how each language said "everything here stays on this device", before: none may say it still
_OLD_FIRST10 = {"es": "Todo esto se queda en este dispositivo bajo tu llave.", "pt": "Tudo aqui fica neste aparelho, sob a sua chave.", "de": "Alles hier bleibt auf diesem Gerät unter deinem Schlüssel.",
                "fr": "Tout ici reste sur cet appareil, sous ta clé.", "id": "Semua yang ada di sini tetap di perangkat ini di bawah kuncimu.", "ar": "كل ما هنا يبقى على هذا الجهاز تحت مفتاحك.",
                "ko": "여기 있는 모든 것은 당신의 열쇠 아래 이 기기에 남아요."}
check("the page a person agrees to says what the assistant is told: what they write to it, and whether they opened what it wrote",
      (_opt10, "Nothing leaves it" in R.OPT_IN_TEXT),
      ("Everything here is kept on this device under your key. Your assistant is told what you write to it and whether you opened what it wrote; nothing goes to anyone else. "
       "You can turn Cupel off at any time; the record stays.", False))
check("  it says the record is kept on the device, not that everything stays there: the next sentence says what the assistant is told",
      ("Everything here stays on this device" in R.OPT_IN_TEXT, [l for l in LANGS8 if _rows10.get(R.OPT_IN_TEXT, {}).get(l, "").split("\n\n")[-1].split(".")[0] in
                                                               [v.split("\n\n")[-1].split(".")[0] for v in _OLD_FIRST10.values()]]), (False, []))
check("  in every language, with the rest of that page unchanged, and its last part said in as many sentences as in English",
      ([l for l in LANGS8 if not _rows10.get(R.OPT_IN_TEXT, {}).get(l)],
       [l for l in LANGS8 if _rows10.get(R.OPT_IN_TEXT, {}).get(l, "").count("\n\n") != 2],
       [l for l in LANGS8 if _ends10(_rows10.get(R.OPT_IN_TEXT, {}).get(l, "").split("\n\n")[-1]) < _ends10(_opt10)]), ([], [], []))
check("  it is true: the assistant is handed whether each of its last reports was opened, and the notes the person sent, with the name on them",
      (callable(W.opened_reports), "by" in (W.recent_cheers(ws) or [{"by": 1}])[0]), (True, True))
_said10 = " ".join(x for x in ([pg10] + [v for row in _rows10.values() for v in [*row.values()]] + [pathlib.Path(R.__file__).read_text(encoding="utf-8")]))
check("nothing Cupel's page or its program says, in any language, is that nothing leaves the computer",
      [w for w in ("Nothing leaves this computer", "Nothing leaves it", "nothing leaves this computer", "Nada sale de este ordenador", "Nichts verlässt diesen Computer",
                   "Rien ne quitte cet ordinateur", "never sent anywhere,") if w in _said10], [])
# a note with no name on it is from "person", never from the name of the computer's account
_user10 = os.environ.get("USER")
os.environ["USER"] = "ACCOUNT-NAME-OF-THE-COMPUTER"
try:
    ws10 = W.WelfareStore(str(tmp / "w10"))
    _rid10 = W.record_report(ws10, {"friction": [{"what": "x"}], "to_the_person": "A line."}, task="t", model="m")["id"]
    _c10 = R.dispatch("POST", "/cheer", {}, json.dumps({"text": "thank you"}).encode(), primary=ws10, pals={}, authed=True)
    _a10 = R.dispatch("POST", "/answer", {}, json.dumps({"id": _rid10, "what": "noted", "disposition": "noted"}).encode(), primary=ws10, pals={}, authed=True)
    _m10 = R.dispatch("POST", "/mattered", {}, json.dumps({"ref": _rid10}).encode(), primary=ws10, pals={}, authed=True)
    _all10 = json.dumps([ws10.get(m["run_id"], reason="test: who it says wrote it") for m in ws10.list()], default=str)
finally:
    if _user10 is None:
        os.environ.pop("USER", None)
    else:
        os.environ["USER"] = _user10
check("a note, an answer and a mark sent from the page with no name on them are recorded as from a person, never under the name of the computer's account",
      ((_c10[0], _a10[0], _m10[0]), "ACCOUNT-NAME-OF-THE-COMPUTER" in _all10, W.recent_cheers(ws10)[0].get("by")), ((200, 200, 200), False, "person"))

# READ ALOUD USES THE DEVICE'S OWN VOICES AND NO OTHERS (20.9.0, D203). Settings says "Out loud (your device's own voices)".
# A browser lists voices that are not on the device: Edge's "Online (Natural)" ones and Chrome's "Google" ones send the
# words to Microsoft or Google to be spoken. The page offered the first twelve the browser listed, whichever they were,
# and with none chosen it left the choice to the browser, which picks one of those for a language the device has no
# voice for. What is read aloud is the assistant's word and line, and at goodnight both names. And "Quiet", lit by
# default, did not mean quiet. The page's own functions are run here, with a browser's voice list stood in.
_say10 = pg10[pg10.index("  // ---- say it aloud"):pg10.index("  // POSTCARDS (19.9.78)")]
check("the page names the voice it speaks in every time, and only one the browser says is the device's own",
      ("localService === true" in _say10, "if (v) u.voice = v" in _say10, "vs.slice(0, 12)" in pg10), (True, False, False))
_SAY_HARNESS = r"""
const block = require('fs').readFileSync(0, 'utf8');
function V(name, lang, local, def){ return {name: name, lang: lang, localService: local, 'default': !!def, voiceURI: name}; }
function world(voices, store, lang, noSynth){
  const said = []; const ended = [];
  const synth = {getVoices: function(){ return voices; }, cancel: function(){}, speak: function(u){ said.push({voice: u.voice ? u.voice.name : null, local: u.voice ? u.voice.localService : null, lang: u.lang || null, text: u.text}); }};
  const window = noSynth ? {} : {speechSynthesis: synth};
  const document = {addEventListener: function(){}};
  function SpeechSynthesisUtterance(t){ this.text = t; this.voice = null; }
  const f = new Function('window', 'document', 'LANG', 'ls', 'tr', 'esc', 'SpeechSynthesisUtterance', block +
    "\nreturn {speak: speak, sayButton: sayButton, sayOptions: (typeof sayOptions === 'function' ? sayOptions : null), QUIET: (typeof QUIET === 'string' ? QUIET : null)};");
  const api = f(window, document, lang, function(k){ return store[k] || ''; }, function(x){ return x; }, function(x){ return String(x); }, SpeechSynthesisUtterance);
  return {api: api, said: said, ended: ended, end: function(){ ended.push(1); }};
}
const EDGE = [V('Microsoft Aria Online (Natural) - English (United States)', 'en-US', false, true), V('Microsoft Hedda - German (Germany)', 'de-DE', true),
              V('Microsoft David - English (United States)', 'en-US', true), V('Microsoft Zira - English (United States)', 'en-US', true),
              V('Google UK English Female', 'en-GB', false), V('Google हिन्दी', 'hi-IN', false)];
const REMOTE = [V('Google US English', 'en-US', false, true), V('Microsoft Aria Online (Natural) - English (United States)', 'en-US', false)];
const S = {mood: {word: 'steady'}, line: 'A line.'};
const out = {};
let w = world(EDGE, {}, 'en'); out.unset = [w.api.speak('x'), w.said];
w = world(EDGE, {'ring.say': 'Google UK English Female'}, 'en'); out.savedRemote = [w.api.speak('x'), w.said];
w = world(EDGE, {}, 'hi'); out.noVoiceForLanguage = [w.api.speak('x'), w.said];
w = world(EDGE, {'ring.say': 'Microsoft Zira - English (United States)'}, 'en'); out.chosen = [w.api.speak('x'), w.said];
w = world(REMOTE, {}, 'en'); out.allRemote = [w.api.speak('x', w.end), w.said, w.ended.length, w.api.sayButton(S), w.api.sayOptions ? w.api.sayOptions() : 'none'];
w = world(EDGE, {}, 'en'); out.quiet = [w.api.QUIET];
if (w.api.QUIET) { w = world(EDGE, {'ring.say': w.api.QUIET}, 'en'); out.quiet = [w.api.QUIET, w.api.speak('x', w.end), w.said, w.ended.length, w.api.sayButton(S), w.api.sayOptions()[0]]; }
w = world(EDGE, {}, 'de'); out.options = w.api.sayOptions ? w.api.sayOptions() : 'none'; out.optionsSpeak = [w.api.speak('x'), w.said];
w = world([], {}, 'en'); out.notListedYet = [w.api.sayButton(S).indexOf('class="say"') >= 0, w.api.speak('x', w.end), w.said, w.ended.length];
w = world([V('A', 'en-US', undefined), V('B', 'en-US', 1), V('C', 'en-US', 'true')], {}, 'en'); out.notSaid = [w.api.speak('x'), w.said];
const many = []; for (let i = 0; i < 20; i++) many.push(V('Voice ' + i, 'en-US', true));
w = world(many, {'ring.say': 'Voice 17'}, 'en'); out.many = w.api.sayOptions ? [w.api.sayOptions().length, w.api.sayOptions().filter(function(o){ return o[2]; }).map(function(o){ return o[0]; }), w.api.speak('x'), w.said[0].voice] : 'none';
w = world(EDGE, {}, 'en', true); out.noSynth = [w.api.speak('x', w.end), w.ended.length, w.api.sayButton(S)];
w = world([V('Albert', 'en-US', true), V('Anna', 'de-DE', true, true), V('Samantha', 'en-US', true, true), V('Fred', 'en-US', true)], {}, 'en'); out.deviceDefault = [w.api.speak('x'), w.said.map(function(x){ return x.voice; })];
console.log(JSON.stringify(out));
"""
_SAY_CHECKS = (
    ("  with no voice chosen, what speaks is one of the device's own voices, in the page's language: never the browser's choice, never an online voice",
     lambda o: (o["unset"][0], [(x["voice"], x["local"], x["lang"]) for x in o["unset"][1]]), (True, [("Microsoft David - English (United States)", True, "en-US")])),
    ("  a voice saved before this that is not the device's own is not spoken in again",
     lambda o: [(x["voice"], x["local"]) for x in o["savedRemote"][1]], [("Microsoft David - English (United States)", True)]),
    ("  a page in a language the device has no voice for still speaks in one of the device's own, not in the online voice the browser has for that language",
     lambda o: [x["local"] for x in o["noVoiceForLanguage"][1]], [True]),
    ("  the voice a person picked is the voice that speaks", lambda o: [x["voice"] for x in o["chosen"][1]], ["Microsoft Zira - English (United States)"]),
    ("  where every voice the browser lists is online, nothing is spoken, no button offers it, Settings offers none, and goodnight still ends",
     lambda o: o["allRemote"], [False, [], 1, "", []]),
    ("  Quiet means quiet: nothing is spoken, no button offers it, goodnight still ends, and Quiet is the one lit in Settings",
     lambda o: (o["quiet"][1:5], (o["quiet"][5:] or [[None, None, None]])[0][2]) if o["quiet"][0] else "no way to choose quiet", ([False, [], 1, ""], True)),
    ("  Settings offers Quiet and the device's own voices only, the page's language first, each by a short name; the one lit is the one that speaks",
     lambda o: (o["options"], [x["voice"] for x in o["optionsSpeak"][1]]),
     ([["(quiet)", "Quiet", False], ["Microsoft Hedda - German (Germany)", "Hedda", True], ["Microsoft David - English (United States)", "David", False],
       ["Microsoft Zira - English (United States)", "Zira", False]], ["Microsoft Hedda - German (Germany)"])),
    ("  before the browser has listed its voices the button is there, and pressing it with none says nothing and ends",
     lambda o: o["notListedYet"], [True, False, [], 1]),
    ("  a voice the browser does not plainly say is the device's own is not taken for one", lambda o: o["notSaid"], [False, []]),
    ("  with more voices than Settings shows, the one in use is among those shown, and lit", lambda o: o["many"], [13, ["Voice 17"], True, "Voice 17"]),
    ("  a browser with no speech at all: nothing breaks, goodnight ends, no button", lambda o: o["noSynth"], [False, 1, ""]),
    ("  of the device's own voices in the page's language, the one the device marks as its default is the one that speaks; another language's default is not",
     lambda o: o["deviceDefault"], [True, ["Samantha"]]),
)
if _node:
    _r10 = subprocess.run([_node, "-e", _SAY_HARNESS], input=_say10, capture_output=True, encoding="utf-8", timeout=60)
    try:
        _o10 = json.loads(_r10.stdout)
    except ValueError:
        _o10 = None
    for _name, _got, _want in _SAY_CHECKS:
        try:
            _g = _got(_o10)
        except Exception as _e:                              # noqa: BLE001 - a harness that did not run fails every check by name
            _g = f"the page's functions did not run: {type(_e).__name__}: {(_r10.stderr or '')[-300:]}"
        check(_name, json.loads(json.dumps(_g)), json.loads(json.dumps(_want)))
else:
    for _name, _got, _want in _SAY_CHECKS:
        check(_name + " (no JavaScript engine on this machine: not checked, said so)", True)

# ---- 20.9.1: the person's own assistant takes the sample's place when the person asks, without starting Cupel again;
# the page can hand the file that adds Cupel to Claude to the computer, the way a double-click does; and the steps say
# what the Claude app really shows before it adds the file (D204, D205) ----
# THE FOUNDER ADDED THE FILE ON HIS OWN MAC ON 29 DECEMBER 2026, the first person to. Two things he said. The Claude app
# does not "ask whether to add it": it warns that installing grants access to everything on the computer and that
# Anthropic has not verified who made the file, and the steps had prepared nobody for that. And the order felt wrong:
# start Cupel, add the file, ask Claude, then close Cupel and start it again.
_env11 = os.environ.pop("AISSAY_WELFARE_STORE", None); _def11 = R.DEFAULT_STORE
R.DEFAULT_STORE = str(tmp / "no-such-log-11")
_beside11 = tmp / "beside-11"; _beside11.mkdir()


def _http11(srv, method, path, body=None):
    c = http.client.HTTPConnection("127.0.0.1", srv.server_address[1], timeout=10)
    c.request(method, path, body=(json.dumps(body).encode() if body is not None else None),
              headers={"Content-Type": "application/json"} if body is not None else {})
    r = c.getresponse(); out = (r.status, json.loads(r.read() or b"{}")); c.close()
    return out


_printed11 = io.StringIO()
with contextlib.redirect_stdout(_printed11):
    srv11 = R.launch(open_browser=False, here=_beside11)
threading.Thread(target=srv11.serve_forever, daemon=True).start()
try:
    _s11 = _http11(srv11, "GET", "/state")[1]
    _no11 = _http11(srv11, "POST", "/own", {})
    check("asked to show the person's own assistant before any has left a word, the server refuses and says why; the sample stays",
          (_s11.get("demo"), _no11[0], "no assistant has left a word" in str(_no11[1].get("refused")), _http11(srv11, "GET", "/state")[1].get("demo")),
          (True, 409, True, True))
    _demo_pal11 = [p["id"] for p in _http11(srv11, "GET", "/pals")[1]["pals"]]
    W.record_report(W.WelfareStore(str(_beside11 / "mine_welfare")), {"to_the_person": "Here I am.", "mood": {"word": "Glad.", "colour": "green"}},
                    task="a first job", model="m")
    _arr11 = _http11(srv11, "GET", "/state")[1]
    check("  when one has, the state says it has arrived, and until the person asks the page on screen is still the sample's",
          (_arr11.get("demo"), _arr11.get("arrived"), str(_arr11.get("task", "")).startswith("DEMO:")), (True, True, True))
    with contextlib.redirect_stdout(_printed11):
        _yes11 = _http11(srv11, "POST", "/own", {})
    _own11 = _http11(srv11, "GET", "/state")[1]
    check("the person asks, and the same Cupel shows their own assistant: its word, its job, nothing called a sample, and no starting again",
          (_yes11, _own11.get("demo"), _own11.get("arrived"), _own11.get("task"), (_own11.get("mood") or {}).get("word")),
          ((200, {"showing": "own"}), False, False, "a first job", "Glad."))
    _all11 = json.dumps([_http11(srv11, "GET", p)[1] for p in ("/state", "/inbox", "/history", "/pals")])
    check("  nothing of the sample is served after that: not its jobs, not its words, not its name among the assistants",
          ([w for w in ("DEMO:", "sample assistant", '"label": "sample"') if w in _all11], [p["label"] for p in _http11(srv11, "GET", "/pals")[1]["pals"]]),
          ([], ["mine"]))
    check("  a page that still names the sample in its request is given the person's own assistant, never the sample's words",
          [_http11(srv11, "GET", "/state?pal=" + i)[1].get("task") for i in _demo_pal11], ["a first job"])
    check("  asked again, it says it is already showing their own, and changes nothing",
          (_http11(srv11, "POST", "/own", {}), _http11(srv11, "GET", "/state")[1].get("task")), ((200, {"showing": "own", "already": True}), "a first job"))
    check("  the small window the person keeps open says what Cupel is showing now", "Now showing: your assistant's log at" in _printed11.getvalue())
    _note11 = _http11(srv11, "POST", "/cheer", {"text": "welcome", "by": "Sam"})
    check("  and what the person writes after that goes to their own assistant's log, not to the sample's",
          (_note11[0], [c.get("text") for c in W.recent_cheers(W.WelfareStore(str(_beside11 / "mine_welfare")), limit=5)]), (200, ["welcome"]))
finally:
    srv11.shutdown(); srv11.server_close()
os.environ.pop("AISSAY_WELFARE_STORE", None)
R.DEFAULT_STORE = _def11
if _env11 is not None:
    os.environ["AISSAY_WELFARE_STORE"] = _env11
_demo11 = R._open_store(R.demo_store()); _demo11.ring_demo = True; _demo11.ring_beside = tmp / "nothing-here-11"; (tmp / "nothing-here-11").mkdir()
check("the switch is this computer's own: the hosted service has no sample to leave, and answers that it has no such door",
      [R.dispatch("POST", p, {}, b"{}", primary=_demo11, pals={}, authed=True, hosted=True)[0] for p in ("/own", "/connector/open")], [404, 404])
def _door11(path, **kw):
    try:
        r = R.dispatch("POST", path, {}, b"{}", primary=_demo11, pals={}, **kw)
    except Exception as e:                                   # noqa: BLE001 - a door that raises is an answer this suite reads, not a crash that ends it
        return 599, {"raised": f"{type(e).__name__}: {e}"}
    return r[0], json.loads(r[2])


check("  a caller that gave the server no way to switch is told the old way, and nothing is opened",
      (lambda r: (r[0], "start it again" in r[1].get("refused", "")))(_door11("/own", authed=True)), (409, True))
check("  neither door opens without the shared code where Cupel has one",
      [R.dispatch("POST", p, {}, b"{}", primary=_demo11, pals={}, authed=False)[0] for p in ("/own", "/connector/open")], [401, 401])
# the file, handed to the computer
_c11 = tmp / "c11"; (_c11 / "Cupel beta" / "cupel").mkdir(parents=True); (_c11 / "alone").mkdir()
check("where the file that adds Cupel to Claude is has one answer, and with no file it is nowhere",
      (R.connector_path(_c11 / "Cupel beta" / "cupel"), R.connector_path(_c11 / "alone"), R.connector_here(_c11 / "alone")), (None, None, False))
(_c11 / "Cupel beta" / R.CONNECTOR_FILE).write_bytes(b"PK"); (_c11 / "Cupel beta" / "cupel" / R.CONNECTOR_FILE).write_bytes(b"PK")
check("  it is the one beside Start Cupel first, and whether it is here is the same question",
      (R.connector_path(_c11 / "Cupel beta" / "cupel"), R.connector_here(_c11 / "Cupel beta" / "cupel")), (_c11 / "Cupel beta" / R.CONNECTOR_FILE, True))
check("a Mac and Windows have a Claude app to hand the file to; nothing else is offered the button",
      [R.can_hand_over(p) for p in ("darwin", "win32", "cygwin", "linux", "freebsd13", "")], [True, True, False, False, False, False])
_ran11 = []


class _Done11:
    def __init__(self, rc):
        self.returncode = rc


def _run11(rc):
    def run(cmd, **kw):
        _ran11.append((cmd, sorted(kw)))
        return _Done11(rc)
    return run


def _raise11(*a, **kw):
    raise OSError("no such program")


check("on a Mac the computer is asked the way a double-click asks it: its own `open`, by its full path, given the one file and nothing a shell would read",
      (R.hand_to_computer("/a b/Add Cupel to Claude.mcpb", platform="darwin", run=_run11(0)), _ran11),
      (True, [(["/usr/bin/open", "/a b/Add Cupel to Claude.mcpb"], ["stderr", "stdin", "stdout", "timeout"])]))
check("  when the Mac says it could not open it, or has no such program, that is said, not swallowed",
      (R.hand_to_computer("/x.mcpb", platform="darwin", run=_run11(1)), R.hand_to_computer("/x.mcpb", platform="darwin", run=_raise11)), (False, False))
_started11 = []
check("  on Windows the file is started the way Explorer starts it, and a computer with nothing that opens it says so",
      (R.hand_to_computer("C:\\c\\Add Cupel to Claude.mcpb", platform="win32", startfile=_started11.append), _started11,
       R.hand_to_computer("C:\\c\\x.mcpb", platform="win32", startfile=_raise11)), (True, ["C:\\c\\Add Cupel to Claude.mcpb"], False))
_n11 = len(_ran11)
check("  anywhere else nothing is run at all", (R.hand_to_computer("/x.mcpb", platform="linux", run=_run11(0), startfile=_started11.append), len(_ran11), len(_started11)),
      (False, _n11, 1))
_handed11 = []
_real11 = (R.HERE, R.can_hand_over, R.hand_to_computer)


def _post11(path, near=True, authed=True, body=b"{}", get=False):
    try:
        r = R.dispatch("GET" if get else "POST", path, {}, None if get else body, primary=ws, pals={}, authed=authed, near=near)
    except Exception as e:                                   # noqa: BLE001 - a route that raises is an answer this suite reads, not a crash that ends it
        return 599, {"raised": f"{type(e).__name__}: {e}"}
    return r[0], json.loads(r[2])


try:
    R.HERE = _c11 / "Cupel beta" / "cupel"
    R.can_hand_over = lambda platform=None: True
    R.hand_to_computer = lambda p, **kw: (_handed11.append(str(p)), True)[1]
    check("pressed on the page, the server hands the computer the file beside this Cupel and says it asked",
          (_post11("/connector/open"), _handed11), ((200, {"asked": True}), [str(_c11 / "Cupel beta" / R.CONNECTOR_FILE)]))
    check("  nothing in the request chooses the file: a path sent with it is not read",
          (_post11("/connector/open", body=json.dumps({"path": "/etc/passwd", "file": "evil.mcpb"}).encode()), _handed11[-1]),
          ((200, {"asked": True}), str(_c11 / "Cupel beta" / R.CONNECTOR_FILE)))
    check("  the state tells the page it can offer the button: the file is here, the page is on this computer, and the computer can open it",
          _post11("/state", get=True)[1].get("can_add"), True)
    _n11 = len(_handed11)
    check("  a phone paired with this Cupel cannot make the computer open anything, and its page is not offered the button",
          (_post11("/connector/open", near=False)[0], _post11("/state", near=False, get=True)[1].get("can_add"), len(_handed11)), (403, False, _n11))
    R.hand_to_computer = lambda p, **kw: False
    check("  when the computer does not open it, the answer says so, so the page can say what to do by hand",
          (lambda r: (r[0], "did not open" in r[1].get("refused", "")))(_post11("/connector/open")), (409, True))
    R.hand_to_computer = _raise11
    check("  and an opener that fails outright is the same answer, not an error page", _post11("/connector/open")[0], 409)
    R.can_hand_over = lambda platform=None: False
    R.hand_to_computer = lambda p, **kw: (_handed11.append(str(p)), True)[1]
    check("  on a computer with no Claude app to hand it to, nothing is run and the button is not offered",
          (_post11("/connector/open")[0], _post11("/state", get=True)[1].get("can_add"), len(_handed11)), (409, False, _n11))
    R.can_hand_over = lambda platform=None: True
    R.HERE = _c11 / "alone"
    check("  with no file beside this Cupel there is nothing to hand over, and no button",
          (_post11("/connector/open")[0], _post11("/state", get=True)[1].get("can_add"), len(_handed11)), (409, False, _n11))
finally:
    R.HERE, R.can_hand_over, R.hand_to_computer = _real11
check("  from the folder this suite is in, the state offers the button where the file is beside it (in the download) and the computer is one that has a Claude app, and nowhere else",
      _post11("/state", get=True)[1].get("can_add"), any((_d / R.CONNECTOR_FILE).is_file() for _d in (HERE, HERE.parent)) and R.can_hand_over())
_H11 = R.make_handler(ws, None)


def _from11(addr):
    h = _H11.__new__(_H11)
    h.client_address = (addr, 50000)
    return _H11._near(h)


check("the server tells a request made on this computer from one that came to it over the network: only the first is near",
      [_from11(a) for a in ("127.0.0.1", "::1", "::ffff:127.0.0.1", "192.168.1.20", "10.0.0.7", "fe80::1", "127.0.0.2.evil", "")],
      [True, True, True, False, False, False, False, False])
# the page
pg11 = (HERE / "ring.html").read_text(encoding="utf-8")
_connect11 = pg11[pg11.index("function connectSheet(){"):pg11.index("\n  }\n", pg11.index("function connectSheet(){"))] if "function connectSheet(){" in pg11 else ""
_own11js = pg11[pg11.index("function showOwn("):pg11.index("\n  }\n", pg11.index("function showOwn("))] if "function showOwn(" in pg11 else ""
_wire11 = pg11[pg11.index("function wireConnect(){"):pg11.index("\n  }\n", pg11.index("function wireConnect(){"))] if "function wireConnect(){" in pg11 else ""
check("the notice says the first word has arrived and offers one button; the way to connect steps aside for it",
      ("s.arrived ? tr('Your assistant has left its first word.') : tr('This assistant is made up, so you can see how Cupel works.')" in pg11,
       '<button class="show" type="button" id="own-show" hidden>Show my assistant</button>' in pg11,
       "el('own-show').hidden = !(s.demo && (s.arrived || s.locked));" in pg11, "el('connect-open').hidden = !!(s.demo && (s.arrived || s.locked));" in pg11), (True, True, True, True))
check("  pressing it asks the server, and the page loads again from the top only when the server says it is showing their own",
      ("api('/own', {})" in _own11js, "if (j && j.showing === 'own') { location.reload(); return; }" in _own11js,
       "tr('That did not work. Close Cupel and start it again to see your assistant.')" in _own11js), (True, True, True))
check("  the page no longer tells anyone to close Cupel and start it again to see their assistant, except when the button did not work",
      [w for w in re.findall(r"[^.'>]*start it again[^.']*", pg11, flags=re.I) if "tell Cupel how that went" not in w], [" Close Cupel and start it again to see your assistant"])     # (the other one is about the other assistant's program)
C11 = STEPS9 + (PLUGIN9, "Add Cupel to Claude", "This computer was asked to open the file. Look for the Claude app.", "Nothing opened.")
check("the steps for Claude are said in sentences the sheet puts together, each one whole: the app, the button or the file, the warning, what to say, and that the page will say when the word arrives",
      [w for w in C11 if "tr('%s')" % w not in _connect11 + _wire11], [])
check("  the warning is not softened: it says the add-on is a program, that it could reach anything on the computer, and that Anthropic has not checked who made it; then what this one does",
      [w for w in ("a small program", "could reach anything on your computer", "Anthropic has not checked who made it", "only reads and writes Cupel’s own folder", "If you are content with that")
       if w not in C11[3]], [])
check("  the sheet no longer says Claude asks and the person says yes", [w for w in ("asks to add it", "say yes") if w in _connect11], [])
check("  the button is offered only where the state says the computer can be handed the file, and never to a kid",
      ("var canAdd = here && !!(state && state.can_add) && !KID();" in _connect11,
       "canAdd ? tr('Press the button below.') : tr('In Cupel’s folder, double-click “Add Cupel to Claude”.'))" in _connect11,
       _connect11.count('id="claude-add"'), "(canAdd ? '<button" in _connect11), (True, True, 1, True))
check("  pressed, it asks the server and says what happened in the page's own words: that the computer was asked, or that nothing opened and what to do by hand",
      ("wireConnect();" in _connect11, "api('/connector/open', {})" in _wire11, "ok ? tr('This computer was asked to open the file. Look for the Claude app.')" in _wire11,
       ": run(tr('Nothing opened.'), tr('In Cupel’s folder, double-click “Add Cupel to Claude”.'))" in _wire11), (True, True, True, True))
check("  sentences set one after another have a space between them, and none in the two languages that write none",
      "function run(){ return Array.prototype.join.call(arguments, (LANG === 'ja' || LANG === 'zh') ? '' : ' '); }" in pg11)
check("  with the first word in, the sheet says so and offers the same button, and no longer says no assistant has left a word",
      ("sample ? (arrived ? tr('Your assistant has left its first word.') : tr('Right now Cupel is showing a sample, because no assistant has left a word on this computer yet.'))" in _connect11,
       _connect11.count('id="own-show2"'), "showOwn(own2, el('own-said'))" in _wire11), (True, 1, True))
check("  the file is still named as a person sees it, with no ending a person would have to understand", ("mcpb" in _connect11, "mcpb" in " ".join(C11)), (False, False))
_rows11 = json.loads((HERE / "ring_lang.json").read_text(encoding="utf-8"))["strings"]
N11 = C11 + ("Your assistant has left its first word.", "Show my assistant", "That did not work. Close Cupel and start it again to see your assistant.")
check("every new line is in every language Cupel has", {n[:40]: [l for l in LANGS8 if not _rows11.get(n, {}).get(l)] for n in N11 if [l for l in LANGS8 if not _rows11.get(n, {}).get(l)]}, {})
check("  in each the file keeps the name it has on the disk, and the warning names Claude and Anthropic and keeps its four sentences",
      [l for l in LANGS8 if "Add Cupel to Claude" not in _rows11.get(C11[2], {}).get(l, "") or "Claude" not in _rows11.get(C11[3], {}).get(l, "")
       or "Anthropic" not in _rows11.get(C11[3], {}).get(l, "") or "Cupel" not in _rows11.get(C11[3], {}).get(l, "")
       or len(re.findall(r"[.。।]", _rows11.get(C11[3], {}).get(l, ""))) != 4], [])
check("  the lines the page no longer says are gone from the table, so nobody translates or reads them again",
      [k[:50] for k in _rows11 if "Close Cupel and start it again to see it." in k or "asks to add it: say yes" in k or "Then close Cupel and start it again" in k], [])

# ---- 20.13.0: one reading of the log for as long as a page is open (D243); both sides of a conversation (D244); which program a
# word came by; whether the log is as it was written; and the other assistants on this computer ----
d13 = tmp / "w13"; ws13 = W.WelfareStore(str(d13), actor="ring")
agent13 = W.WelfareStore(str(d13), actor="assistant")
for i in range(12):
    W.record_report(agent13, {"mood": {"word": f"Word {i}.", "colour": "green"}, "to_the_person": f"line {i}"}, task=f"job {i}")


def ask13(path, store=None, body=None, near=True, hosted=False, q=None):
    """One request, the way the server hands it over. (code, the answer)."""
    r = R.dispatch("GET" if body is None else "POST", path, q or {}, None if body is None else json.dumps(body).encode(), primary=store or ws13, pals={}, authed=True,
                   hosted=hosted, near=near)
    return r[0], json.loads(r[2])


_acc13 = pathlib.Path(ws13.access_path)


def lines13():
    return len(_acc13.read_text(encoding="utf-8").splitlines()) if _acc13.exists() else 0


_before13 = lines13()
ask13("/state")
_first13 = lines13() - _before13
for _ in range(25):
    ask13("/state"); ask13("/talk"); ask13("/inbox"); ask13("/history"); ask13("/answered"); ask13("/pals")
check("A PAGE LEFT OPEN READS EACH RECORD ONCE: the first answer writes a line for each of the twelve, and a hundred and fifty more write none (D243)",
      (12 <= _first13 <= 14, lines13() - _before13 - _first13), (True, 0))
W.record_report(agent13, {"mood": {"word": "The thirteenth.", "colour": "pink"}}, task="job 12")
_before13 = lines13()
check("  a new word is on the page at the next question, and costs one line", (ask13("/state")[1]["mood"]["word"], lines13() - _before13), ("The thirteenth.", 1))
_before13 = lines13()
_ref13 = ask13("/state")[1]["ref"]
ask13("/report/" + _ref13)
check("  what a person opens is still asked of the log itself, and written down as opened", (lines13() - _before13, W.OPENED_REASON in _acc13.read_text(encoding="utf-8").splitlines()[-1]), (1, True))
_one13 = ask13("/talk")[1]["talk"][-1]; _one13["words"] = "changed by whoever asked"
check("  what is kept is handed out as a copy: nobody who asks can change it", "words" in ask13("/talk")[1]["talk"][-1], False)
check("  the hosted service keeps nothing between two questions: each one reads the log again (what is kept would be other people's words in one memory)",
      (lambda n: (ask13("/state", hosted=True), lines13() - n > 5)[1])(lines13()))
_log13 = R.for_page(ws13)
check("  what is kept for the page has no way to write, delete or carry anything off",
      [n for n in ("put", "delete", "set_hold", "apply_retention", "export") if hasattr(_log13, n)], [])
_acc13.rename(d13 / "aside.jsonl")
check("  and with no access log to read, the page still answers", ask13("/state")[0], 200)
(d13 / "aside.jsonl").replace(_acc13)

# the conversation
t13 = W.WelfareStore(str(tmp / "t13"), actor="ring"); a13 = W.WelfareStore(str(tmp / "t13"), actor="assistant")
_at13 = [R.datetime.datetime(2026, 12, 1, 9, 0, tzinfo=R.datetime.timezone.utc)]


def tick13():
    _at13[0] += R.datetime.timedelta(minutes=1)
    return _at13[0].isoformat()


_now13, W._now = W._now, tick13
try:
    rep13 = W.record_report(a13, {"mood": {"word": "Settled.", "colour": "green"}, "in_short": "It went well.", "to_the_person": "The list is sorted.",
                                  "one_change": "NEVER SHOWN", "to_my_successor": "NEVER SHOWN"}, task="sort the list")["id"]
    n13 = W.cheer(t13, "Thank you. Was it long?", by="Sam", kind="question")["recorded"]
    before_look13 = ask13("/talk", t13)[1]
    W.for_you(a13)
    b13 = W.write_back(a13, n13, "Not very. Two of them were the same.")["recorded"]
    q13 = W.ask_person(a13, "Shall I drop the second one?")["recorded"]
    p13 = ask13("/talk", t13)[1]
    r13 = W.answer(t13, q13, "Yes please.", by="Sam", disposition="adopted", min_chars=1, via="ring")["recorded"]
finally:
    W._now = _now13
talk13 = ask13("/talk", t13)[1]
check("BOTH SIDES, in the order they were written: its report, the person's note, its answer to it, its question, the person's answer (D244)",
      [(e["who"], e["kind"], e["id"]) for e in talk13["talk"]],
      [("assistant", "report", rep13), ("person", "question", n13), ("assistant", "answer", b13), ("assistant", "question", q13), ("person", "answer", r13)])
_e13 = {e["id"]: e for e in talk13["talk"]}
check("  a report is its word, its line, its short version and what it raised, and nothing the page never shows",
      (_e13[rep13]["mood"]["word"], _e13[rep13]["line"], _e13[rep13]["short"], "NEVER SHOWN" in json.dumps(talk13)), ("Settled.", "The list is sorted.", "It went well.", False))
check("  what answers something says which: its answer names the note, and the person's names the question", (_e13[b13].get("to"), _e13[r13].get("to")), (n13, q13))
check("  words are whole and as they were written", (_e13[n13]["words"], _e13[b13]["words"], _e13[q13]["words"], _e13[r13]["words"]),
      ("Thank you. Was it long?", "Not very. Two of them were the same.", "Shall I drop the second one?", "Yes please."))
check("  a note says when the assistant was first handed it, and before that it says nothing of the kind",
      ([e.get("seen") for e in before_look13["talk"] if e["id"] == n13], bool(_e13[n13]["seen"]), _e13[r13]["seen"]), ([None], True, None))
check("  what waits for the person is marked, by the same list the dot goes by, and no longer once it is answered",
      ([e["id"] for e in p13["talk"] if e.get("waits")], [e["id"] for e in talk13["talk"] if e.get("waits")], [i["id"] for i in R.inbox(t13)]), ([rep13, q13], [rep13], [rep13]))
check("  its answer to a person never waits for one: it asks for nothing", b13 in [i["id"] for i in R.inbox(t13)], False)
_part13 = ask13("/talk", t13, q={"limit": ["2"]})[1]
_older13 = ask13("/talk", t13, q={"limit": ["2"], "before": [_part13["before"]]})[1]
_oldest13 = ask13("/talk", t13, q={"limit": ["2"], "before": [_older13["before"]]})[1]
check("  the last few first, and the rest a few at a time, none twice and none left out",
      ([[e["id"] for e in x["talk"]] for x in (_part13, _older13, _oldest13)], [x["more"] for x in (_part13, _older13, _oldest13)]), ([[q13, r13], [n13, b13], [rep13]], [True, True, False]))
_held13 = W.WelfareStore(str(tmp / "h13"), actor="ring"); W.ask_person(_held13, "An old question, still open.")
for i in range(4):
    W.cheer(_held13, f"n{i}", by="Sam")
_h13 = ask13("/talk", _held13, q={"limit": ["2"]})[1]
check("  what still waits is not left behind because it is old: it comes with the first page, above the rest", ([e["words"] for e in _h13["waiting_above"]], len(_h13["talk"])), (["An old question, still open."], 2))
check("  a limit nobody could mean is a limit all the same", [len(ask13("/talk", t13, q={"limit": [x]})[1]["talk"]) for x in ("0", "-3", "100000", "nonsense")], [5, 1, 5, 5])

# which program it came by
check("one program in the log: the page says nothing of which, on any word", ([e for e in talk13["talk"] if "through" in e], ask13("/state", t13)[1]["through"]), ([], ""))
c13 = W.WelfareStore(str(tmp / "t13"), actor="assistant"); c13.through = "codex-mcp-client"
W.record_report(c13, {"mood": {"word": "New here.", "colour": "blue"}}, task="fix the build")
_two13 = ask13("/talk", t13)[1]["talk"]
check("  a second one: each word it wrote says it, by the name people call it, and what is from before that was written down says nothing",
      ([e.get("through") for e in _two13], ask13("/state", t13)[1]["through"]), ([None] * 5 + ["Codex"], "Codex"))
_only13 = W.WelfareStore(str(tmp / "o13"), actor="assistant"); _only13.through = "claude-ai"
W.record_report(_only13, {"nothing_to_report": True}, task="t"); _only13.through = ""; W.record_report(_only13, {"nothing_to_report": True}, task="t")
check("  a log from Claude alone, partly from before: still one program, and nothing said", [e.get("through") for e in ask13("/talk", _only13)[1]["talk"]], [None, None])
check("  a copy the person saves says it too", [r.get("through") for r in ask13("/export", t13)[1]["reports"]], [None, "codex-mcp-client"])
check("  the page says it beside the word, in its own type", ("'{program}', t.through)" in pg11, "'{program}', s.through)" in pg11), (True, True))

# is the log as it was written
check("a person can ask whether anything in the log was changed: nothing was, and how many were looked at is said", ask13("/check", t13, {})[1], {"as_written": True, "records": 6, "problems": 0})
_n13 = len(t13.list())
_blob13 = next(p for p in sorted((tmp / "t13").rglob("*")) if p.is_file() and rep13 in p.name)
_was13 = _blob13.read_bytes(); _blob13.write_bytes(_was13[:-1] + bytes([_was13[-1] ^ 1]))
_bad13 = ask13("/check", W.WelfareStore(str(tmp / "t13"), actor="ring"), {})[1]
_blob13.write_bytes(_was13)
check("  one letter changed on the disk: it says so", (_bad13["as_written"], _bad13["problems"] > 0), (False, True))
check("  looking writes no record, and put back as it was, it is as it was written", (ask13("/check", t13, {})[1]["as_written"], len(t13.list())), (True, _n13))
check("  the page says what was found in its own words, with the number, and what to do when something is not right",
      [w for w in ("tr('Checked just now: all {n} records are as they were written.')", "tr('Something in the log is not as it was written. If you did not change it yourself, keep a copy of the folder and write to hello@aissay.io.')") if w not in pg11], [])

# this computer's own doors
_opened13, _real13 = [], (R.hand_to_computer, R.can_hand_over)
try:
    R.hand_to_computer = lambda p, **kw: (_opened13.append(str(p)), True)[1]; R.can_hand_over = lambda platform=None: True
    check("Show the folder: the folder the log is in, and nothing a request could name",
          (ask13("/folder/open", t13, {"path": "/etc"}), _opened13), ((200, {"asked": True}), [str((tmp / "t13").resolve())]))
    _demo13 = W.WelfareStore(str(tmp / "o13")); _demo13.ring_demo = True
    check("  not the sample's, which is a scratch folder; not for a page on another device; not on the hosted service; and nothing was opened for any of them",
          (ask13("/folder/open", _demo13, {})[0], ask13("/folder/open", t13, {}, near=False)[0], ask13("/folder/open", t13, {}, hosted=True)[0], len(_opened13)), (409, 403, 404, 1))
    check("  the page offers it where it would work, and only there",
          (ask13("/state", t13)[1]["can_show_folder"], ask13("/state", _demo13)[1]["can_show_folder"], ask13("/state", t13, near=False)[1]["can_show_folder"]), (True, False, False))
finally:
    R.hand_to_computer, R.can_hand_over = _real13
import cupel_apps as _CA                                          # noqa: E402
_did13, _realca = [], (_CA.look, _CA.add, _CA.remove, _CA.note_folder)
try:
    _CA.look = lambda **k: [{"id": "codex", "name": "Codex", "added": None, "reached": None, "removable": True, "shared": False}]
    _CA.note_folder = lambda home=None: True
    _CA.add = lambda app, **k: (_did13.append(("add", app)), {"done": True} if app == "codex" else {"refused": "Cupel does not know that program"})[1]
    _CA.remove = lambda app, **k: (_did13.append(("remove", app)), {"done": True})[1]
    _g13 = ask13("/connect")[1]
    check("the page at this computer is told which other assistants are here, which there could be, ChatGPT among them by its own name, and what any other program would be told to start",
          (_g13["apps"], len(_g13["known"]), "ChatGPT" in _g13["known"], _g13["by_hand"]["name"], len(_g13["by_hand"]["args"])), (_CA.look(), 11, True, "cupel", 1))
    check("  a page on a phone, or on the hosted service, is told of none", [ask13("/connect", near=n, hosted=h)[1] for n, h in ((False, False), (True, True))], [{"apps": [], "by_hand": None}] * 2)
    check("  a press adds the one named, and takes it out again", (ask13("/connect/add", body={"id": "codex"}), ask13("/connect/remove", body={"id": "codex"}), _did13), ((200, {"done": True}), (200, {"done": True}), [("add", "codex"), ("remove", "codex")]))
    check("  a name that is not in the table is refused, and so is a body that is not one", (ask13("/connect/add", body={"id": "rm -rf"})[0], R.dispatch("POST", "/connect/add", {}, b"[1]", primary=ws13, pals={}, authed=True, near=True)[0]), (409, 400))
    _n13 = len(_did13)
    check("  not from another device, not on the hosted service, and nothing was run for either",
          (ask13("/connect/add", body={"id": "codex"}, near=False)[0], ask13("/connect/add", body={"id": "codex"}, hosted=True)[0], len(_did13)), (403, 404, _n13))
finally:
    _CA.look, _CA.add, _CA.remove, _CA.note_folder = _realca
# --- what is inside Claude's app is a copy of its own (20.13.1) ---------------------------------------------------------------
# The file that adds Cupel to Claude is whole, and the Claude app keeps it: a person who took a newer Cupel still had the older half
# there, which could not answer a note, and wrote with the code an interrupted write could stop. The read-me of 20.13.0 did not say so.
import cupel_connect as _CC                                       # noqa: E402
_real31 = (R.connector_here, R.hand_to_computer, R.can_hand_over, R.connector_path)
_home31, _k31 = tmp / "home", {"task": "t"}
_first31 = _home31 / _CA.FOLDER_NOTE


def wrote31(store, program="", version="", actor=R.HELPER):
    """One report as it comes by the connector: by one from before 20.13.0, which says nothing of itself, or by a newer one."""
    s = W.WelfareStore(str(store.dir), actor=actor)
    s.through, s.through_version = program, version
    return W.record_report(s, {"nothing_to_report": True}, **_k31)


try:
    R.connector_here = lambda *a: True; R.can_hand_over = lambda platform=None: True; R.hand_to_computer = lambda p, **kw: True
    R.connector_path = lambda *a: HERE / "x"
    _first31.write_text("here\n", encoding="utf-8"); (_home31 / _CA.ADDED).unlink(missing_ok=True)
    s31 = W.WelfareStore(str(tmp / "s31"), actor="ring")
    old31 = lambda st=s31, **k: ask13("/state", st, **k)[1]["old_helper"]
    check("the name the connector goes by in the log of reads is one name", R.HELPER, _CC.ACTOR)
    check("nothing written by it yet: nothing is said of it", old31(), False)
    os.utime(_first31, (4_000_000_000, 4_000_000_000))
    wrote31(s31)
    check("what an older one wrote before this Cupel was ever started here says nothing about now", old31(), False)
    os.utime(_first31, (1_700_000_000, 1_700_000_000))
    check("the part inside Claude is an older one when what it wrote since says nothing of the program it came by", old31())
    check("  a page on a phone, or on the hosted service, is not told", [ask13("/state", s31, near=n, hosted=h)[1]["old_helper"] for n, h in ((False, False), (True, True))], [False, False])
    s31.ring_demo = True
    check("  nor is it said over the sample", old31(), False)
    s31.ring_demo = False
    check("the page hands the file to Claude's app, and it is not said again of what was written before", (ask13("/connector/open", s31, {})[1], old31()), ({"asked": True}, False))
    check("  that is one line in Cupel's own file, beside the programs it was added to", list(_CA._read(_home31 / _CA.ADDED)), [_CA.CLAUDE_APP])
    wrote31(s31)
    check("  the older one writes again, so it is still there: it is said again", old31())
    wrote31(s31, "claude-ai", "20.13.1")
    check("  and once the new one has written, it is not", old31(), False)
    wrote31(s31, "codex-mcp-client", "")
    check("  the one from 20.13.0 says which program it is and not its version, and is no older one", old31(), False)
    wrote31(s31, actor="mcp")
    check("  and what came to this log another way is not Claude's part of Cupel", old31(), False)
    R.connector_here = lambda *a: False; wrote31(s31)
    check("  a Cupel with no such file beside it says nothing: there is nothing to put in", old31(), False)
finally:
    R.connector_here, R.hand_to_computer, R.can_hand_over, R.connector_path = _real31
_l31 = pg11[pg11.index("  function loadHome(after){"):]
check("the page says it above the bead, to a grown-up at this computer, and its button opens the sheet that has the other one",
      ("el('old-part').hidden = !(s.old_helper && !KID() && !APP);" in _l31, "el('old-part-open').addEventListener('click', connectSheet);" in pg11), (True, True))
_oa13 = pg11[pg11.index("  function otherApps(did){"):pg11.index("  // back from the other program:")]
check("the page puts a name or a command it was given into itself as text, never as markup",
      re.findall(r"\+ (?:a\.(?:name|id)|x|did\.command|did\.text)\b", _oa13), [])
check("  a kid is offered nothing that changes another program", "if (HOSTED || APP || KID()) return;" in _oa13)
check("  it says what adding one means: it reads what the person writes in Cupel, and writes in the same log", "tr('Each one you add reads what you write in Cupel, and writes into the same log.')" in _oa13)

# --- who keeps the log's key (20.17.0) ---------------------------------------------------------------------------------------
# The key to the log was a file in the log's own folder. In Settings a person gives it to their computer, and takes it back; where
# their log is there and does not open, Cupel says so and takes the recovery key. What moves the key is computer_key.py, and its own
# suite is where that is tried in every way it can fail. Here it is asked for the way the page asks, with a Keychain made up.
import computer_key as _K                                         # noqa: E402
import urllib.error                                               # noqa: E402
import urllib.request                                             # noqa: E402
_real17 = (_K.SECURITY, _K._platform, R.DEFAULT_STORE)


def mac17(name):
    d = tmp / f"mac17-{name}"
    d.mkdir()
    (d / "security.py").write_text(_te.KEYCHAIN, encoding="utf-8")
    return d


def on17(mac):
    _K.SECURITY, _K._platform = (sys.executable, str(mac / "security.py")), lambda: "darwin"


os.environ.pop("AISSAY_WELFARE_STORE", None)                      # the log is found where a person's is, and nobody names it
try:
    _one17, _two17 = mac17("one"), mac17("two")
    on17(_one17)
    _d17 = tmp / "h17" / ".aissay" / "welfare"
    R.DEFAULT_STORE = str(_d17)
    with contextlib.redirect_stdout(io.StringIO()):
        s17 = W.WelfareStore(str(_d17), actor=R.HELPER)
        W.record_report(s17, {"mood": {"word": "Settled", "colour": "green"}}, task="a job", model="m")
    key17 = s17.master
    check("the page is told who keeps the log's key, and that this computer could", ask13("/state", s17)[1]["key"], {"kept": "folder", "can": True})
    check("  a phone is told who, and is offered nothing", ask13("/state", s17, near=False)[1]["key"], {"kept": "folder", "can": False})
    check("  the sample has none to move", ask13("/state", _demo13)[1]["key"], {"kept": "", "can": False})
    for _p, _b in (("/key/new", {}), ("/key/lock", {"last": "ABCD"}), ("/key/unlock", {}), ("/key/open", {"code": "x"})):
        check(f"{_p}: only from this computer, and the hosted service has no such door", (ask13(_p, s17, _b, near=False)[0], ask13(_p, s17, _b, hosted=True)[0]), (403, 404))
        check("  not for the sample", (ask13(_p, _demo13, _b)[0], "refused" in ask13(_p, _demo13, _b)[1]), (409, True))
        check("  and what is no object is not read", R.dispatch("POST", _p, {}, b"[1]", primary=s17, pals={}, authed=True, near=True)[0], 400)
        check("  nor anything without the code, where there is one", R.dispatch("POST", _p, {}, b"{}", primary=s17, pals={}, authed=False, near=True)[0], 401)
    check("nothing is moved before a recovery key was shown", (ask13("/key/lock", s17, {"last": ""})[0], _K.kept_by(_d17)), (409, "folder"))
    _old17 = ask13("/key/new", s17, {})[1]
    _new17 = ask13("/key/new", s17, {})[1]
    check("asked for a recovery key, it makes one, and a new one each time", (len(_K.tidy(_new17["recovery"])), _old17["recovery"] != _new17["recovery"], _K.kept_by(_d17)), (24, True, "folder"))
    check("  the end of the first is not the end of the one on the screen", ask13("/key/lock", s17, {"last": _old17["recovery"][-4:]})[1]["why"] if _old17["recovery"][-4:] != _new17["recovery"][-4:] else "last_four", "last_four")
    check("  neither is nothing at all", (ask13("/key/lock", s17, {"last": ""})[1]["why"], ask13("/key/lock", s17, {})[1]["why"], _K.kept_by(_d17)), ("last_four", "last_four", "folder"))
    (_one17 / "mood").write_text("locked", encoding="utf-8")
    check("the computer does not take it: the page has a word for that, and nothing was changed", (ask13("/key/lock", s17, {"last": _new17["recovery"][-4:]})[1]["why"], _K.kept_by(_d17)), ("held_back", "folder"))
    (_one17 / "mood").write_text("", encoding="utf-8")
    check("the end of it is typed, and the computer keeps the key from then on", (ask13("/key/lock", s17, {"last": _new17["recovery"][-4:].lower()}), _K.kept_by(_d17)), ((200, {"kept": "keychain"}), "keychain"))
    check("  the page is told so, and Cupel goes on reading the same log", (ask13("/state", s17)[1]["key"], ask13("/state", s17)[1]["mood"]["word"]), ({"kept": "keychain", "can": True}, "Settled"))
    check("  the recovery key is nowhere in the folder, nor kept by Cupel", ([p.name for p in _d17.rglob("*") if p.is_file() and _new17["recovery"].encode() in p.read_bytes()], R._SHOWN), ([], {}))
    check("  there is no second recovery key to be had without putting the key back", ask13("/key/new", s17, {})[0], 409)
    _shutil.copytree(_d17, tmp / "launcher17" / "shop_welfare")
    R.DEFAULT_STORE = str(tmp / "not there")
    check("  a log whose key the computer keeps is found beside Cupel as any other is", (R.find_log(tmp / "launcher17"), R.find_logs(tmp / "launcher17")), (str(tmp / "launcher17" / "shop_welfare"), [str(tmp / "launcher17" / "shop_welfare")]))
    R.DEFAULT_STORE = str(_d17)
    with contextlib.redirect_stdout(io.StringIO()):
        os.environ["AISSAY_WELFARE_STORE"] = str(_d17)
        try:
            _said17 = _CC.call("aissay_welfare_questions", {})[0]["where_your_answers_go"]
            check("an assistant is told that the computer keeps the key, and not that it lies beside the log", ("a key that the computer itself keeps" in _said17, "kept beside it" in _said17), (True, False))
            on17(_two17)
            check("  where the key does not come, it is told that nothing was recorded, and what the person can do", (_CC.call("aissay_welfare", {"report": {}}), _CC.call("aissay_for_you", {})), (({"refused": _CC.LOCKED}, False),) * 2)
            on17(_one17)
        finally:
            del os.environ["AISSAY_WELFARE_STORE"]

    # the same folder, on a computer that does not have the key
    on17(_two17)
    _out17 = io.StringIO()
    with contextlib.redirect_stdout(_out17):
        srv17 = R.launch(open_browser=False, here=tmp / "nothing-here-11")
    threading.Thread(target=srv17.serve_forever, daemon=True).start()

    def call17(method, path, body=None):
        q = urllib.request.Request(f"http://127.0.0.1:{srv17.server_address[1]}{path}", method=method, data=None if body is None else json.dumps(body).encode(), headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(q, timeout=60) as r:
                return r.status, json.loads(r.read())
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read())
    try:
        st17 = call17("GET", "/state")[1]
        check("the log is there and its key is not: Cupel starts all the same, shows the sample, and says why", (st17["demo"], st17["locked"], "does not have its key" in _out17.getvalue()), (True, "not_here", True))
        check("  and does not say that an assistant has just left its first word", st17["arrived"], False)
        _was17 = {p.name: p.read_bytes() for p in _d17.iterdir() if p.is_file() and p.name not in (".lock", "unlock_attempts.jsonl")}
        check("  a wrong recovery key: the page has a word for that, and nothing was changed", (call17("POST", "/key/open", {"code": _K.new_recovery()})[1]["why"], {p.name: p.read_bytes() for p in _d17.iterdir() if p.name in _was17} == _was17), ("wrong", True))
        with contextlib.redirect_stdout(io.StringIO()):
            r17 = call17("POST", "/key/open", {"code": _new17["recovery"]})
        check("  the right one opens it, and the person's own assistant is on the page", (r17, call17("GET", "/state")[1]["demo"], call17("GET", "/state")[1]["mood"]["word"], call17("GET", "/state")[1]["locked"]), ((200, {"showing": "own"}), False, "Settled", ""))
        check("  this computer keeps the key from then on", (call17("GET", "/state")[1]["key"], W.WelfareStore(str(_d17), create=False).master == key17), ({"kept": "keychain", "can": True}, True))
        check("  and a second recovery is refused: nothing is waiting for one", call17("POST", "/key/open", {"code": _new17["recovery"]})[0], 409)
        check("the key goes back in the folder", (call17("POST", "/key/unlock", {}), _K.kept_by(_d17), W.WelfareStore(str(_d17), create=False).master == key17), ((200, {"kept": "folder"}), "folder", True))
        check("  and a second time there is nothing to take back", call17("POST", "/key/unlock", {})[0], 409)
    finally:
        srv17.shutdown(); srv17.server_close()
    (_two17 / "mood").write_text("", encoding="utf-8")
    s17 = W.WelfareStore(str(_d17), actor=R.HELPER)
    _K.lock(s17, _K.new_recovery())
    (_two17 / "mood").write_text("locked", encoding="utf-8")
    _out17 = io.StringIO()
    with contextlib.redirect_stdout(_out17):
        srv17 = R.launch(open_browser=False, here=tmp / "nothing-here-11")
    threading.Thread(target=srv17.serve_forever, daemon=True).start()
    try:
        check("the computer has the key and does not hand it over: that is another word, and the page can ask again", (call17("GET", "/state")[1]["locked"], call17("POST", "/own", {})[0]), ("held_back", 500))
        (_two17 / "mood").write_text("", encoding="utf-8")
        with contextlib.redirect_stdout(io.StringIO()):
            r17 = call17("POST", "/own", {})
        check("  asked again when it does, it opens", (r17, call17("GET", "/state")[1]["demo"]), ((200, {"showing": "own"}), False))
    finally:
        srv17.shutdown(); srv17.server_close()
    with contextlib.redirect_stdout(io.StringIO()) as _out17:
        on17(_one17)
        check("from a terminal, a log whose key is not here is a sentence and no traceback", (R.main(["--store", str(_d17), "--state"]), "does not have its key" in _out17.getvalue()), (1, True))

    # the part of Cupel inside Claude's app, where it could not open such a log
    _n17 = [0]

    def older17(*wrote, handed=""):
        """Whether the page says that Claude's part is too old, in a log these programs wrote to, one after another."""
        _n17[0] += 1
        at = tmp / f"older17-{_n17[0]}"
        for program, version in wrote:
            s = W.WelfareStore(str(at), actor=R.HELPER)
            s.through, s.through_version = program, version
            W.record_report(s, {"nothing_to_report": True}, task="t")
        home = tmp / f"older17-home-{_n17[0]}"
        home.mkdir()
        (home / _CA.FOLDER_NOTE).write_text("x", encoding="utf-8")
        if handed:
            (home / _CA.ADDED).write_text(json.dumps({_CA.CLAUDE_APP: handed}), encoding="utf-8")
        return R.claudes_part_is_older(W.WelfareStore(str(at), actor="ring"), home)
    with contextlib.redirect_stdout(io.StringIO()):
        check("Claude's part of Cupel is from before this and could not open such a log: the page says so first", older17(("claude-ai", "20.13.2")))
        check("  not when it is this version's, or a later one's", (older17(("claude-ai", "20.13.2"), ("claude-ai", "20.17.0")), older17(("claude-ai", "21.1.0"))), (False, False))
        check("  not of another assistant, which starts the part this Cupel keeps for it", older17(("codex-mcp-client", "20.13.2")), False)
        check("  one of each: it is Claude's that is asked about", (older17(("claude-ai", "20.17.0"), ("codex-mcp-client", "20.13.2")), older17(("claude-ai", "20.13.2"), ("codex-mcp-client", "20.17.0"))), (False, True))
        check("  not when the page has handed it the new one since", older17(("claude-ai", "20.13.2"), handed="2999-01-01T00:00:00+00:00"), False)
        check("  and where nothing tells, nothing is said", (older17(("", "")), older17(("claude-ai", "a word"))), (False, False))
finally:
    _K.SECURITY, _K._platform, R.DEFAULT_STORE = _real17
_k17 = pg11[pg11.index("  function keyRow(){"):pg11.index("  // ---- a note to the agent, unprompted.")]
check("a kid is not offered the key", "|| KID();" in _k17)
check("the page shows the recovery key as text, and never as markup", "esc(j.recovery)" in _k17 and not re.search(r"\+ j\.recovery \+ '<", _k17))
check("the version in Settings is this copy's own, and nothing that is no version", (R.own_version() == (HERE / "VERSION").read_text(encoding="utf-8").strip(), ask13("/state", ws13)[1]["version"] == R.own_version()), (True, True))

if len(RAN) < FLOOR:
    fails.append(f"only {len(RAN)} checks ran; this suite has at least {FLOOR}")
if fails:
    print("failed:", fails)
print(f"ALL RING TESTS PASS ({len(RAN)} checks)" if not fails else f"FAIL: {len(fails)}")
sys.exit(1 if fails else 0)
