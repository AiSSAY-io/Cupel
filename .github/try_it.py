# Copyright © 2026 AiSSAY, Inc. All rights reserved.
# Use is governed by the LICENSE file in the folder above this one.
"""
try_it.py — Cupel used the way a person uses it, on whatever computer this is.

GitHub runs this on a Windows, a Mac and a Linux machine each time Cupel
changes. Nothing is installed first. The home folder is a new one, and its
name has letters most programs were not tried with.

  1. Start Cupel is run, as a double-click runs it, and its page is opened.
     What is on it is the sample.
  2. The file that adds Cupel to Claude is unpacked, as Claude's app does
     it, and started, and spoken to the way that app speaks to it: its tools
     are listed, and a report is left.
  3. "Show my assistant" is pressed, and the page shows that report, letter
     for letter.
  4. The window is closed, and Cupel is no longer there.

    python .github/try_it.py          from the folder this repository is
    python .github/try_it.py --apples-own    on a Mac, with no Python to be found but
                                      the one Apple's developer tools bring
"""
import json
import os
import pathlib
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
import zipfile

for stream in (sys.stdout, sys.stderr):
    stream.reconfigure(encoding="utf-8", errors="backslashreplace")
TOP = pathlib.Path(__file__).resolve().parent.parent
ON_WINDOWS = os.name == "nt"
WORDS = {"mood": {"word": "静かな満足", "colour": "green"}, "to_the_person": "Merci — “clear brief”. مرحبا \U0001F33F"}
tmp = pathlib.Path(tempfile.mkdtemp(prefix="cupel "))
home = tmp / "Zoë Ağaoğlu"
home.mkdir()
env = {k: v for k, v in os.environ.items() if not k.startswith(("AISSAY_", "CUPEL_", "PYTHON"))}
env.update(HOME=str(home), USERPROFILE=str(home), CUPEL_START_NO_OPEN="1")
APPLES_OWN = "--apples-own" in sys.argv
if APPLES_OWN:                      # many a Mac has this one and no other, and until 20.13.0 Cupel said it was too old
    only = tmp / "only node"
    only.mkdir()
    (only / "node").symlink_to(shutil.which("node"))
    env.update(PATH=f"{only}:/usr/bin:/bin:/usr/sbin:/sbin", CUPEL_START_PLACES="")
if ON_WINDOWS:                      # where Windows keeps a person's temporary files: inside their own folder
    (home / "AppData" / "Local" / "Temp").mkdir(parents=True)
    env.update(TEMP=str(home / "AppData" / "Local" / "Temp"), TMP=str(home / "AppData" / "Local" / "Temp"))
bad = []


def check(name, got, want=True):
    ok = got == want
    print(("ok    " if ok else "FAIL  ") + name + ("" if ok else f"\n        got  {got!r}\n        want {want!r}"), flush=True)
    if not ok:
        bad.append(name)


class Program:
    """One of them, started, with every line it says kept as it comes."""
    def __init__(self, cmd, cwd):
        self.p = subprocess.Popen([str(c) for c in cmd], cwd=str(cwd), env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                  stderr=subprocess.STDOUT, **({} if ON_WINDOWS else {"start_new_session": True}))
        self.said = []
        threading.Thread(target=self._read, daemon=True).start()

    def _read(self):
        for line in iter(self.p.stdout.readline, b""):
            self.said.append(line.decode("utf-8", "replace").rstrip("\r\n"))

    def wait_for(self, what, seconds):
        end = time.time() + seconds
        while time.time() < end:
            for line in self.said:
                m = re.search(what, line)
                if m:
                    return m
            if self.p.poll() is not None:
                time.sleep(0.5)
                return next((m for m in (re.search(what, line) for line in self.said) if m), None)
            time.sleep(0.1)

    def close(self):
        """What closing its window does: it, and everything it started, end."""
        if ON_WINDOWS:
            subprocess.run(["taskkill", "/T", "/F", "/PID", str(self.p.pid)], capture_output=True)
        else:
            os.killpg(self.p.pid, signal.SIGTERM)
        self.p.wait(30)


def ask(url, body=None):
    data = None if body is None else json.dumps(body).encode()
    with urllib.request.urlopen(urllib.request.Request(url, data, {"Content-Type": "application/json"}), timeout=30) as r:
        return r.read().decode("utf-8")


# ---- before anything: a double-click inside the zip, which Windows shows as if it were a folder. It takes that one file out.
if ON_WINDOWS:
    alone = tmp / "Temp1_cupel.zip"
    alone.mkdir()
    shutil.copy(TOP / "Start Cupel.bat", alone)
    said = subprocess.run([os.environ.get("COMSPEC", "cmd.exe"), "/d", "/c", "Start Cupel.bat"], cwd=str(alone), env=env, stdin=subprocess.DEVNULL,
                          capture_output=True, text=True, errors="replace", timeout=60).stdout
    check("started from inside the zip, it says so, says what to do, and stops", ("Extract All" in said, len(said.splitlines()) < 12), (True, True))

# ---- 1. the double-click
start = [os.environ.get("COMSPEC", "cmd.exe"), "/d", "/c", "Start Cupel.bat", "--no-browser"] if ON_WINDOWS else \
    ["/bin/bash", str(TOP / "Start Cupel.command"), "--no-browser"]
cupel = Program(start, TOP)
at = cupel.wait_for(r"Open: +(http://127\.0\.0\.1:\d+)/", 300)
if not at:
    print("Cupel did not start. It said:\n" + "\n".join("    " + line for line in cupel.said))
    raise SystemExit(1)
url = at.group(1)
check("Start Cupel opens Cupel, from nothing, for a person whose name is not plain letters",
      ([line.strip() for line in cupel.said if "Cupel is on" in line], "<title>" in ask(url + "/")), (["Cupel is on."], True))
check("  its window says nothing a person would have to look up",
      [line for line in cupel.said if re.search(r"warning|error|traceback|\.py\b|\bpip\b|master\.key", line, re.I)], [])
if APPLES_OWN:
    version = lambda p: subprocess.run([p, "-c", "import sys; print(sys.version)"], capture_output=True, text=True, timeout=60).stdout
    on = (home / ".aissay" / "cupel-python").read_text(encoding="utf-8").strip()
    check(f"  on the Python Apple's developer tools bring, which is {version('/usr/bin/python3').split(' ')[0]}", version(on), version("/usr/bin/python3"))
sample = json.loads(ask(url + "/state"))
check("  and what is on the page first is the sample", (sample.get("demo"), "DEMO" in str(sample.get("task", ""))), (True, True))

# ---- 2. the file that adds it to Claude
box = tmp / "as Claude unpacks it"
with zipfile.ZipFile(TOP / "Add Cupel to Claude.mcpb") as z:
    z.extractall(box)
how = json.loads((box / "manifest.json").read_text(encoding="utf-8"))["server"]["mcp_config"]
node = shutil.which(how["command"], path=env["PATH"])
claude = Program([node, *(a.replace("${__dirname}", str(box)) for a in how["args"])], tmp)


def say(message):
    claude.p.stdin.write((json.dumps(message, ensure_ascii=False) + "\n").encode("utf-8"))
    claude.p.stdin.flush()


def answer(number, seconds=120):
    m = claude.wait_for(r'^\{.*"id": ?%d\b.*$' % number, seconds)
    return json.loads(m.group(0)).get("result", {}) if m else {}


say({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18", "capabilities": {},
                                                                   "clientInfo": {"name": "try_it", "version": "0"}}})
hello = answer(1)
say({"jsonrpc": "2.0", "method": "notifications/initialized"})
say({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
tools = [t["name"] for t in answer(2).get("tools", [])]
check("the file that adds Cupel to Claude starts, says it is Cupel, and offers its tools",
      ((hello.get("serverInfo") or {}).get("name"), "aissay_welfare" in tools, len(tools) > 5), ("cupel", True, True))
say({"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "aissay_welfare", "arguments": {"report": WORDS, "task": "tâche n° 1"}}})
got = answer(3)
said = ((got.get("content") or [{}])[0]).get("text", "")
check("  a report left through it is recorded, on the Python that Start Cupel settled on", (got.get("isError"), '"recorded"' in said), (False, True))

# ---- 3. on the page
check("the page is asked to show the person's own assistant, and does", json.loads(ask(url + "/own", {})).get("showing"), "own")
seen = json.loads(ask(url + "/state"))
check("  and what it shows is the report, letter for letter, in every alphabet it was written in",
      (seen.get("mood"), seen.get("line"), seen.get("task"), bool(seen.get("demo"))),
      (WORDS["mood"], WORDS["to_the_person"], "tâche n° 1", False))

# ---- 4. and it ends
claude.p.stdin.close()
check("when Claude's app closes, what it started ends by itself", claude.p.wait(30), 0)
cupel.close()
time.sleep(1)
try:
    ask(url + "/")
    gone = False
except OSError:
    gone = True
check("when the window is closed, Cupel is off", gone)
# (what fetches the add-on, the first time, keeps its own things where such programs do: those are not Cupel's)
theirs = {"appdata", "library", ".cache", ".config", ".local", ".rustup", ".cargo"}
check("Cupel left one folder in the person's home, and nothing else", sorted(p.name for p in home.iterdir() if p.name.lower() not in theirs), [".aissay"])
shutil.rmtree(tmp, ignore_errors=True)
if bad:
    print("\nWhat Start Cupel said:\n" + "\n".join("    " + line for line in cupel.said))
    print("\nWhat the other said:\n" + "\n".join("    " + line[:400] for line in claude.said))
print(f"\n{'EVERY STEP WORKS' if not bad else str(len(bad)) + ' STEP(S) DID NOT WORK'} on {sys.platform}, Python {sys.version.split()[0]}")
sys.exit(1 if bad else 0)
