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
takes it out again. Which ten, and how each is asked, is in other_apps.py:
Tally and Trial Plate are put into the same ones the same way.

    python3 cupel_apps.py                 what is on this computer, and what Cupel has been added to
    python3 cupel_apps.py add codex       what the button does
    python3 cupel_apps.py remove codex

WHAT A PROGRAM IS TOLD TO START is the Python that runs Cupel and a small
file in the person's own AiSSAY folder (`~/.aissay/cupel-mcp.py`), which
goes on to wherever Cupel's folder is now. So moving Cupel, or getting a new
one, breaks nothing: each start of Cupel writes down where it is. On a Mac
it goes on to a copy of the part it needs, kept beside it (`keep_part`).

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
import sys

import other_apps
from other_apps import APPS, _read, called, known             # noqa: F401 - the page asks for these by this name

HERE = pathlib.Path(__file__).resolve().parent
NAME = "cupel"                           # what Cupel is called in another program's settings
FOLDER_NOTE = "cupel-folder"             # one line: where Cupel's folder is. On a Mac a second: which copy of its part to start (20.13.2)
STARTER = "cupel-mcp.py"                 # what another program starts
PART = "cupel-part"                      # and, on a Mac, the part of Cupel it goes on to, a folder for each version of it
# What that part is: all that `cupel_connect.py --mcp` can come to read, and no more. A suite works it out from the code and holds this to it.
PARTS = ("VERSION", "WELFARE_STEWARDSHIP.md", "anchor.py", "attest.py", "chain.py", "computer_key.py", "continuity.py", "cupel_apps.py", "cupel_connect.py", "cupel_start.py",
         "cupel_tools.json", "deep.py", "evidence_grade.py", "forge_coherent.py", "games.py", "honest_eval.py", "instrument.py", "kid_safety.py", "kms.py",
         "local_server.py", "observation.py", "other_apps.py", "rawkey.py", "redact.py", "ring.py", "store.py", "util.py", "welfare.py", "welfare_briefing.py")
ADDED = "cupel-added.json"               # which programs Cupel was added to from here, and when
CLAUDE_APP = "claude-app"                # and, in the same file, when the page last handed Claude's app the file that adds it (20.13.1)

START = '''\
# Written by Cupel. An assistant's program starts this, and this goes on to Cupel, wherever Cupel's folder is now: each start
# of Cupel writes that down in the file called cupel-folder, beside this one. It reads that note and opens nothing else.
#
# On a Mac the note has a second line, a copy of the part of Cupel that is needed here, beside this file. A Mac keeps other apps
# out of Downloads, Documents and the Desktop, and that is where most people have Cupel: started from there it was refused, or
# the Mac asked whether the other app may read that whole folder. So nothing in Cupel's folder is opened. Whether it is
# still there is asked, which a Mac allows, and with a limit on the wait, so that no question on the screen can hold this up.
import json
import os
import runpy
import sys
import threading

here = os.path.dirname(os.path.abspath(__file__))
try:
    with open(os.path.join(here, "cupel-folder"), encoding="utf-8") as f:
        folder, own = (f.read().splitlines() + ["", ""])[:2]
except OSError:
    folder = own = ""


def gone(path, said):
    try:
        os.stat(path)
    except (FileNotFoundError, NotADirectoryError):
        said.append(True)
    except OSError:
        pass


said = []
look = threading.Thread(target=gone, args=(os.path.join(folder, "cupel_connect.py"), said), daemon=True)
look.start()
look.join(3)
part = os.path.join(here, own, "cupel_connect.py") if own else os.path.join(folder, "cupel_connect.py")
if folder and not said and os.path.isfile(part):
    sys.path.insert(0, os.path.dirname(part))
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


def _home(home=None) -> pathlib.Path:
    import cupel_start
    return pathlib.Path(home) if home else cupel_start.default_home()


def keep_part(h) -> str:
    """Put the part of Cupel another program starts beside the small file it
    is told to start, and say which folder of it is this Cupel's.

    A MAC KEEPS OTHER APPS OUT of Downloads, Documents and the Desktop, and
    most people have Cupel in one of them. To the Mac, a helper that ChatGPT's
    app starts is ChatGPT. So the Mac either asked whether ChatGPT may read
    the whole of that folder, for one small file in it, or asked nothing and
    refused (D251). The person's own AiSSAY folder is none of those places.

    A folder for each version, and the one before is kept (other_apps.keep)."""
    return f"{PART}/" + other_apps.keep(h / PART, {name: (HERE / name).read_bytes() for name in PARTS})


def note_folder(home=None, mac=None) -> bool:
    """Write down where Cupel is, and the small file that goes there. Done at
    each start, so that a Cupel that was moved, or a newer one, is the one
    that answers. Never an error: Cupel itself does not need either."""
    h = _home(home)
    try:
        h.mkdir(parents=True, exist_ok=True)
        own = keep_part(h) + "\n" if (other_apps.on_mac() if mac is None else mac) else ""      # first the part, whole, and then the note that sends anybody to it
        for name, text in ((FOLDER_NOTE, str(HERE) + "\n" + own), (STARTER, START)):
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
    order (other_apps.look), each with when it last reached Cupel, or None."""
    from cupel_connect import REACHED_FILE
    reached = {str(k).lower(): v for k, v in _read(_home(home) / REACHED_FILE).items()}
    return [{**r, "reached": max((v for k, v in reached.items() if any(s in k for s in APPS[r["id"]]["says"])), default=None)} for r in other_apps.look(_home(home) / ADDED, path)]


def add(app, home=None, path=None, run=None) -> dict:
    """Put Cupel into one program."""
    if not note_folder(home):
        return {"refused": "Cupel's own folder in your home folder could not be written to"}
    return other_apps.add(app, NAME, what_to_start(home), _home(home) / ADDED, path, run)


def remove(app, home=None, path=None, run=None) -> dict:
    """Take Cupel out of one program."""
    return other_apps.remove(app, NAME, what_to_start(home), _home(home) / ADDED, path, run)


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
        print("Cupel found none of the programs it can be put into on this computer: " + ", ".join(known()) + ".")
    print("\nAny other program that takes a helper over MCP starts this one with:\n" + json.dumps({"mcpServers": {NAME: what_to_start()}}, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
