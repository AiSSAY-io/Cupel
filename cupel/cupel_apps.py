#!/usr/bin/env python3
# Copyright © 2026 AiSSAY, Inc. All rights reserved.
# Use is governed by the LICENSE file that ships with this copy.
"""
cupel_apps.py — Cupel put into the other assistants on this computer (20.13.0).

Until 20.13.0 a person's own assistant could reach Cupel only if it was
Claude, in Claude's desktop app. Most programs with an assistant in them can
start a helper of this kind, and ten of them have a command that adds one.
Cupel looks for those ten, and its page offers each one it finds with one
button. Pressed, it runs THE PROGRAM'S OWN COMMAND, so what is changed is
changed by the program itself, in its own settings, and its own command
takes it out again. Cupel does not open another program's settings, to read
them or to write them: they hold keys.

    python3 cupel_apps.py                 what is on this computer, and what Cupel has been added to
    python3 cupel_apps.py add codex       what the button does
    python3 cupel_apps.py remove codex

WHAT A PROGRAM IS TOLD TO START is the Python that runs Cupel and a small
file in the person's own AiSSAY folder (`~/.aissay/cupel-mcp.py`), which
goes on to wherever Cupel's folder is now. So moving Cupel, or getting a new
one, breaks nothing: each start of Cupel writes down where it is.

WHAT IS SHOWN IS WHAT IS KNOWN. "Added" is that Cupel added it, by Cupel's
own note. "It has reached Cupel" is that the program has in fact started the
helper since, by the name it gives itself. Nothing is asked of the program
to find out: some of them start every helper they have when they are asked
for a list.
"""
from __future__ import annotations

import datetime
import json
import os
import pathlib
import re
import shlex
import shutil
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
NAME = "cupel"                           # what Cupel is called in another program's settings
FOLDER_NOTE = "cupel-folder"             # one line: where Cupel's folder is
STARTER = "cupel-mcp.py"                 # what another program starts
ADDED = "cupel-added.json"               # which programs Cupel was added to from here, and when
CLAUDE_APP = "claude-app"                # and, in the same file, when the page last handed Claude's app the file that adds it (20.13.1)
TIMEOUT = 120                            # a program's own command, on a slow computer, the first time it is run
PLAIN = re.compile(r"[\w:./\\~-]+")       # a word none of Windows's terminals does anything to

# id: what it is called by the people who use it, its command, what adds Cupel ({run} is what to start, in two words; {typed} and
# {quoted} are the same two for a program that takes them apart again, `_as_typed` and `_in_quotes`), what takes
# it out again, and the name it gives itself when it reaches a helper. Each of these was run for real, in a home of its own, with
# a stand-in for its model: added, a job done in it, its word on the page, and taken out again (.github/lab in Cupel's repository).
APPS = {
    "claude-code": {"name": "Claude Code", "command": "claude", "add": ["mcp", "add", "--scope", "user", NAME, "--", "{run}"],
                    "remove": ["mcp", "remove", "--scope", "user", NAME], "says": ("claude-code",)},
    "codex": {"name": "Codex", "command": "codex", "add": ["mcp", "add", NAME, "--", "{run}"], "remove": ["mcp", "remove", NAME], "says": ("codex",)},
    "gemini": {"name": "Gemini CLI", "command": "gemini", "add": ["mcp", "add", "--scope", "user", NAME, "{run}"],
               "remove": ["mcp", "remove", "--scope", "user", NAME], "says": ("gemini",)},
    "copilot": {"name": "GitHub Copilot CLI", "command": "copilot", "add": ["mcp", "add", NAME, "--", "{run}"], "remove": ["mcp", "remove", NAME], "says": ("copilot",)},
    "grok": {"name": "Grok Build", "command": "grok", "add": ["mcp", "add", "--scope", "user", NAME, "--", "{run}"],
             "remove": ["mcp", "remove", "--scope", "user", NAME], "says": ("grok",)},
    "qwen": {"name": "Qwen Code", "command": "qwen", "add": ["mcp", "add", "--scope", "user", NAME, "{run}"],
             "remove": ["mcp", "remove", "--scope", "user", NAME], "says": ("qwen",)},
    "droid": {"name": "Droid", "command": "droid", "add": ["mcp", "add", NAME, "{typed}"], "remove": ["mcp", "remove", NAME], "says": ("droid", "factory")},
    "opencode": {"name": "OpenCode", "command": "opencode", "add": ["mcp", "add", NAME, "--", "{run}"], "remove": None, "settings": "~/.config/opencode/opencode.json", "says": ("opencode",)},
    "kilo": {"name": "Kilo Code", "command": "kilo", "add": ["mcp", "add", NAME, "--", "{run}"], "remove": None, "settings": "~/.config/kilo/kilo.json", "says": ("kilo",)},      # (these two have no command for that, so where it is
    # written down is said, and the person takes it out: Cupel does not open another program's settings)
    "cline": {"name": "Cline", "command": "cline", "add": ["mcp", "add", "--yes", NAME, "--", "{quoted}"], "remove": ["mcp", "remove", NAME], "says": ("cline",)},
}

START = '''\
# Written by Cupel. An assistant's program starts this, and this goes on to Cupel, wherever Cupel's folder is now: each start
# of Cupel writes that down in the file called cupel-folder, beside this one. It reads that line and opens nothing else.
import json
import os
import runpy
import sys

here = os.path.dirname(os.path.abspath(__file__))
try:
    with open(os.path.join(here, "cupel-folder"), encoding="utf-8") as f:
        folder = f.read().strip()
except OSError:
    folder = ""
part = os.path.join(folder, "cupel_connect.py")
if folder and os.path.isfile(part):
    sys.path.insert(0, folder)
    sys.argv = [part, "--mcp"]
    runpy.run_path(part, run_name="__main__")
else:
    # Cupel's folder was moved or put in the bin. The program is told, so that the assistant can say so; it is not left with a helper that failed
    WHY = ("Cupel is not where it was on this computer, so nothing can be told to it now. Say so to the person, if it comes up: they "
           "can open the Cupel folder and double-click Start Cupel once, and start this program again. If they took Cupel off this "
           "computer on purpose, they can take it out of this program as well.")
    for line in sys.stdin:
        try:
            m = json.loads(line)
        except ValueError:
            continue
        if not isinstance(m, dict) or "id" not in m or "method" not in m:
            continue
        said = {"initialize": {"protocolVersion": (m.get("params") or {}).get("protocolVersion") or "2025-06-18", "capabilities": {"tools": {}},
                               "serverInfo": {"name": "cupel", "version": "0"}, "instructions": WHY}, "ping": {}, "tools/list": {"tools": []}}.get(m["method"])
        out = {"result": said} if said is not None else {"error": {"code": -32601, "message": WHY}}
        sys.stdout.write(json.dumps({"jsonrpc": "2.0", "id": m["id"], **out}) + "\\n")
        sys.stdout.flush()
'''


# ChatGPT's app for a computer has Codex in it, and the two share one setting (OpenAI's guide to MCP servers, read on 31 December
# 2026). So where the app is, what adds Cupel to Codex adds it to both, and where there is no `codex` command the app's own is used.
# We have tried Codex. We have not tried the app, and the page says so until it has reached Cupel on that computer.
CHATGPT = ("/Applications/ChatGPT.app/Contents/Resources/codex", "~/Applications/ChatGPT.app/Contents/Resources/codex",       # a Mac
           "$LOCALAPPDATA/OpenAI/Codex/bin/codex.exe", "$LOCALAPPDATA/OpenAI/Codex/bin/*/codex.exe")                           # Windows


def chatgpt(places=CHATGPT):
    """The `codex` inside ChatGPT's app on this computer, or None."""
    import glob
    for p in places:
        there = [f for f in glob.glob(os.path.expanduser(os.path.expandvars(p))) if os.path.isfile(f) and os.access(f, os.X_OK)]
        if there:
            return max(there, key=os.path.getmtime)      # its app keeps one for each version it had
    return None


def called(name) -> str:
    """What people call a program, from the name it gives itself; one that is
    not in the table keeps its own. "" for a record with none: it is from
    before 20.13.0, or its assistant did not come by this way."""
    n = " ".join(str(name or "").split())
    for A in APPS.values():
        if any(x in n.lower() for x in A["says"]):
            return A["name"]
    return "Claude" if "claude" in n.lower() else n[:40]


def _home(home=None) -> pathlib.Path:
    import cupel_start
    return pathlib.Path(home) if home else cupel_start.default_home()


def note_folder(home=None) -> bool:
    """Write down where Cupel is, and the small file that goes there. Done at
    each start, so that a Cupel that was moved, or a newer one, is the one
    that answers. Never an error: Cupel itself does not need either."""
    h = _home(home)
    try:
        h.mkdir(parents=True, exist_ok=True)
        for name, text in ((FOLDER_NOTE, str(HERE) + "\n"), (STARTER, START)):
            p = h / name
            if not p.is_file() or p.read_text(encoding="utf-8") != text:
                p.write_text(text, encoding="utf-8")
        return True
    except OSError:
        return False


def what_to_start(home=None) -> dict:
    """{"command", "args"}: what any program that takes a helper of this kind
    has to be told, by hand where it has no command of its own for it."""
    return {"command": os.path.abspath(sys.executable), "args": [str(_home(home) / STARTER)]}


def _places() -> list:
    """Where programs land that a window opened by a double-click may not
    have been told of: those of these places that are on this computer."""
    h = pathlib.Path.home()
    own = [pathlib.Path(os.environ[k]) / rest for k, rest in (("APPDATA", "npm"), ("LOCALAPPDATA", "Programs"), ("LOCALAPPDATA", "Microsoft/WinGet/Links")) if os.environ.get(k)]
    node = sorted((h / ".nvm" / "versions" / "node").glob("*/bin"), reverse=True)[:3]
    return [str(p) for p in (h / ".local/bin", h / ".npm-global/bin", h / ".bun/bin", h / ".volta/bin", *node, "/opt/homebrew/bin", "/usr/local/bin",
                             h / ".claude/local", *own, h / "scoop/shims") if os.path.isdir(p)]


def find(app, path=None):
    """Where a program is on this computer, or None."""
    if path is None:
        path = os.pathsep.join([os.environ.get("PATH", ""), *_places()])
    return shutil.which(APPS[app]["command"], path=path) or (chatgpt() if app == "codex" else None)


def _read(p) -> dict:
    try:
        got = json.loads(p.read_text(encoding="utf-8"))
        return got if isinstance(got, dict) else {}
    except (OSError, ValueError):
        return {}


def note_handed(home=None) -> None:
    """The page has just handed Claude's app the file that adds Cupel to it.
    Whether the person then pressed Install is Claude's to know; what is
    known here is when they were last on their way to it."""
    p = _home(home) / ADDED
    try:
        p.write_text(json.dumps({**_read(p), CLAUDE_APP: datetime.datetime.now(datetime.timezone.utc).isoformat()}), encoding="utf-8")
    except OSError:
        pass


def look(home=None, path=None) -> list:
    """The programs on this computer Cupel can be put into, in the table's
    order: [{"id", "name", "added": when, or None, "reached": when, or None,
    "removable": whether its own command takes a helper out again, "settings":
    where it is written down, for one that has none, "shared": whether
    ChatGPT's app is here and has what Codex has}]."""
    from cupel_connect import REACHED_FILE
    h, app = _home(home), chatgpt()
    added, reached = _read(h / ADDED), {str(k).lower(): v for k, v in _read(h / REACHED_FILE).items()}
    return [{"id": a, "name": "ChatGPT and Codex" if a == "codex" and app else A["name"], "added": added.get(a), "removable": A["remove"] is not None, "settings": A.get("settings"),
             "reached": max((v for k, v in reached.items() if any(s in k for s in A["says"])), default=None), "shared": bool(a == "codex" and app)}
            for a, A in APPS.items() if a in added or find(a, path)]


def _line(where, args):
    """What is run. On Windows most of these programs are a `.cmd` file, which
    Windows gives to its command interpreter, and to that one a `&` or a `^`
    in an argument is a command of its own unless the argument is in quotes.
    So each is in quotes there. Quotes do not hold a `%`; a path with one in
    it is not run, and the page shows what to type."""
    if not where.lower().endswith((".cmd", ".bat")):
        return [where, *args]
    if any(c in a for a in (where, *args) for c in "%\r\n"):
        raise OSError("a name that a command file cannot be given")
    return '"' + os.environ.get("COMSPEC", "cmd.exe") + '" /d /s /c "' + " ".join(map(_one, (where, *args))) + '"'


def _one(word: str) -> str:
    """A word in quotes for Windows's command interpreter. A quote that is
    part of the word (`_in_quotes`) is two of them there: the interpreter
    never sees the word outside a pair, and the program sees one."""
    return '"' + word.replace('"', '""') + '"'


def _as_typed(word: str) -> str:
    """A word the way somebody would type it in a terminal. Droid puts the
    words it is given into one line and takes that apart again by a
    terminal's rules: every stroke of a Windows path was gone from what it
    had written down, and a space in a person's name made two words of one.
    It said "added", and never started anything (GitHub's Windows machine,
    31 December 2026). Quotes do not help: it takes the outermost pair off."""
    return re.sub(r"([^\w@%+=:,./-])", r"\\\1", word)


def _in_quotes(word: str) -> str:
    """A word as Cline has to write it down on Windows, where it starts a
    helper as one line for the command interpreter and puts no quotes in it:
    from a home folder called "Sam Lee" nothing was started, and it said
    nothing (GitHub's Windows machine, 31 December 2026). A name with nothing
    in it that needs them is left as it is, and so is every one elsewhere."""
    return f'"{word}"' if os.environ.get("COMSPEC") and not PLAIN.fullmatch(word) else word


def _shown(words) -> str:
    """The same words, as a person types them in a terminal of their own.
    Windows names its command interpreter, and both of its terminals take a
    pair of double quotes."""
    if os.environ.get("COMSPEC"):
        return " ".join(x if PLAIN.fullmatch(x) else _one(x) for x in words)
    return shlex.join(words)


def _ask(app, what, home=None, path=None, run=None) -> dict:
    """Run the program's own command. {"done": True}, or {"refused": why, "command": what to type}."""
    A = APPS.get(str(app))
    if A is None or A[what] is None:
        return {"refused": "Cupel does not know that program" if A is None else "that program has no command for taking one out"}
    w = what_to_start(home)
    start = [w["command"], *w["args"]]
    words = {"{run}": start, "{typed}": [_as_typed(s) for s in start], "{quoted}": [_in_quotes(s) for s in start]}
    args = [y for x in A[what] for y in words.get(x, [x])]
    by_hand = _shown([A["command"], *args])
    where = find(app, path)
    if where is None:
        return {"refused": "that program is not on this computer", "command": by_hand}
    try:
        # in the person's home folder, so that nothing is added to a project; and with nobody at its keyboard, so that it asks nothing
        r = (run or subprocess.run)(_line(where, args), cwd=str(pathlib.Path.home()), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=TIMEOUT,
                                    env={**os.environ, "PATH": os.pathsep.join([str(pathlib.Path(where).parent), os.environ.get("PATH", ""), *_places()])})
        ok = r.returncode == 0
    except (OSError, subprocess.SubprocessError):
        ok = False
    return {"done": True} if ok else {"refused": "that program did not take it", "command": by_hand}


def add(app, home=None, path=None, run=None) -> dict:
    """Put Cupel into one program. Three of the ten refuse a name they have
    already, so where the first try is refused, a Cupel that is there is
    taken out and it is tried once more: what it starts may be another
    Python by now."""
    if not note_folder(home):
        return {"refused": "Cupel's own folder in your home folder could not be written to"}
    p = _home(home) / ADDED
    r = _ask(app, "add", home, path, run)
    if not r.get("done") and "command" in r and find(app, path) and _ask(app, "remove", home, path, run).get("done"):
        r = _ask(app, "add", home, path, run)
    if r.get("done"):
        p.write_text(json.dumps({**_read(p), app: datetime.datetime.now(datetime.timezone.utc).isoformat()}), encoding="utf-8")
    return r


def remove(app, home=None, path=None, run=None) -> dict:
    """Take Cupel out of one program. Two have no command for that: there the
    person does it, in the file the page names, and what is done here is that
    it is no longer counted as added."""
    p, A = _home(home) / ADDED, APPS.get(str(app))
    r = {"done": True, "by_hand": A["settings"]} if A is not None and A["remove"] is None else _ask(app, "remove", home, path, run)
    if r.get("done"):
        p.write_text(json.dumps({k: v for k, v in _read(p).items() if k != app}), encoding="utf-8")
    return r


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if len(argv) == 2 and argv[0] in ("add", "remove") and argv[1] in APPS:
        r = (add if argv[0] == "add" else remove)(argv[1])
        print(f"{APPS[argv[1]]['name']}: " + (f"it has no command for that. Remove the part called {NAME} from {r['by_hand']}" if r.get("by_hand") else "done" if r.get("done")
                                              else r["refused"] + (f". By hand: {r['command']}" if r.get("command") else "")))
        return 0 if r.get("done") else 1
    if argv:
        print(__doc__)
        return 0 if {"-h", "--help"} & set(argv) else 2
    here = look()
    for a in here:
        print(f"{a['name']:<20} {'added ' + a['added'][:10] if a['added'] else 'not added':<18} {'reached Cupel ' + a['reached'][:16] if a['reached'] else ''}")
    if not here:
        print("None of the ten programs Cupel can be put into is on this computer: " + ", ".join(A["name"] for A in APPS.values()) + ".")
    print("\nAny other program that takes a helper over MCP starts this one with:\n" + json.dumps({"mcpServers": {NAME: what_to_start()}}, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
