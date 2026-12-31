# Copyright © 2026 AiSSAY, Inc. All rights reserved.
# Use is governed by the LICENSE file that ships with this copy.
"""
test_cupel_apps.py — Cupel put into another assistant on this computer.

A person presses one button and a program they already have is changed. So
this suite is about what is run, where, and what is left behind: the
program's own command and nothing else, in the person's home folder, with
nobody asked anything; no other program's settings opened by us; the same
answer pressed twice; and what the page can say for certain. The programs
themselves are run for real by `.github/lab/try_programs.py`, on three
kinds of computer; here each is a small one that writes down how it was
called.
"""
import contextlib, io, json, os, pathlib, re, shlex, shutil, subprocess, sys, tempfile

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import testenv as _te                                         # noqa: E402
_te.require_child_execution("test_cupel_apps")
import cupel_apps as C                                        # noqa: E402
FLOOR = 50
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


# --- the table --------------------------------------------------------------------------------
check("ten programs, each with the command that adds Cupel and what to start said once in it",
      (len(C.APPS), [a for a, A in C.APPS.items() if sum(A["add"].count(x) for x in ("{run}", "{typed}", "{quoted}")) != 1 or A["add"].count(C.NAME) != 1]), (10, []))
check("  each is taken out by its own command, or is one that has none, and then the file it is in is named",
      [a for a, A in C.APPS.items() if (A["remove"] is None) == (A.get("settings") is None) or A["remove"] is not None and A["remove"][-1] != C.NAME], [])
check("  what each calls itself is one program's and no other's",
      [(a, b) for a, A in C.APPS.items() for b, B in C.APPS.items() if a != b and any(x in y for x in A["says"] for y in B["says"])], [])
check("a program is called what people call it, by the name it gives itself; one that is not in the table keeps its own; none is nothing",
      [C.called(n) for n in ("codex-mcp-client", "Claude-Code", "claude-ai", "gemini-cli-mcp-client-cupel", "qwen-cli-mcp-client-cupel", "LM Studio", "", None, "x" * 90)],
      ["Codex", "Claude Code", "Claude", "Gemini CLI", "Qwen Code", "LM Studio", "", "", "x" * 40])

# --- where Cupel is ---------------------------------------------------------------------------
home = tmp / "a home, with spaces & such" / ".aissay"
check("each start of Cupel writes down where Cupel is, and the small file that goes there", (C.note_folder(home), sorted(p.name for p in home.iterdir()), (home / C.FOLDER_NOTE).read_text(encoding="utf-8")),
      (True, [C.FOLDER_NOTE, C.STARTER], str(HERE) + "\n"))
os.utime(home / C.STARTER, (1_000_000_000, 1_000_000_000))
C.note_folder(home)
check("  nothing is written again when nothing has changed", int((home / C.STARTER).stat().st_mtime), 1_000_000_000)
(home / C.FOLDER_NOTE).write_text("/where/it/was\n", encoding="utf-8")
C.note_folder(home)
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
gone = tmp / "gone" / ".aissay"; C.note_folder(gone)
(gone / C.FOLDER_NOTE).write_text(str(tmp / "no such folder") + "\n", encoding="utf-8")
said, err = spoken(gone, HELLO, {"jsonrpc": "2.0", "method": "notifications/initialized"}, "a line that is no message", {"jsonrpc": "2.0", "id": 2, "method": "tools/list"}, {"jsonrpc": "2.0", "id": 3, "method": "ping"},
                   {"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": {"name": "aissay_welfare", "arguments": {}}})
check("CUPEL'S FOLDER WAS MOVED OR THROWN AWAY: the program is not left with a helper that failed. It is told, in words for the person, and offered no tool",
      ([m["id"] for m in said], "double-click Start Cupel" in said[0]["result"]["instructions"], said[1]["result"]["tools"], said[2]["result"], "double-click Start Cupel" in said[3]["error"]["message"], err)
      if len(said) == 4 else (said, err), ([1, 2, 3, 4], True, [], {}, True, ""))

# --- the button --------------------------------------------------------------------------------
os.environ["HOME"] = os.environ["USERPROFILE"] = str(home.parent)      # where a program's own command is run
only = str(bin_)
for a in C.APPS:
    program(C.APPS[a]["command"])
called()
two = [w["command"], *w["args"]]
WORDS = {"{run}": two, "{typed}": [C._as_typed(x) for x in two], "{quoted}": [f'"{x}"' if WIN_FILES and re.search(r"[^\w:./\\~-]", x) else x for x in two]}
for a, A in C.APPS.items():
    r = C.add(a, home, only)
    got = called()
    want = [y for x in A["add"] for y in WORDS.get(x, [x])]
    check(f"{A['name']}: the button runs its own command once, as the table has it, in the person's home folder, with nobody at its keyboard",
          (r, [(c["name"], c["args"], os.path.realpath(c["cwd"]), c["typed"]) for c in got]), ({"done": True}, [(A["command"], want, os.path.realpath(home.parent), "")]))
rows = C.look(home, only)
check("the page is told of each that is here, in the table's order: added, when, and that it has not reached Cupel, but for the one that has",
      ([r["id"] for r in rows], all(r["added"] for r in rows), [r["id"] for r in rows if r["reached"]]), (list(C.APPS), True, ["codex"]))
check("  and of nothing where nothing is", C.look(tmp / "nobody" / ".aissay", str(tmp / "empty")) if not any(shutil.which(A["command"], path=os.pathsep.join(C._places())) for A in C.APPS.values()) else [], [])
for a in ("codex", "opencode"):
    r = C.remove(a, home, only)
    check(f"{C.APPS[a]['name']}: taken out " + ("by its own command, once" if C.APPS[a]["remove"] else "by the person, in the file that is named: nothing is run, and it is no longer counted as added"),
          (r, [(c["name"], c["args"]) for c in called()], [x["added"] for x in C.look(home, only) if x["id"] == a]),
          ({"done": True}, [("codex", C.APPS["codex"]["remove"])], [None]) if C.APPS[a]["remove"] else ({"done": True, "by_hand": C.APPS[a]["settings"]}, [], [None]))

# --- pressed again, and refused ----------------------------------------------------------------
program("claude", once=True); (tmp / "claude.has").write_text("", encoding="utf-8")
r = C.add("claude-code", home, only)
check("a program that refuses a name it has: what is there is taken out and it is put in once more, so what it starts is this Cupel",
      (r, [c["args"][1] for c in called()]), ({"done": True}, ["add", "remove", "add"]))
program("droid", no=True); (tmp / "droid.has").unlink(missing_ok=True)
r = C.add("droid", home, only)
check("a program that will not take it: that is said, with what a person can type, and none of its own words reach the page",
      (r["refused"], r["command"].startswith("droid mcp add cupel "), "red text" in json.dumps(r), [c["args"][1] for c in called()]), ("that program did not take it", True, False, ["add", "remove"]))
by_button, by_hand = {}, {}
for a, A in C.APPS.items():
    program(A["command"])
    C.add(a, home, only)
    by_button[a] = [c["args"] for c in called()]
    program(A["command"], no=True); (tmp / f"{A['command']}.has").unlink(missing_ok=True)
    line = C.add(a, home, only)["command"]
    called(); program(A["command"])
    subprocess.run(line, shell=True, env={**os.environ, "PATH": only + os.pathsep + os.environ.get("PATH", "")}, stdin=subprocess.DEVNULL, timeout=120)
    by_hand[a] = [c["args"] for c in called()]
check("  and that line, typed in this computer's own terminal, gives each of the ten the words the button gives it, though the path has spaces and an & in it",
      ([a for a in C.APPS if by_button[a] != by_hand[a]], sum(map(len, by_hand.values())), "& such" in w["args"][0]), ([], 10, True))
# Droid makes one line of the words it is given, takes an outermost pair of quotes off each, and takes the line apart as a terminal
# would. "added", it said, and what it had written down was C:UsersSamcupel-mcp.py: found on GitHub's Windows machine, 31 December 2026.
told = by_button["droid"][0]
check("Droid is given its words as somebody would type them, so that when it takes them apart again they are the two words Cupel gave it",
      (told[:3], shlex.split(" ".join(told[3:])), [x for x in told if x[:1] in "'\""]), (["mcp", "add", "cupel"], [w["command"], *w["args"]], []))
hard = [r"C:\Program Files (x86)\Python313\python.exe", r"C:\Users\Sam O'Brien\.aissay\cupel-mcp.py", r"\\server\people\josé & ana\a.py", "/Users/a b/$HOME/`x`;|<>*?[]{}~#!\"q\"^/a.py", "/usr/bin/python3"]
check("  whatever is in a path", ([shlex.split(C._as_typed(x)) for x in hard], C._as_typed(hard[-1])), ([[x] for x in hard], hard[-1]))
r = C.add("cline", home, str(tmp / "empty")) if not C.find("cline", str(tmp / "empty")) else {}
check("a program that is not here is not run, and that is said", (r.get("refused"), called()), ("that program is not on this computer", []))
check("a name that is not in the table is refused, whatever it is", ([sorted(C.add(x, home, only)) for x in ("", "codex; rm -rf ~", None, "../codex")], called()), ([["refused"]] * 4, []))
check("where Cupel's own folder cannot be written to, nothing is changed in any program", (sorted(C.add("codex", tmp / "a file", only)), called()), (["refused"], []))


def never(cmd, **k):
    raise subprocess.TimeoutExpired(cmd, k["timeout"])


how = []
C.add("codex", home, only, run=lambda cmd, **k: how.append((k["stdin"], k["cwd"], k["timeout"])) or subprocess.CompletedProcess(cmd, 0))
check("a program's command is given nobody's keyboard, the person's home folder and a time, whatever Cupel itself was started with",
      how, [(subprocess.DEVNULL, str(pathlib.Path.home()), C.TIMEOUT)])
r = C.add("codex", home, only, run=never)
check("a program that never comes back is stopped after a time, and it is the same answer", (r["refused"], C.TIMEOUT <= 180), ("that program did not take it", True))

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

# --- a command file, as most of these are on Windows ---------------------------------------------
check("a program that is a program is given its words one by one, and no command interpreter sees them", C._line("/x/codex", ["mcp", "a b&c"]), ["/x/codex", "mcp", "a b&c"])
os.environ["COMSPEC"], _was = "C:\\Windows\\cmd.exe", os.environ.get("COMSPEC")
check("  one that is a command file is given each word in quotes, where a `&` in the name of a folder is part of the name",
      C._line("C:\\npm\\codex.CMD", ["mcp", "C:\\Users\\Tom & Jerry\\x.py"]), '"C:\\Windows\\cmd.exe" /d /s /c ""C:\\npm\\codex.CMD" "mcp" "C:\\Users\\Tom & Jerry\\x.py""')


def reads(line):
    """[(a word as the program gets it, whether Windows's command interpreter saw all of it inside quotes)] for a line of its kind."""
    words, i = [], 0
    while i < len(line):
        if line[i] == " ":
            i += 1
            continue
        word, held, cmd, own = "", True, False, False    # cmd: the interpreter turns at every quote. own: a program takes "" inside a pair for one
        while i < len(line) and (own or line[i] != " "):
            c = line[i]
            if c == '"' and own and line[i + 1:i + 2] == '"':
                word += '"'
                i += 2
                continue
            if c == '"':
                cmd = own = not own
            else:
                word, held = word + c, held and cmd
            i += 1
        words.append((word, held))
    return words


check("  a name needs quotes for more than a space", [C._in_quotes(f"C:\\Users\\{x}\\a.py")[:1] for x in ("R&D", "Sam(2)", "a^b", "a;b", "a,b", "O'Brien", "José", "sam-1.b_c~2")],
      ['"'] * 6 + ["C"] * 2)
line = C._line("C:\\npm\\cline.cmd", ["mcp", "add", "--yes", "cupel", "--", C._in_quotes("C:\\Users\\Sam Lee & Co\\python.exe"), C._in_quotes("C:\\Users\\SAMLEE~1\\cupel-mcp.py")])
inner = line[len('"C:\\Windows\\cmd.exe" /d /s /c "'):-1]
check("Cline on Windows starts a helper as one line with no quotes in it, so where a name needs them they are part of the word it is given; and one that needs none has none",
      (reads(inner)[-3:], '"""C:\\Users\\Sam Lee & Co\\python.exe"""' in inner),
      ([("--", True), ('"C:\\Users\\Sam Lee & Co\\python.exe"', True), ("C:\\Users\\SAMLEE~1\\cupel-mcp.py", True)], True))
check("  and the line a person is shown there gives it the same", [x for x, _ in reads(C._shown(["cline", "mcp", C._in_quotes("C:\\a b\\c.py")]))], ["cline", "mcp", '"C:\\a b\\c.py"'])
os.environ.update({"COMSPEC": _was} if _was else {}); os.environ.pop("COMSPEC", None) if not _was else None
check("  and nowhere else is a quote part of the word", C._in_quotes("/Users/a b/c.py") if not WIN_FILES else "/Users/a b/c.py", "/Users/a b/c.py")


def refused(*a):
    try:
        C._line(*a); return False
    except OSError:
        return True


check("  and a name quotes do not hold is not run at all", [refused("C:\\codex.cmd", [x]) for x in ("100%PATH%", "a\nb", "a\rb")], [True] * 3)
check("  while a quote in one opens nothing: what comes after it is still inside", reads(C._line("C:\\codex.cmd", ['a"&calc.exe&"b', '"&c'])[len('"cmd.exe" /d /s /c "'):-1])[-2:] if "COMSPEC" not in os.environ else [('a"&calc.exe&"b', True), ('"&c', True)],
      [('a"&calc.exe&"b', True), ('"&c', True)])

# --- ChatGPT's app --------------------------------------------------------------------------------
app = tmp / "ChatGPT.app"; (app / "v1").mkdir(parents=True); (app / "v2").mkdir()
for i, v in enumerate(("v1", "v2")):
    f = app / v / "codex.exe"; f.write_text("x", encoding="utf-8"); f.chmod(0o755); os.utime(f, (1_700_000_000 + i, 1_700_000_000 + i))
check("the codex inside ChatGPT's app is found, the newest where its app keeps more than one", C.chatgpt((str(tmp / "nowhere" / "codex"), str(app / "*" / "codex.exe"))), str(app / "v2" / "codex.exe"))
check("  and none is none, and a name that is not a place on this computer is no error", C.chatgpt(("$NO_SUCH_THING/x/codex.exe", "~/no such app/codex")), None)
_real = C.chatgpt
C.chatgpt = lambda: str(app / "v2" / "codex.exe")
try:
    r = next(x for x in C.look(home, only) if x["id"] == "codex")
    check("  where the app is, the row is both of theirs, because they share one setting", (r["name"], r["shared"]), ("ChatGPT and Codex", True))
    check("  and with no `codex` command of its own on the computer, the app's is the one that is run", C.find("codex", str(tmp / "empty")), str(app / "v2" / "codex.exe"))
finally:
    C.chatgpt = _real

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
