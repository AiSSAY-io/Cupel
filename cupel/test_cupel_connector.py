# Copyright © 2026 AiSSAY, Inc. All rights reserved.
# Use is governed by the LICENSE file that ships with this copy.
"""
test_cupel_connector.py — Cupel's connector for Claude, the half that is Node,
run for real: `cupel_connector.cjs` is started the way Claude's desktop app
starts it and spoken to over its standard input and output, one line of JSON
at a time, by this suite and nothing else.

What is held:

  - THE HANDSHAKE. It answers `initialize` in each of the four versions of the
    protocol it speaks, offers its newest to a client that asks for one it
    does not have, and answers "no such method" to `server/discover`: that
    answer is what makes a newer client fall back to the handshake.
  - THE TOOLS ARE THE TABLE'S, word for word.
  - BEFORE CUPEL HAS EVER BEEN STARTED there is no Python to run the helper
    on. It says so in the table's plain words and makes nothing.
  - AFTER, a report sent through it is in the log the page reads, by the
    page's own rule, with every character as sent.
  - NOTHING BUT ANSWERS ON THE ANSWER LINE. Whatever the helper does (stops,
    hangs, says something that is not an answer), the reply is plain words,
    never a traceback, and the program goes on answering.
  - IT ENDS WHEN ITS INPUT ENDS, and leaves nothing running and nothing
    written outside the person's own AiSSAY folder.
  - THE NEWEST CUPEL ANSWERS. What Claude keeps is a copy. Where a newer
    Cupel has been started on this computer, that one's helper answers; an
    older one's, or one that is not there any more, does not. On a Mac
    nothing in the newer Cupel's own folder is opened.

Needs Node 18 or newer on the PATH, which is how Claude's app runs it. Without
one the suite says SKIP and why; it never reports a pass it did not run. The
Python half is held by test_cupel_connect.py, which needs no Node.

Run: python3 test_cupel_connector.py
"""
import json, os, pathlib, shutil, subprocess, sys, tempfile, time

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import testenv as _te                                         # noqa: E402
# THIS SUITE STARTS PROGRAMS AS CHILD PROCESSES. A declaration that executes —
# `static_check` rule 11 looks for this call.
_te.require_child_execution("test_cupel_connector")
FLOOR = 84
RAN, fails = [], []


def check(name, got, want=True):
    RAN.append(name)
    if got != want:
        fails.append(name)
        print(f" FAIL {name}: got {got!r} want {want!r}")


NODE, NODE_SAYS = _te.node_here()
if NODE is None:
    print(f"SKIP test_cupel_connector.py — {NODE_SAYS}, so the Node half of Cupel's connector cannot be run here. "
          "The Python half is still held by test_cupel_connect.py.")
    raise SystemExit(0)

for _k in [k for k in os.environ if k.startswith("AISSAY_") or k.startswith("CUPEL_")]:
    os.environ.pop(_k)
import cupel_connect as C                                      # noqa: E402
import cupel_start as S                                        # noqa: E402

tmp = pathlib.Path(tempfile.mkdtemp(prefix="cupel_connector_"))
T = json.loads((HERE / "cupel_tools.json").read_text(encoding="utf-8"))
VERSION = (HERE / "VERSION").read_text(encoding="utf-8").strip()
SERVER = str(HERE / C.SERVER_FILE)


class Peer(_te.StdioPeer):
    """Stands where Claude's app stands: starts the program in a home folder, and a working folder, the suite owns."""

    def __init__(self, home, env=None):
        self.home = pathlib.Path(home)
        self.cwd = tmp / ("cwd-" + self.home.name)
        self.cwd.mkdir(exist_ok=True)
        super().__init__([NODE, SERVER], _te.bare_env(home, **(env or {})), self.cwd)


def script(name, code):
    """A stand-in for a Python: a program that is run in its place, and does what `code` says."""
    return _te.stand_in(tmp, name, code)


def beating(f, for_=0.8):
    """Whether something is still writing to this file: how a program that is meant to have been stopped is asked, on any
    computer, whether it was. (A process's number answers that differently on each.)"""
    was = f.read_text(encoding="utf-8") if f.exists() else ""
    time.sleep(for_)
    return (f.read_text(encoding="utf-8") if f.exists() else "") != was


HANDSHAKE = {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "test_cupel_connector", "version": "0"}}

# --- the handshake -------------------------------------------------------------------------------------
home = tmp / "home"; home.mkdir()
a = Peer(home)
r = a.ask("initialize", HANDSHAKE)
init = r.get("result") or {}
check("it answers the handshake in the version it was asked in, and says who it is: Cupel, at this release",
      (r.get("jsonrpc"), r.get("id"), init.get("protocolVersion"), init.get("serverInfo")),
      ("2.0", 1, "2025-06-18", {"name": "cupel", "title": "Cupel", "version": VERSION}))
check("  it offers tools and nothing else: no prompts, no resources, nothing it would then have to say no to",
      init.get("capabilities"), {"tools": {"listChanged": False}})
check("  what it tells the assistant is the table's own instructions, to the letter", init.get("instructions"), T["instructions"])
a.send({"jsonrpc": "2.0", "method": "notifications/initialized"})
a.send({"jsonrpc": "2.0", "id": "after-the-notification", "method": "ping"})
check("  a notification is owed no reply and gets none: the very next line it writes is the answer to the next question",
      a.line(), {"jsonrpc": "2.0", "id": "after-the-notification", "result": {}})
_ver = {}
for v in ("2025-11-25", "2025-06-18", "2025-03-26", "2024-11-05", "2026-07-28", "1999-01-01", ""):
    _ver[v] = (a.ask("initialize", {**HANDSHAKE, "protocolVersion": v}).get("result") or {}).get("protocolVersion")
check("each of the four versions it speaks is answered in kind",
      [_ver[v] for v in ("2025-11-25", "2025-06-18", "2025-03-26", "2024-11-05")], ["2025-11-25", "2025-06-18", "2025-03-26", "2024-11-05"])
check("  a client that asks for one it does not speak, newer or older or none, is offered its newest, and may take it or leave",
      [_ver[v] for v in ("2026-07-28", "1999-01-01", "")], ["2025-11-25"] * 3)
d = a.ask("server/discover", {"protocolVersion": "2026-07-28"})
check("a newer client's first question, server/discover, is answered 'no such method': the answer that sends it back to the handshake",
      ((d.get("error") or {}).get("code"), "result" in d), (-32601, False))
check("  so is anything else it does not do: resources, prompts, a method nobody has",
      [(a.ask(m).get("error") or {}).get("code") for m in ("resources/list", "prompts/list", "resources/templates/list", "logging/setLevel", "no/such")], [-32601] * 5)
a.send({"jsonrpc": "2.0", "method": "no/such/notification", "params": {"x": 1}})
a.send({"jsonrpc": "2.0", "method": "notifications/cancelled", "params": {"requestId": 99}})
check("  a notification it has never heard of is let pass without a word", a.ask("ping").get("result"), {})

# --- the tools are the table's --------------------------------------------------------------------------
tl = (a.ask("tools/list").get("result") or {}).get("tools") or []
check("it lists the table's tools, in the table's order", [t.get("name") for t in tl], [t["name"] for t in T["tools"]])
check("  each with the table's title, description and shape for its arguments, to the letter",
      [(t.get("title"), t.get("description"), t.get("inputSchema")) for t in tl], [(t["title"], t["description"], t["input"]) for t in T["tools"]])
check("  each says whether it only reads, that it deletes nothing, and that it reaches nothing outside this computer",
      [t.get("annotations") for t in tl],
      [{"title": t["title"], "readOnlyHint": t["read_only"], "destructiveHint": False, "openWorldHint": False} for t in T["tools"]])
check("  and carries nothing else", sorted({k for t in tl for k in t}), ["annotations", "description", "inputSchema", "name", "title"])
tl2 = a.ask("tools/list", {"cursor": "anything"})
check("  the list is one page: asked for more, it gives the same and names no next page", ((tl2.get("result") or {}).get("tools") == tl, "nextCursor" in (tl2.get("result") or {})), (True, False))

# --- before Cupel has ever been started ----------------------------------------------------------------
q0, e0, raw0 = a.tool("aissay_welfare_questions", {"task": "a first job"})
check("BEFORE CUPEL HAS EVER BEEN STARTED: a tool call is answered in the table's plain words, as something that did not happen",
      (q0, e0, raw0.get("result", {}).get("content", [{}])[0].get("type")), (T["not_ready"], True, "text"))
w0, ew0, _ = a.tool("aissay_welfare", {"report": {"in_short": "fine"}, "task": "a first job"})
check("  a report sent then is not recorded, and the answer says so", (w0, ew0, "nothing was recorded" in str(w0)), (T["not_ready"], True, True))
check("  and nothing at all was made in the person's home folder", sorted(p.name for p in home.iterdir()), [])
(home / ".aissay").mkdir()
(home / ".aissay" / S.PYTHON_NOTE).write_text(str(tmp / "a-python-that-was-removed"), encoding="utf-8")
check("  a note that names a Python no longer there is the same case: not ready, and the one thing to do", a.tool("aissay_for_you")[:2], (T["not_ready"], True))

# --- after: the starter's note, and a report that reaches the log the page reads -----------------------
check("the starter leaves its note where this program looks for it", S.note_python(sys.executable, home / ".aissay"), True)
q1, e1, _ = a.tool("aissay_welfare_questions", {"task": "a first job", "model": "claude-test"})
check("AFTER CUPEL HAS BEEN STARTED ONCE (no restart of this program): the questions are given, whole",
      (e1, isinstance(q1, dict) and q1.get("asked"), isinstance(q1, dict) and len(q1.get("questions") or {}) >= 25), (False, True, True))
check("  reading them made no log", (home / ".aissay" / "welfare").exists(), False)
LINE = "Merci — “clear brief”. 一つだけ: the last table was an image. \U0001F33F"
w1, ew1, _ = a.tool("aissay_welfare", {"report": {"mood": {"word": "静かな満足", "colour": "green"}, "to_the_person": LINE, "model": "claude-test"}, "task": "tâche n° 1"})
check("a report is recorded through it, and the answer is the helper's own", (ew1, isinstance(w1, dict) and w1.get("recorded"), isinstance(w1, dict) and w1.get("first_report")), (False, True, True))
_see = subprocess.run([sys.executable, "-c", "import json, ring as R, welfare as W\nlog = R.find_log(here='/nowhere')\nst = R.ring_state(W.WelfareStore(log, create=False))\n"
                       "print(json.dumps({'log': log, 'mood': st.get('mood'), 'line': st.get('line'), 'task': st.get('task')}))"],
                      cwd=str(HERE), env=_te.bare_env(home), capture_output=True, text=True, timeout=120)
seen = json.loads(_see.stdout) if _see.stdout.strip() else {}
check("  IT IS IN THE LOG THE PAGE READS: another program, in the same home, finds the log by the page's own rule",
      seen.get("log"), str(home / ".aissay" / "welfare"))
check("  and reads the word, the colour, the line and the job's name exactly as sent: every character, in every script, and one outside the basic plane",
      (seen.get("mood"), seen.get("line"), seen.get("task")), ({"word": "静かな満足", "colour": "green"}, LINE, "tâche n° 1"))
f1, ef1, _ = a.tool("aissay_for_you")
check("a tool that takes no arguments is called with none", (ef1, isinstance(f1, dict) and "note" in f1), (False, True))
f2, ef2, _ = a.tool("aissay_for_you", {})
check("  or with an empty object, the same", (ef2, isinstance(f2, dict) and "note" in f2), (False, True))
BIG = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 200 200">' + "".join(f'<circle cx="{i % 200}" cy="{(i * 7) % 200}" r="3" fill="var(--c)"/>' for i in range(420)) + "</svg>"
p1, ep1, _ = a.tool("aissay_portrait", {"svg": BIG, "title": "a field of dots"})
check("a drawing near the size limit goes through whole", (20000 < len(BIG) <= 24 * 1024, ep1, isinstance(p1, dict) and bool(p1.get("recorded"))), (True, False, True))
x1, ex1, _ = a.tool("aissay_welfare", {"report": "not an object"})
check("a call the helper says is a mistake comes back marked as one, in the helper's words", (ex1, isinstance(x1, dict) and "report" in str(x1.get("error"))), (True, True))
x2, ex2, _ = a.tool("aissay_poke", {"text": "x" * 400})
check("  a call the layer answers no to is not a mistake: the refusal and its reason, unmarked", (ex2, isinstance(x2, dict) and "refused" in x2), (False, True))

# --- what is not a tool call --------------------------------------------------------------------------
u = a.ask("tools/call", {"name": "aissay_start_run", "arguments": {}})
check("a tool it does not have is refused by the protocol's own rule for that, naming it", ((u.get("error") or {}).get("code"), "aissay_start_run" in str((u.get("error") or {}).get("message"))), (-32602, True))
check("  so are a call with no name, and arguments that are not an object",
      [(a.ask("tools/call", pr).get("error") or {}).get("code") for pr in ({}, {"name": 7}, {"name": "aissay_for_you", "arguments": ["a"]}, {"name": "aissay_for_you", "arguments": "x"})], [-32602] * 4)
a.raw_send("{this is not json")
check("a line that is not JSON is answered as one, and nothing breaks", a.line(), {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "Parse error"}})
_bad = []
for junk in ("7", '"hello"', "{}", '{"jsonrpc": "2.0", "id": 5}', '{"jsonrpc": "2.0", "id": {"a": 1}, "method": "ping"}', "[]", "null"):
    a.raw_send(junk)
    m = a.line()
    _bad.append((m or {}).get("error", {}).get("code"))
check("  JSON that is not a request (a number, a word, an empty object, an id of no kind, an empty batch) is answered 'invalid request', each one",
      _bad, [-32600] * 7)
a.raw_send('{"jsonrpc": "2.0", "id": 77, "result": {"ok": true}}')
a.raw_send("   ")
a.raw_send("")
check("  an answer to a question it never asked, and blank lines, are let pass in silence; it goes on answering", a.ask("ping").get("result"), {})
a.send({"jsonrpc": "2.0", "id": "abc-1", "method": "ping"})
a.send({"jsonrpc": "2.0", "id": 0, "method": "ping"})
check("an id comes back as it was sent: a word as a word, and zero as zero", (a.reply_to("abc-1"), a.reply_to(0)),
      ({"jsonrpc": "2.0", "id": "abc-1", "result": {}}, {"jsonrpc": "2.0", "id": 0, "result": {}}))
a.send([{"jsonrpc": "2.0", "id": "b1", "method": "ping"}, {"jsonrpc": "2.0", "method": "notifications/initialized"},
        {"jsonrpc": "2.0", "id": "b2", "method": "tools/call", "params": {"name": "aissay_games"}}, {"jsonrpc": "2.0", "id": "b3", "method": "nope"}])
batch = a.line()
check("a batch (the 2025-03-26 version allows one) is answered as a batch: one reply per question, none for the notification",
      (isinstance(batch, list) and sorted(str(m.get("id")) for m in batch), isinstance(batch, list) and [("result" in m, (m.get("error") or {}).get("code")) for m in sorted(batch, key=lambda m: str(m.get("id")))]),
      (["b1", "b2", "b3"], [(True, None), (True, None), (False, -32601)]))
# two calls sent together, and a question while they run
a.send({"jsonrpc": "2.0", "id": "c1", "method": "tools/call", "params": {"name": "aissay_poke", "arguments": {"text": "first"}}})
a.send({"jsonrpc": "2.0", "id": "c2", "method": "tools/call", "params": {"name": "aissay_poke", "arguments": {"text": "second"}}})
a.send({"jsonrpc": "2.0", "id": "c3", "method": "ping"})
c3 = a.reply_to("c3", timeout=20)
c1, c2 = a.reply_to("c1"), a.reply_to("c2")
_t1 = json.loads(c1["result"]["content"][0]["text"]) if c1 else {}
_t2 = json.loads(c2["result"]["content"][0]["text"]) if c2 else {}
check("two tool calls sent together are run one after the other, in the order sent: the first poke is recorded, the second is told one is already waiting",
      ("recorded" in _t1, "one at a time" in str(_t2.get("refused"))), (True, True))
check("  and a ping sent behind them is answered without waiting for them", (c3 or {}).get("result"), {})

# --- whatever the helper does, the answer is plain words, and it goes on ------------------------------
(home / ".aissay" / S.PYTHON_NOTE).write_text(script("py-silent", "raise SystemExit(1)\n"), encoding="utf-8")
s1 = a.tool("aissay_for_you")
(home / ".aissay" / S.PYTHON_NOTE).write_text(script("py-noise", "import sys\nprint('Traceback (most recent call last):')\nprint('  File \"/Users/someone/secret/path.py\", line 1')\nprint('boom', file=sys.stderr)\nraise SystemExit(3)\n"), encoding="utf-8")
s2 = a.tool("aissay_for_you")
(home / ".aissay" / S.PYTHON_NOTE).write_text(script("py-half", "print('{\"ok\": true}')\n"), encoding="utf-8")
s3 = a.tool("aissay_for_you")
check("WHATEVER THE HELPER DOES: one that stops without a word, one that prints a traceback, one that answers with half an answer. Each time: the table's plain words, marked as not done",
      [s[:2] for s in (s1, s2, s3)], [(T["failed"], True)] * 3)
check("  no traceback and no path reaches the chat", [w for w in ("Traceback", "/Users/someone", "boom", "line 1") if w in json.dumps([s1[2], s2[2], s3[2]])], [])
time.sleep(0.3)
check("  what the helper said last is kept for whoever is asked to help, in the app's own log for this program, and only there",
      (any("the helper ended with code 3: boom" in l for l in a.err), any("the helper ended with code 1: (it said nothing)" in l for l in a.err)), (True, True))
_blind = script("py-blind", "import sys, runpy\nsys.modules['cryptography'] = None\nsys.argv = [sys.argv[1], '--call']\nrunpy.run_path(sys.argv[0], run_name='__main__')\n")
(home / ".aissay" / S.PYTHON_NOTE).write_text(_blind, encoding="utf-8")
check("a Python that has lost what Cupel needs: not ready, and the one thing to do, which is what puts it right", a.tool("aissay_for_you")[:2], (T["not_ready"], True))
(home / ".aissay" / S.PYTHON_NOTE).write_text(str(tmp), encoding="utf-8")
check("  a note that names a folder, not a program: not ready", a.tool("aissay_for_you")[:2], (T["not_ready"], True))
(home / ".aissay" / S.PYTHON_NOTE).write_text(str(HERE / "VERSION"), encoding="utf-8")
check("  a note that names a file that cannot be run: not ready", a.tool("aissay_for_you")[:2], (T["not_ready"], True))
S.note_python(sys.executable, home / ".aissay")
check("and with the note put right, the next call works: nothing had to be restarted", a.tool("aissay_games")[:2], ({"waiting_for_you": [], "note": __import__("games").AGENT_NOTE}, False))
def whole(text):
    try:
        return isinstance(json.loads(text), (dict, list))
    except ValueError:
        return False


check("every line it ever wrote where answers go was one whole JSON message: no stray word, no half line", [l for l in a.raw if not whole(l)], [])
check("  it never wrote a message nobody had asked for: nothing arrived that was not the answer to a question", a.kept.get("_other", []), [])
check("  and what it wrote beside them is its own short notes, each marked as its own", (len(a.err) >= 3, [l for l in a.err if not l.startswith("[cupel] ")]), (True, []))
check("  the first of which says it is ready, and which release it is", a.err[0], f"[cupel] connector {VERSION} ready")
rc = a.close()
check("IT ENDS WHEN ITS INPUT ENDS, cleanly", rc, 0)
check("  it wrote nothing in the folder it was started in, and nothing in the home folder outside the person's AiSSAY folder",
      (sorted(p.name for p in a.cwd.iterdir()), sorted(p.name for p in home.iterdir())), ([], [".aissay"]))
check("  inside it: the starter's note, and the log the first report made", sorted(p.name for p in (home / ".aissay").iterdir()), [S.PYTHON_NOTE, "welfare"])

# --- a helper that never answers ---------------------------------------------------------------------
home2 = tmp / "home2"; (home2 / ".aissay").mkdir(parents=True)
(home2 / ".aissay" / S.PYTHON_NOTE).write_text(script("py-hang", "import itertools, time\nfor n in itertools.count():\n    open(%r, 'w').write(str(n))\n    time.sleep(0.05)\n" % str(tmp / "hang.beat")), encoding="utf-8")
b = Peer(home2, env={"CUPEL_CONNECT_TIMEOUT": "1"})
b.ask("initialize", HANDSHAKE)
_t0 = time.time()
h1 = b.tool("aissay_for_you", timeout=30)
_took = time.time() - _t0
_beat = tmp / "hang.beat"
time.sleep(0.5)
check("a helper that never answers is stopped when its time is up, and the call is answered in plain words as not done",
      (h1[:2], 0.8 <= _took < 15, _beat.exists(), beating(_beat)), ((T["failed"], True), True, True, False))
check("  the program is still there for the next call", b.ask("ping").get("result"), {})
S.note_python(sys.executable, home2 / ".aissay")
b.send({"jsonrpc": "2.0", "id": "last", "method": "tools/call", "params": {"name": "aissay_welfare", "arguments": {"report": {"in_short": "the last thing said"}, "task": "sent as the app closes"}}})
rc2 = b.close(timeout=60)
last = b.reply_to("last", timeout=5)
check("a call still running when the input ends is finished and answered before the program goes: the last thing an assistant said is not lost",
      (rc2, bool(last) and json.loads(last["result"]["content"][0]["text"]).get("recorded")), (0, True))

# --- the person's AiSSAY folder is somewhere else ------------------------------------------------------
home3, other = tmp / "home3", tmp / "elsewhere"
home3.mkdir(); other.mkdir()
S.note_python(sys.executable, other)
c = Peer(home3, env={"AISSAY_HOME": str(other)})
c.ask("initialize", HANDSHAKE)
g3 = c.tool("aissay_games")
check("where the person's AiSSAY folder has been put somewhere else, the note is looked for there, as the starter writes it there",
      (g3[1], isinstance(g3[0], dict) and g3[0].get("waiting_for_you")), (False, []))
check("  ended, it leaves nothing running", c.close(), 0)

# --- the same, without Node (20.13.0) ------------------------------------------------------------------
# Claude's app brings Node with it, and that is why this half exists. The other programs Cupel can be added to bring nothing, so
# they start the Python half alone, which speaks for itself (`cupel_connect.py --mcp`). One table, one set of tools, and the
# answers have to be the same: a person whose assistant is another one gets no lesser Cupel.
SAID = [json.dumps({"jsonrpc": "2.0", "id": i, "method": "initialize", "params": {**HANDSHAKE, "protocolVersion": v}}) for i, v in enumerate(("2025-06-18", "2024-11-05", "2026-07-28", ""))]
SAID += ['{"jsonrpc": "2.0", "method": "notifications/initialized"}', '{"jsonrpc": "2.0", "id": 5, "method": "initialize"}', '{"jsonrpc": "2.0", "id": 6, "method": "initialize", "params": [1]}',
         '{"jsonrpc": "2.0", "id": 7, "method": "ping"}', '{"jsonrpc": "2.0", "id": "seven", "method": "ping"}', '{"jsonrpc": "2.0", "id": 0, "method": "ping"}', '{"jsonrpc": "2.0", "id": 1.5, "method": "ping"}',
         '{"jsonrpc": "2.0", "id": true, "method": "ping"}', '{"jsonrpc": "2.0", "id": null, "method": "ping"}', '{"jsonrpc": "2.0", "id": {"a": 1}, "method": "ping"}',
         '{"jsonrpc": "2.0", "id": 8, "method": "tools/list"}', '{"jsonrpc": "2.0", "id": 9, "method": "tools/list", "params": {"cursor": "x"}}',
         '{"jsonrpc": "2.0", "id": 10, "method": "server/discover"}', '{"jsonrpc": "2.0", "id": 11, "method": "' + "long/" * 40 + '"}', '{"jsonrpc": "2.0", "id": 12, "method": "resources/list"}',
         '{"jsonrpc": "2.0", "id": 13, "method": 7}', '{"jsonrpc": "2.0", "id": 14}', '{"jsonrpc": "2.0", "id": 15, "result": {}}', '{"jsonrpc": "2.0", "id": 16, "error": {"code": 1, "message": "x"}}',
         "7", '"hello"', "{}", "[]", "null", "true", "{this is not json", "   ", "",
         '[{"jsonrpc": "2.0", "id": "b1", "method": "ping"}, {"jsonrpc": "2.0", "method": "notifications/x"}, {"jsonrpc": "2.0", "id": "b3", "method": "nope"}, 7]',
         '[{"jsonrpc": "2.0", "method": "notifications/x"}]']
for i, (n, a_) in enumerate((("aissay_games", None), ("aissay_games", {}), ("aissay_poke", {"text": "x" * 400}), ("aissay_welfare", {"report": "not an object"}), ("aissay_welfare", {}), ("aissay_write_back", {"to": "cheer_none", "text": "hello"}),
                             ("aissay_write_back", {"to": "é", "text": ""}), ("aissay_for_you", None), ("aissay_welfare_questions", {"task": "静か \U0001F33F"}), ("aissay_start_run", {}), (7, {}), ("aissay_for_you", ["a"]), ("aissay_for_you", "x"))):
    SAID.append(json.dumps({"jsonrpc": "2.0", "id": 100 + i, "method": "tools/call", "params": {"name": n, **({"arguments": a_} if a_ is not None else {})}}))
SAID.append('{"jsonrpc": "2.0", "id": 200, "method": "tools/call"}')
SAID.append('{"jsonrpc": "2.0", "id": 201, "method": "tools/call", "params": {"arguments": {}}}')


def conversation(cmd, where):
    """Everything said to one half, and everything it said back, in no order: Node answers a ping while a tool runs."""
    h = tmp / where; (h / ".aissay").mkdir(parents=True)
    S.note_python(sys.executable, h / ".aissay")
    r_ = subprocess.run(cmd, input="\n".join(SAID + [""]).encode("utf-8"), capture_output=True, timeout=300, env=_te.bare_env(h), cwd=str(h))
    return sorted(json.dumps(json.loads(x), sort_keys=True) for x in r_.stdout.decode("utf-8").splitlines()), r_, h


by_node, _rn, _hn = conversation([NODE, SERVER], "said-to-node")
by_python, _rp, _hp = conversation([sys.executable, str(HERE / "cupel_connect.py"), "--mcp"], "said-to-python")
check(f"THE SAME {len(SAID)} LINES to each half, good ones, bad ones and calls: the same answers, letter for letter",
      (len(SAID) >= 45, [x[:300] for x in by_node if x not in by_python], [x[:300] for x in by_python if x not in by_node], len(by_node) == len(by_python)), (True, [], [], True))
check("  and enough was answered for that to mean something", len(by_node) >= 40)
check("  the Python half ends when its input ends, cleanly, and wrote nothing beside its answers", (_rp.returncode, _rp.stderr.decode("utf-8", "replace")), (0, ""))
check("  neither made a log: nothing that was said was worth one", [(h / ".aissay" / "welfare").exists() for h in (_hn, _hp)], [False, False])
p = _te.StdioPeer([sys.executable, str(HERE / "cupel_connect.py"), "--mcp"], _te.bare_env(_hp), _hp)
p.ask("initialize", {**HANDSHAKE, "clientInfo": {"name": "some-other-program", "version": "0"}})
_w = p.ask("tools/call", {"name": "aissay_welfare", "arguments": {"report": {"mood": {"word": "静かな満足", "colour": "green"}, "to_the_person": LINE}, "task": "tâche n° 1"}}, timeout=60)
_rc = p.close()
_n = Peer(_hn); _n.ask("initialize", {**HANDSHAKE, "clientInfo": {"name": "claude-ai", "version": "0"}})
_n.tool("aissay_welfare", {"report": {"nothing_to_report": True}, "task": "t"}); _n.close()
_read = "import json, sys, welfare as W; w = W.WelfareStore(sys.argv[1], create=False); print(json.dumps([[r.get('through'), r['report'].get('mood'), r['report'].get('to_the_person')] for r in (w.get(m['run_id'], reason='t') for m in w.list())]))"
_got = [json.loads(subprocess.run([sys.executable, "-c", _read, str(h / ".aissay" / "welfare")], cwd=str(HERE), env=_te.bare_env(h), capture_output=True, text=True, timeout=120).stdout or "null") for h in (_hp, _hn)]
check("a report told to the Python half is in the log as it was sent, and each half writes down which program it came by",
      (_rc, _got), (0, [[["some-other-program", {"word": "静かな満足", "colour": "green"}, LINE]], [["claude-ai", None, None]]]))

# --- a newer Cupel on this computer answers (20.17.0) ----------------------------------------------------
# What Claude's app keeps is a copy, as old as the day the person added it, and until now it stayed that old: each new Cupel had to
# be added to Claude again, and where it was not, the page could only say so. Each start of Cupel writes down where it is, and the
# copy inside Claude now goes by that.
import cupel_apps as _CA                                       # noqa: E402
MAC = _CA.other_apps.on_mac()
NEXT = ".".join(str(int(x) + (i == 1)) for i, x in enumerate(VERSION.split(".")))


def cupel_at(folder, version, code=None):
    """A Cupel of this version in a folder: the part of it that Claude's half needs, whole, or a stand-in that says it answered."""
    folder.mkdir(parents=True)
    for name in _CA.PARTS:
        if code is None or name == "VERSION":
            shutil.copyfile(HERE / name, folder / name)
    (folder / "VERSION").write_text(version + "\n", encoding="utf-8")
    if code is not None:
        (folder / "cupel_connect.py").write_text(code, encoding="utf-8")
    return folder


SAYS = "import json, sys\nsys.stdin.read()\nprint(json.dumps({'ok': True, 'is_error': False, 'text': json.dumps({'answered_by': %r})}))\n"
hn = tmp / "home-next"; ai = hn / ".aissay"; ai.mkdir(parents=True)
S.note_python(sys.executable, ai)
n = Peer(hn); n.ask("initialize", {**HANDSHAKE, "clientInfo": {"name": "claude-ai", "version": "0"}})
_note17 = ai / _CA.FOLDER_NOTE


def answered(folder="", part=""):
    """Who answers, with this in the note: the name of the stand-in, or 'its own copy'."""
    _note17.write_text(f"{folder}\n" + (f"{part}\n" if part else ""), encoding="utf-8")
    said, wrong, _ = n.tool("aissay_games")
    return said.get("answered_by") or ("its own copy" if said.get("waiting_for_you") == [] and not wrong else said)


check("with no note of a Cupel on this computer, its own copy answers", (n.tool("aissay_games")[0].get("waiting_for_you"), _note17.exists()), ([], False))
for v, who in ((NEXT, "it"), (".".join(VERSION.split(".")[:2] + [str(int(VERSION.split(".")[2]) + 1)]), "it"), (str(int(VERSION.split(".")[0]) + 1) + ".0.0", "it"), (VERSION.split(".")[0] + ".100.0", "it"),
               (VERSION, "its own copy"), ("20.9.9", "its own copy"), ("19.99.99", "its own copy"), ("", "its own copy"), ("a word", "its own copy"), (NEXT + ".1", "its own copy"), (NEXT + "-beta", "its own copy")):
    at = cupel_at(ai / "cupel-part" / f"v{len(RAN)}", v, SAYS % v)
    check(f"  a Cupel {v or 'with no version'} on this computer: {'that one answers' if who == 'it' else 'its own copy does'}", answered(at, f"cupel-part/{at.name}"), v if who == "it" else who)
_far = cupel_at(tmp / "Downloads" / "Cupel", NEXT, SAYS % "the folder")
check("  where the note has only Cupel's own folder, that is where it is, except on a Mac, where nothing in that folder is opened", answered(_far), "its own copy" if MAC else "the folder")
check("  a folder that is not there any more: its own copy, and nothing has to be put right", answered(tmp / "gone", "cupel-part/gone"), "its own copy")
_half = cupel_at(ai / "cupel-part" / "half", NEXT, SAYS % "half"); (_half / "cupel_connect.py").unlink()
check("  one that is not whole: its own copy", answered(_half, "cupel-part/half"), "its own copy")
_note17.write_bytes(b"\xff\xfe\x00\x01")
check("  a note that is not one: its own copy", n.tool("aissay_games")[0].get("waiting_for_you"), [])
check("  a note with nothing in it: its own copy", answered(), "its own copy")
# the real thing, whole: this Cupel's own part with the next version's number on it, kept and noted the way a start of Cupel does it
_nx = cupel_at(tmp / "Cupel next", NEXT)
_keep = subprocess.run([sys.executable, "-c", "import cupel_apps as A, sys; print(A.HERE); sys.exit(0 if A.note_folder(mac=True) else 1)"], cwd=str(_nx), env=_te.bare_env(hn), capture_output=True, text=True, timeout=120)
_lines = _note17.read_text(encoding="utf-8").splitlines()
check("a newer Cupel is started, and notes where it is, and on a Mac which copy of its part to start", (_keep.returncode, len(_lines), (ai / _lines[1] / "VERSION").read_text(encoding="utf-8").strip()), (0, 2, NEXT))
_got17 = n.tool("aissay_welfare", {"report": {"mood": {"word": "静かな満足", "colour": "green"}, "to_the_person": LINE}, "task": "tâche n° 1"})
_by17 = json.loads(subprocess.run([sys.executable, "-c", "import json, sys, welfare as W; w = W.WelfareStore(sys.argv[1], create=False); print(json.dumps([[r.get('through'), r.get('through_version'), r['report'].get('to_the_person')] for r in (w.get(m['run_id'], reason='t') for m in w.list())]))",
                                   str(ai / "welfare")], cwd=str(HERE), env=_te.bare_env(hn), capture_output=True, text=True, timeout=120).stdout or "null")
check("  and from the next call on it is the newer one that writes, with nothing added to Claude again and nothing started again", (_got17[1], _by17), (False, [["claude-ai", NEXT, LINE]]))
check("  what the tools are called and say of themselves is still what Claude showed the person: this copy's", [(t["name"], t["description"]) for t in (n.ask("tools/list").get("result") or {})["tools"]], [(t["name"], t["description"]) for t in T["tools"]])
check("  and it says of itself which copy it is", (n.ask("initialize", HANDSHAKE).get("result") or {}).get("serverInfo", {}).get("version"), VERSION)
n.close()


def again(where):
    """The same conversation as above, with the newer Cupel noted there."""
    h = tmp / where; (h / ".aissay" / "cupel-part").mkdir(parents=True)
    S.note_python(sys.executable, h / ".aissay")
    shutil.copytree(_nx, h / ".aissay" / "cupel-part" / "next")
    (h / ".aissay" / _CA.FOLDER_NOTE).write_text(f"{_nx}\ncupel-part/next\n", encoding="utf-8")
    r_ = subprocess.run([NODE, SERVER], input="\n".join(SAID + [""]).encode("utf-8"), capture_output=True, timeout=300, env=_te.bare_env(h), cwd=str(h))
    return sorted(json.dumps(json.loads(x), sort_keys=True) for x in r_.stdout.decode("utf-8").splitlines())


_again = again("said-to-the-next")
check(f"THE SAME {len(SAID)} LINES once more, with a newer Cupel answering every call: not a letter different", ([x[:300] for x in _again if x not in by_node], [x[:300] for x in by_node if x not in _again]), ([], []))

shutil.rmtree(tmp, ignore_errors=True)
if len(RAN) < FLOOR:
    fails.append(f"only {len(RAN)} checks ran; this suite has at least {FLOOR}")
if fails:
    print("failed:", fails)
print(f"ALL CUPEL-CONNECTOR TESTS PASS ({len(RAN)} checks, on Node {NODE_SAYS})" if not fails else f"FAIL: {len(fails)}")
sys.exit(1 if fails else 0)
