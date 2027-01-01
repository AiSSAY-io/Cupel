# Copyright © 2026 AiSSAY, Inc. All rights reserved.
# Use is governed by the LICENSE file that ships with this copy.
"""
test_cupel_apps.py — Cupel put into another assistant on this computer.

A person presses one button and a program they already have is changed. What
is run and where, and a program that will not take it, is in
test_other_apps.py, for all three tools that do this. This suite is about
what is Cupel's: what a program is told to start, and that it is Cupel; a
Cupel that was moved; the copy a Mac needs; no other program's settings
opened by us; and what the page can say for certain. The programs themselves
are run for real by `.github/lab/try_programs.py`, on three kinds of
computer; here each is a small one that writes down how it was called.
"""
import contextlib, io, json, os, pathlib, re, shutil, subprocess, sys, tempfile

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import testenv as _te                                         # noqa: E402
_te.require_child_execution("test_cupel_apps")
import cupel_apps as C                                        # noqa: E402
import other_apps as O                                        # noqa: E402
FLOOR = 39
RAN, fails = [], []


def check(name, got, want=True):
    RAN.append(name)
    if got != want:
        fails.append(name)
        print(f" FAIL {name}: got {got!r} want {want!r}")


tmp = pathlib.Path(tempfile.mkdtemp())
WIN_FILES = shutil.which("cmd.exe") is not None               # a command file is what a program is there
bin_ = tmp / "bin"; bin_.mkdir()
calls = tmp / "calls.jsonl"
(tmp / "program.py").write_text('''\
import json, os, sys
at = os.path.dirname(os.path.abspath(__file__))
name, args = sys.argv[1], sys.argv[2:]
rule = json.load(open(os.path.join(at, "rules.json"), encoding="utf-8")).get(name, {})
has = os.path.join(at, name + ".has")
with open(os.path.join(at, "calls.jsonl"), "a", encoding="utf-8") as f:
    f.write(json.dumps({"name": name, "args": args, "cwd": os.getcwd(), "typed": sys.stdin.read()}) + "\\n")
if "remove" in args:
    there = os.path.exists(has)
    if there: os.remove(has)
    sys.exit(0 if there else 1)
if rule.get("no"): print("a page of red text"); sys.exit(1)
if rule.get("once") and os.path.exists(has): print("cupel is there already"); sys.exit(1)
open(has, "w").close()
''', encoding="utf-8")


def program(name, **rule):
    rules = json.loads((tmp / "rules.json").read_text(encoding="utf-8")) if (tmp / "rules.json").exists() else {}
    (tmp / "rules.json").write_text(json.dumps({**rules, name: rule}), encoding="utf-8")
    if WIN_FILES:
        (bin_ / f"{name}.cmd").write_text(f'@"{sys.executable}" "{tmp / "program.py"}" {name} %*\r\n', encoding="utf-8")
    else:
        (bin_ / name).write_text(f'#!/bin/sh\nexec "{sys.executable}" "{tmp / "program.py"}" {name} "$@"\n', encoding="utf-8")
        (bin_ / name).chmod(0o755)


def called():
    got = [json.loads(x) for x in calls.read_text(encoding="utf-8").splitlines()] if calls.exists() else []
    calls.unlink(missing_ok=True)
    return got


# --- where Cupel is ---------------------------------------------------------------------------
home = tmp / "a home, with spaces & such" / ".aissay"
check("each start of Cupel writes down where Cupel is, and the small file that goes there", (C.note_folder(home, mac=False), sorted(p.name for p in home.iterdir()), (home / C.FOLDER_NOTE).read_text(encoding="utf-8")),
      (True, [C.FOLDER_NOTE, C.STARTER], str(HERE) + "\n"))
os.utime(home / C.STARTER, (1_000_000_000, 1_000_000_000))
C.note_folder(home, mac=False)
check("  nothing is written again when nothing has changed", int((home / C.STARTER).stat().st_mtime), 1_000_000_000)
(home / C.FOLDER_NOTE).write_text("/where/it/was\n", encoding="utf-8")
C.note_folder(home, mac=False)
check("  a Cupel that was moved is found at its next start", (home / C.FOLDER_NOTE).read_text(encoding="utf-8"), str(HERE) + "\n")
(tmp / "a file").write_text("x", encoding="utf-8")
check("  where it cannot be written, Cupel goes on without it", C.note_folder(tmp / "a file"), False)
w = C.what_to_start(home)
check("what a program is told to start is this Python, by its whole path, and that one small file", (w["command"], w["args"]), (os.path.abspath(sys.executable), [str(home / C.STARTER)]))


def spoken(at, *messages, env=None):
    """The small file started as a program starts it, and what it said back."""
    e = {**os.environ, "AISSAY_HOME": str(at), "PYTHONDONTWRITEBYTECODE": "1", **(env or {})}
    e.pop("AISSAY_WELFARE_STORE", None)
    r = subprocess.run([w["command"], str(at / C.STARTER)], input="".join(json.dumps(m) + "\n" for m in messages).encode("ascii"), capture_output=True, timeout=300, env=e, cwd=str(tmp))
    return [json.loads(x) for x in r.stdout.decode("utf-8").splitlines()], r.stderr.decode("utf-8", "replace")


HELLO = {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "codex-mcp-client", "version": "0"}}}
log = tmp / "a log"
said, err = spoken(home, HELLO, {"jsonrpc": "2.0", "method": "notifications/initialized"}, {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
                   {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "aissay_welfare", "arguments": {"report": {"mood": {"word": "静か “calm”", "colour": "blue"}}, "task": "t"}}},
                   env={"HOME": str(home.parent), "USERPROFILE": str(home.parent)})
check("STARTED, it is Cupel: it says so, it offers Cupel's tools, and a word told to it is in the log",
      (said[0]["result"]["serverInfo"]["name"], "aissay_welfare" in [t["name"] for t in said[1]["result"]["tools"]], said[2]["result"]["isError"]) if len(said) == 3 else (said, err[-600:]), ("cupel", True, False))
import welfare as W                                           # noqa: E402
_logs = [p.parent for p in home.rglob("master.key")]
check("  in the place Cupel looks for one", _logs, [home / "welfare"])
_ws = W.WelfareStore(str(home / "welfare"), create=False) if _logs else None
_rec = [_ws.get(m["run_id"], reason="t") for m in _ws.list()] if _ws else []
check("  letter for letter, and with the name of the program it came by", [(r["report"]["mood"]["word"], r.get("through")) for r in _rec], [("静か “calm”", "codex-mcp-client")])
check("  and that the program reached Cupel is written down, with when", list(json.loads((home / "cupel-reached.json").read_text(encoding="utf-8"))), ["codex-mcp-client"])
gone = tmp / "gone" / ".aissay"; C.note_folder(gone, mac=False)
(gone / C.FOLDER_NOTE).write_text(str(tmp / "no such folder") + "\n", encoding="utf-8")
said, err = spoken(gone, HELLO, {"jsonrpc": "2.0", "method": "notifications/initialized"}, "a line that is no message", {"jsonrpc": "2.0", "id": 2, "method": "tools/list"}, {"jsonrpc": "2.0", "id": 3, "method": "ping"},
                   {"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": {"name": "aissay_welfare", "arguments": {}}})
check("CUPEL'S FOLDER WAS MOVED OR THROWN AWAY: the program is not left with a helper that failed. It is told, in words for the person, and offered no tool",
      ([m["id"] for m in said], "double-click Start Cupel" in said[0]["result"]["instructions"], said[1]["result"]["tools"], said[2]["result"], "double-click Start Cupel" in said[3]["error"]["message"], err)
      if len(said) == 4 else (said, err), ([1, 2, 3, 4], True, [], {}, True, ""))

# --- on a Mac: nothing in Cupel's folder is opened (20.13.2, D251) ----------------------------------
# A Mac keeps other apps out of Downloads, Documents and the Desktop, and that is where people have Cupel. What a program starts is
# that program to the Mac, so the helper was refused, or the Mac asked whether ChatGPT may read all of Downloads. A Mac's rule is
# stood in for here, on any computer: whether a thing is there can be asked, and opening it, or looking through its folder, is refused.
import ast                                                    # noqa: E402
import ring                                                   # noqa: E402
_seen, _todo = set(), ["cupel_connect"]
while _todo:
    _m = _todo.pop()
    if _m not in _seen and (HERE / f"{_m}.py").is_file():
        _seen.add(_m)
        for _n in ast.walk(ast.parse((HERE / f"{_m}.py").read_text(encoding="utf-8"))):
            _todo += [x.name.split(".")[0] for x in _n.names] if isinstance(_n, ast.Import) else [_n.module.split(".")[0]] if isinstance(_n, ast.ImportFrom) and _n.module else []
check("ON A MAC another program starts a copy of the part of Cupel it needs: every module that part can come to, by the code itself, and no other",
      sorted(x[:-3] for x in C.PARTS if x.endswith(".py")), sorted(_seen))
mac = tmp / "mac" / ".aissay"
_ok = C.note_folder(mac, mac=True)
_line = (mac / C.FOLDER_NOTE).read_text(encoding="utf-8").splitlines()
_part = mac / _line[1]
check("  it is in the person's own AiSSAY folder, and the note says which, after where Cupel is", (_ok, _line[0], _line[1].split("/")[0], _part.is_dir()), (True, str(HERE), C.PART, True))
check("  letter for letter, and nothing else is in it", {x.name: x.read_bytes() for x in _part.iterdir()}, {n: (HERE / n).read_bytes() for n in C.PARTS})
_when = {x.name: x.stat().st_mtime_ns for x in _part.iterdir()}
C.note_folder(mac, mac=True)
check("  the next start writes none of it again", {x.name: x.stat().st_mtime_ns for x in _part.iterdir()}, _when)
(_part / "welfare.py").write_text("half of it", encoding="utf-8"); (_part / "util.py").unlink()
C.note_folder(mac, mac=True)
check("  one that is spoiled, or gone, is put right by the next", ((_part / "welfare.py").read_bytes(), (_part / "util.py").exists()), ((HERE / "welfare.py").read_bytes(), True))
for _i, _old in enumerate(("0000000000000001", "0000000000000002", "0000000000000003")):
    (mac / C.PART / _old).mkdir(); os.utime(mac / C.PART / _old, (1_700_000_000 + _i,) * 2)
C.note_folder(mac, mac=True)
check("  the one before it stays, for a helper that is still running on it, and what is older goes", sorted(x.name for x in (mac / C.PART).iterdir()), sorted(["0000000000000003", _part.name]))

GUARD = """
import os, runpy, sys, time
shut, slow, starter = os.path.join(os.path.realpath(sys.argv[1]), ""), sys.argv[2], sys.argv[3]
def hook(event, args):
    if event in ("open", "os.listdir", "os.scandir") and isinstance(args[0], str) and os.path.realpath(args[0]).startswith(shut):
        raise PermissionError(1, "Operation not permitted", args[0])
real = os.stat
class Stat:                             # not a function: Python 3.9's pathlib keeps this one in a class, and would hand a function itself
    def __call__(self, p, *a, **k):
        if slow != "no" and isinstance(p, str) and os.path.realpath(os.path.dirname(p)) + os.sep == shut:
            if slow == "ask": time.sleep(120)
            raise PermissionError(1, "Operation not permitted", p)
        return real(p, *a, **k)
os.stat = Stat()
sys.addaudithook(hook)
sys.argv = [starter]
runpy.run_path(starter, run_name="__main__")
"""
(tmp / "guard.py").write_text(GUARD, encoding="utf-8")
downloads = tmp / "Downloads" / "cupel"; downloads.mkdir(parents=True)
for _n in C.PARTS:
    shutil.copy(HERE / _n, downloads / _n)


def guarded(at, slow="no", *messages):
    e = {**os.environ, "AISSAY_HOME": str(at), "HOME": str(at.parent), "USERPROFILE": str(at.parent), "PYTHONDONTWRITEBYTECODE": "1"}
    e.pop("AISSAY_WELFARE_STORE", None)
    r = subprocess.run([w["command"], str(tmp / "guard.py"), str(downloads), slow, str(at / C.STARTER)], input="".join(json.dumps(m) + "\n" for m in messages).encode("ascii"), capture_output=True, timeout=300, env=e,
                       cwd=str(tmp))
    return [json.loads(x) for x in r.stdout.decode("utf-8").splitlines()], r.stderr.decode("utf-8", "replace")


ALL = [{"jsonrpc": "2.0", "id": 100 + i, "method": "tools/call", "params": {"name": t["name"], "arguments": {}}} for i, t in enumerate(json.loads((HERE / "cupel_tools.json").read_text(encoding="utf-8"))["tools"])]
WORD = {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "aissay_welfare", "arguments": {"report": {"mood": {"word": "steady", "colour": "green"}}, "task": "t"}}}
(mac / C.FOLDER_NOTE).write_text(f"{downloads}\n", encoding="utf-8")
said, err = guarded(mac, "no", HELLO)
check("  (started from Cupel's folder, as it was, a Mac's rule stops it: the program is left with a helper that failed)", (said, "Operation not permitted" in err), ([], True))
(mac / C.FOLDER_NOTE).write_text(f"{downloads}\n{_line[1]}\n", encoding="utf-8")
said, err = guarded(mac, "no", HELLO, WORD)
shutil.copytree(mac / "welfare", tmp / "the same log")
more, err2 = guarded(mac, "no", *ALL)
said += more; err += err2
check("  STARTED FROM THE COPY, IT IS CUPEL, with the folder shut to it: a word told to it is kept, and every tool answers",
      ([m["id"] for m in said], said[1]["result"]["isError"], [m["id"] for m in said if "error" in m], "could not answer" in err) if len(said) > 1 else (said, err[-600:]), ([1, 3, *(m["id"] for m in ALL)], False, [], False))
_there = subprocess.run([w["command"], str(HERE / "cupel_connect.py"), "--mcp"], input="".join(json.dumps(m) + "\n" for m in ALL).encode("ascii"), capture_output=True, timeout=300,
                        env={**os.environ, "AISSAY_HOME": str(tmp / "there"), "HOME": str(tmp), "USERPROFILE": str(tmp), "AISSAY_WELFARE_STORE": str(tmp / "the same log"), "PYTHONDONTWRITEBYTECODE": "1"}, cwd=str(tmp))
_say = lambda ms: {m["id"]: (m["result"].get("isError"), sorted(json.loads(m["result"]["content"][0]["text"])) if m["result"]["content"][0]["text"].startswith("{") else m["result"]["content"][0]["text"]) for m in ms if m["id"] >= 100}      # noqa: E731
check("  the same answers as Cupel's own folder gives", _say(said), _say([json.loads(x) for x in _there.stdout.decode("utf-8").splitlines()]))
import time as _t                                             # noqa: E402
_at = _t.monotonic(); said, err = guarded(mac, "ask", HELLO); _took = _t.monotonic() - _at
check("  a Mac that keeps it from looking, or takes its time over that, holds nothing up", ([m["result"]["serverInfo"]["version"] != "0" for m in said], _took < 60, [m["result"]["serverInfo"]["version"] != "0" for m in guarded(mac, "shut", HELLO)[0]]),
      ([True], True, [True]))
shutil.rmtree(downloads.parent)
said, err = guarded(mac, "no", HELLO)
check("  and with Cupel's folder in the bin it says so, as it does anywhere else", ["double-click Start Cupel" in m["result"].get("instructions", "") for m in said], [True])

# --- the button --------------------------------------------------------------------------------
os.environ["HOME"] = os.environ["USERPROFILE"] = str(home.parent)      # where a program's own command is run
only = str(bin_)
for a in C.APPS:
    program(C.APPS[a]["command"])
called()
two = [w["command"], *w["args"]]
WORDS = {"{run}": two, "{name}": ["cupel"], "{typed}": [O._as_typed(x) for x in two], "{quoted}": [f'"{x}"' if WIN_FILES and re.search(r"[^\w:./\\~-]", x) else x for x in two]}
for a, A in C.APPS.items():
    r = C.add(a, home, only)
    got = called()
    want = [y for x in A["add"] for y in WORDS.get(x, [x])]
    check(f"{A['name']}: the button runs its own command once, as the table has it, in the person's home folder, with nobody at its keyboard",
          (r, [(c["name"], c["args"], os.path.realpath(c["cwd"]), c["typed"]) for c in got]), ({"done": True}, [(A["command"], want, os.path.realpath(home.parent), "")]))
rows = C.look(home, only)
check("the page is told of each that is here, in the table's order: added, when, and that it has not reached Cupel, but for the one that has",
      ([r["id"] for r in rows], all(r["added"] for r in rows), [r["id"] for r in rows if r["reached"]]), (list(C.APPS), True, ["codex"]))
check("  and of nothing where nothing is", C.look(tmp / "nobody" / ".aissay", str(tmp / "empty")) if not any(shutil.which(A["command"], path=os.pathsep.join(O._places())) for A in C.APPS.values()) else [], [])
for a in ("codex", "opencode"):
    r = C.remove(a, home, only)
    check(f"{C.APPS[a]['name']}: taken out " + ("by its own command, once" if C.APPS[a]["remove"] else "by the person, in the file that is named: nothing is run, and it is no longer counted as added"),
          (r, [(c["name"], c["args"]) for c in called()], [x["added"] for x in C.look(home, only) if x["id"] == a]),
          ({"done": True}, [("codex", ["mcp", "remove", "cupel"])], [None]) if C.APPS[a]["remove"] else ({"done": True, "by_hand": C.APPS[a]["settings"]}, [], [None]))

check("where Cupel's own folder cannot be written to, nothing is changed in any program", (sorted(C.add("codex", tmp / "a file", only)), called()), (["refused"], []))

# --- what is never done ------------------------------------------------------------------------
settings = home.parent / ".codex"; settings.mkdir(exist_ok=True); (settings / "config.toml").write_text('key = "SECRET"\n', encoding="utf-8")
for rel in (".claude.json", ".gemini/settings.json", ".qwen/settings.json", ".config/opencode/opencode.json"):
    p = home.parent / rel; p.parent.mkdir(parents=True, exist_ok=True); p.write_text('{"key": "SECRET"}', encoding="utf-8")
opened, watching = [], [True]
sys.addaudithook(lambda ev, a: opened.append(str(a[0])) if watching[0] and ev == "open" and isinstance(a[0], (str, bytes, os.PathLike)) else None)
for a in C.APPS:
    C.add(a, home, only); C.remove(a, home, only)
C.look(home, only); C.note_folder(home)
watching[0] = False
inside = sorted({pathlib.Path(p).name for p in opened if str(home.parent) in p and str(home) not in p})
check("CUPEL OPENS NO OTHER PROGRAM'S SETTINGS, to read or to write: they hold keys", inside, [])
check("  (what was watched was working: its own three files are among what was opened)", {C.ADDED, C.FOLDER_NOTE} <= {pathlib.Path(p).name for p in opened if str(home) in p})
called()

# --- typed ------------------------------------------------------------------------------------------
os.environ["AISSAY_HOME"], os.environ["PATH"] = str(home), only + os.pathsep + os.environ.get("PATH", "")
program("codex"); program("claude")
out = io.StringIO()
with contextlib.redirect_stdout(out):
    rc = (C.main(["add", "codex"]), C.main([]), C.main(["add", "nothing-of-the-kind"]), C.main(["--help"]), C.main(["remove", "opencode"]))
check("typed, it does what the button does, says what is here, and says how it is used when it is asked for something else",
      (rc, "Codex: done" in out.getvalue(), '"mcpServers"' in out.getvalue(), "remove codex" in out.getvalue(), "Remove the part called cupel from ~/.config/opencode/opencode.json" in out.getvalue()),
      ((0, 0, 2, 0, 0), True, True, True, True))

shutil.rmtree(tmp, ignore_errors=True)
if len(RAN) < FLOOR:
    fails.append(f"only {len(RAN)} checks ran; this suite has at least {FLOOR}")
if fails:
    print("failed:", fails)
print(f"ALL CUPEL-APPS TESTS PASS ({len(RAN)} checks)" if not fails else f"FAIL: {len(fails)}")
sys.exit(1 if fails else 0)
