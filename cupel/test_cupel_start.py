# Copyright © 2026 AiSSAY, Inc. All rights reserved.
# Use is governed by the LICENSE file that ships with this copy.
"""
test_cupel_start.py — what a double-click runs, held to what a person who has
never opened a terminal needs from it: it finds a way to run Cupel without
putting anything into the person's own Python, it does the slow part once,
and every way it can fail ends in plain words and what to do, never a
traceback. The four launchers hand over to it and say what to do when the
computer has no Python at all.

Nothing here starts Cupel's server from this folder: a launcher looks for a
log beside the code it runs from, and a suite opens the logs it made and no
others (D195). The launch itself is run from inside a built archive, by
test_ring_release.py.
"""
import io, os, pathlib, re, shutil, subprocess, sys, tempfile, contextlib

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import testenv as _te                                         # noqa: E402
# THIS SUITE DRIVES COMMANDS AS CHILD PROCESSES. A declaration that executes —
# `static_check` rule 11 looks for this call.
_te.require_child_execution("test_cupel_start")
# WHAT A COMPUTER HAS TO DOUBLE-CLICK WITH. The two launchers are run for real by the program that runs them on a person's
# computer: a `.command` by bash, a `.bat` by Windows' own cmd. Each computer has one of the two, and runs its own.
BASH = next((b for b in ("/bin/bash", "/usr/bin/bash") if os.path.exists(b)), None)
CMD = shutil.which("cmd.exe")
FLOOR = 39 if BASH else 33
RAN, fails = [], []


def check(name, got, want=True):
    RAN.append(name)
    if got != want:
        fails.append(name)
        print(f" FAIL {name}: got {got!r} want {want!r}")


import cupel_start as S                                        # noqa: E402
import ring                                                    # noqa: E402

tmp = pathlib.Path(tempfile.mkdtemp(prefix="cupel_start_"))

# --- what it needs, and whether a Python has it --------------------------------------------------
check("Cupel needs one thing beyond Python itself, and the starter names it the way the folder's own list does",
      (S.NEEDS, any(l.split("#")[0].strip().startswith("cryptography") for l in (HERE / "requirements.txt").read_text(encoding="utf-8").splitlines())),
      (["cryptography>=3.4.8"], True))


def fake_python(name, code):
    """A stand-in for a Python: a program that answers `-c "import cryptography"` with the exit code given."""
    return _te.stand_in(tmp, name, f"raise SystemExit({code})\n")


check("a Python that can load it is ready", S.ready(sys.executable), True)
check("  one that cannot is not", S.ready(fake_python("py-without", 1)), False)
check("  and one that is not there at all is not, with no error raised", S.ready(str(tmp / "no-such-python")), False)

# --- the private place: made once, never in the person's own Python ----------------------------
class Runner:
    """Stands in for running commands: records each one, and fails those that ask for a thing named in `fail`.

    What a command asks for is its own words, `-m venv`, `-m pip`: never the path of the Python that runs it. The first
    version of this looked for the word anywhere in the command, and on a machine whose Python lives in a folder called
    `venv348` it failed every command it was given, the ones meant to succeed included. Two legs of the first build of
    20.8.0 failed that way, and the starter was not at fault."""
    def __init__(self, fail=(), makes_python=True):
        self.calls, self.fail, self.makes_python = [], tuple(fail), makes_python

    def __call__(self, cmd):
        cmd = [str(c) for c in cmd]
        self.calls.append(cmd)
        if any(w in cmd[1:4] for w in self.fail):
            return 1
        if "venv" in cmd and self.makes_python:
            # what `python -m venv DIR` leaves: a Python inside DIR
            d = pathlib.Path(cmd[-1]); py = S.venv_python(d); py.parent.mkdir(parents=True, exist_ok=True)
            assert _te.stand_in(py.parent, py.stem, "raise SystemExit(0)\n") == str(py)
        return 0


home = tmp / "home1"
r1 = Runner()
with contextlib.redirect_stdout(io.StringIO()) as _o1:
    py1 = S.private_env(home, run=r1, python=fake_python("py-plain", 1))
# the Python it settles on is one folder down inside the place it made, whatever this computer calls that folder
_inside1 = pathlib.Path(py1 or "/nowhere/x/y").parent.parent == home / "cupel-env"
check("with nothing ready, a private place is made under the person's own AiSSAY folder, and the add-on goes into it",
      (_inside1, len(r1.calls), r1.calls[0][1:3] == ["-m", "venv"], r1.calls[0][-1] == str(home / "cupel-env"),
       r1.calls[1][0] == py1, r1.calls[1][1:4] == ["-m", "pip", "install"], r1.calls[1][-1]),
      (True, 2, True, True, True, True, "cryptography>=3.4.8"))
check("  nothing is installed into the person's own Python on that path: no command names it with pip",
      [c for c in r1.calls if "py-plain" in c[0] and "pip" in c], [])
check("  it says in plain words that this is a one-time wait and needs the internet once",
      ("first time" in _o1.getvalue().lower(), "internet" in _o1.getvalue().lower(), "Traceback" in _o1.getvalue()), (True, True, False))
check("  and leaves a note of what it put there", (home / "cupel-env" / ".cupel-needs").read_text(encoding="utf-8"), "cryptography>=3.4.8")
r2 = Runner()
with contextlib.redirect_stdout(io.StringIO()) as _o2:
    py2 = S.private_env(home, run=r2, python=fake_python("py-plain", 1))
check("the second time nothing is fetched and nothing is said: the place is there and has what Cupel needs",
      (py2 == py1, r2.calls, _o2.getvalue()), (True, [], ""))
(home / "cupel-env" / ".cupel-needs").write_text("cryptography>=1.0", encoding="utf-8")
r3 = Runner()
with contextlib.redirect_stdout(io.StringIO()):
    S.private_env(home, run=r3, python=fake_python("py-plain", 1))
check("  when what Cupel needs has changed since, the place is brought up to date", [c[1:4] for c in r3.calls][-1], ["-m", "pip", "install"])

# a computer where a private place cannot be made (some Linux systems ship Python without that part)
home4 = tmp / "home4"
r4 = Runner(fail=("venv",), makes_python=False)
with contextlib.redirect_stdout(io.StringIO()):
    py4 = S.private_env(home4, run=r4, python=sys.executable)
check("where a private place cannot be made, the person's own folder for their Python is tried next, and never the system's",
      (py4, [c for c in r4.calls if "pip" in c][0][1:5], [c for c in r4.calls if "pip" in c][0][-1]),
      (sys.executable, ["-m", "pip", "install", "--user"], "cryptography>=3.4.8"))
home5 = tmp / "home5"
r5 = Runner(fail=("venv", "pip"), makes_python=False)
with contextlib.redirect_stdout(io.StringIO()):
    py5 = S.private_env(home5, run=r5, python=fake_python("py-plain", 1))
check("  and when that fails too, the answer is None, not an exception", py5, None)
r6 = Runner(fail=("pip",))
with contextlib.redirect_stdout(io.StringIO()):
    py6 = S.private_env(tmp / "home6", run=r6, python=fake_python("py-plain", 1))
check("  a place that was made but could not be filled (offline) is not called ready, and leaves no note saying it is",
      (py6, (tmp / "home6" / "cupel-env" / ".cupel-needs").exists()), (None, False))

# --- the command it hands over to, and what it will pass on ------------------------------------
check("it starts the page the double-click way, with the Python it settled on",
      S.command("/x/python", []), ["/x/python", str(HERE / "ring.py"), "--launch"])
check("  a phone launcher's one word is passed on, and so is the word a test uses to keep the browser shut",
      S.command("/x/python", ["--phone", "--no-browser"]), ["/x/python", str(HERE / "ring.py"), "--launch", "--phone", "--no-browser"])
check("  anything else is not passed on to the page's server", S.command("/x/python", ["--host", "0.0.0.0", "--store", "/etc"]),
      ["/x/python", str(HERE / "ring.py"), "--launch"])

# --- the whole of it, with the launch itself stood in for --------------------------------------
started = []
with contextlib.redirect_stdout(io.StringIO()) as _o7:
    rc7 = S.main(["--no-browser"], python=sys.executable, home=tmp / "home7", run=Runner(), start=lambda cmd: started.append(cmd) or 0)
check("a Python that already has what Cupel needs is used as it is: no place of its own is made, nothing is fetched, nothing is said",
      (rc7, started, (tmp / "home7" / "cupel-env").exists(), _o7.getvalue()),
      (0, [[sys.executable, str(HERE / "ring.py"), "--launch", "--no-browser"]], False, ""))
# WHICH PYTHON RUNS CUPEL, WRITTEN DOWN (20.9.0). The file that adds Cupel to Claude runs a small helper on the same Python.
# Claude's app has no way to know which Python that is, and finding one is the launchers' work, done in three languages
# already. So the starter writes down the one it settled on, each time it starts, and the helper is run on that.
# AND WHERE CUPEL IS (20.13.0). The other assistants on this computer are told to start one small file in the same folder, and it goes
# on to wherever Cupel's own folder is now. So each start writes that down too.
check("  what it leaves is under the person's own AiSSAY folder: which Python runs Cupel, for the file that adds Cupel to Claude, and where Cupel is, for the other assistants it was added to",
      (S.PYTHON_NOTE, sorted(f.name for f in (tmp / "home7").iterdir()) if (tmp / "home7").exists() else None,
       (tmp / "home7" / S.PYTHON_NOTE).read_text(encoding="utf-8") if (tmp / "home7" / S.PYTHON_NOTE).exists() else None),
      ("cupel-python", ["cupel-folder", "cupel-mcp.py", *(["cupel-part"] if ring.on_mac() else []), "cupel-python"], os.path.abspath(sys.executable)))
check("    where Cupel is, is one line: this folder. On a Mac a second says which copy of its part to start (20.13.2)",
      [x.split("/")[0] if i else x for i, x in enumerate((tmp / "home7" / "cupel-folder").read_text(encoding="utf-8").splitlines())], [str(HERE), *(["cupel-part"] if ring.on_mac() else [])])
started8 = []
with contextlib.redirect_stdout(io.StringIO()) as _o8:
    rc8 = S.main([], python=fake_python("py-plain", 1), home=tmp / "home8", run=Runner(fail=("venv", "pip"), makes_python=False),
                 start=lambda cmd: started8.append(cmd) or 0)
_said8 = _o8.getvalue()
check("when Cupel cannot get ready, nothing is started and the reason is told in plain words: what was needed, the likely cause, what to do, who to write to",
      (rc8, started8, [w for w in ("could not finish getting ready", "internet", "double-click", "hello@aissay.io") if w not in _said8]), (1, [], []))
check("  no traceback, no command, no path a person would have to understand",
      [w for w in ("Traceback", "pip", "venv", "python -m", "Errno", "site-packages") if w in _said8], [])
check("  and no note is left saying a Python runs Cupel, because none does", (tmp / "home8" / S.PYTHON_NOTE).exists(), False)
started10 = []
with contextlib.redirect_stdout(io.StringIO()):
    rc10 = S.main([], python=fake_python("py-plain", 1), home=tmp / "home10", run=Runner(), start=lambda cmd: started10.append(cmd) or 0)
check("where a private place had to be made, the note names the Python inside it: the one the page is started with",
      (rc10, (tmp / "home10" / S.PYTHON_NOTE).exists() and (tmp / "home10" / S.PYTHON_NOTE).read_text(encoding="utf-8") == started10[0][0],
       pathlib.Path(started10[0][0]).parent.parent == tmp / "home10" / "cupel-env"), (0, True, True))
(tmp / "home11").write_text("a file where the folder would be", encoding="utf-8")
started11 = []
with contextlib.redirect_stdout(io.StringIO()) as _o11:
    try:
        rc11 = S.main([], python=sys.executable, home=tmp / "home11", run=Runner(), start=lambda cmd: started11.append(cmd) or 0)
        _again11 = S.note_python(sys.executable, tmp / "home11")
    except Exception as _e11:                                 # noqa: BLE001 - an error here is the finding
        rc11 = _again11 = f"raised {type(_e11).__name__}"
check("a note that cannot be written does not stop Cupel, and nothing is said about it: the page does not need it",
      (rc11, len(started11), _again11, "Traceback" in _o11.getvalue(), _o11.getvalue()), (0, 1, False, False, ""))
check("  written, it says so", (S.note_python("/x/y/python", tmp / "home12"), (tmp / "home12" / S.PYTHON_NOTE).exists() and (tmp / "home12" / S.PYTHON_NOTE).read_text(encoding="utf-8")), (True, os.path.abspath("/x/y/python")))
with contextlib.redirect_stdout(io.StringIO()) as _o9:
    rc9 = S.main([], python=sys.executable, home=tmp / "home9", run=Runner(), start=lambda cmd: (_ for _ in ()).throw(KeyboardInterrupt()))
check("closing the window, or Control-C, ends it quietly", (rc9, "Traceback" in _o9.getvalue()), (0, False))

# --- the four launchers hand over to it ---------------------------------------------------------
mac, win = (HERE / "Start Cupel.command").read_text(encoding="utf-8"), (HERE / "Start Cupel.bat").read_text(encoding="utf-8")
macp, winp = (HERE / "Start Cupel on phone.command").read_text(encoding="utf-8"), (HERE / "Start Cupel on phone.bat").read_text(encoding="utf-8")
check("the two launchers run the starter and nothing else of Cupel's", ('cupel_start.py "$@"' in mac, "cupel_start.py %*" in win, "ring.py" in mac + win, "pip" in mac + win), (True, True, False, False))
check("  the two phone launchers run it with the one word that shares the page", ('cupel_start.py --phone "$@"' in macp, "cupel_start.py --phone %*" in winp, "ring.py" in macp + winp), (True, True, False))
check("  with no Python on the computer, each says what Python is, where to get it and what to do after, and offers to open the page",
      [n for n, t in (("mac", mac), ("win", win), ("mac phone", macp), ("win phone", winp))
       if not all(w in t for w in ("python.org/downloads", "free", "double-click", "version 3.9 or newer"))], [])
# ONE NUMBER, IN SEVEN PLACES (20.13.0). The launchers took a 3.9 and handed it to a starter that still turned it away: found by the
# suites run on a real 3.9, in the built archive, before anybody had it
_src = (HERE / "cupel_start.py").read_text(encoding="utf-8")
check("  every place that says how new a Python has to be says the same: the four launchers, what they ask, and the starter they hand over to",
      (sorted(set(re.findall(r"version (3\.\d+) or newer", mac + win + macp + winp))), sorted(set(re.findall(r"sys\.version_info >= \((3,\d+)\)", win + winp))),
       [re.search(r"for want in (.*); do", t).group(1) for t in (mac, macp)], re.findall(r"sys\.version_info < \((3, \d+)\)", _src), re.findall(r"needs Python (3\.\d+) or newer", _src)),
      (["3.9"], ["3,9"], ["3,10 3,9"] * 2, ["3, 9"], ["3.9"]))
check("  on a Mac, the stand-in that only offers to install Apple's developer tools is never run: it is asked about first",
      ("xcode-select -p" in mac and "xcode-select -p" in macp, -1 < mac.find("xcode-select -p") < mac.find("sys.version_info"),
       -1 < macp.find("xcode-select -p") < macp.find("sys.version_info")), (True, True, True))
check("  a Python installed from python.org or by Homebrew is found even when the window's own list of places does not have it",
      [w for w in ("/Library/Frameworks/Python.framework/Versions", "/opt/homebrew/bin/python3", "/usr/local/bin/python3") if w not in mac or w not in macp], [])
if BASH:
    check("  the Mac launchers can be double-clicked: they carry the mark that lets them run (D133)",
          [n for n in ("Start Cupel.command", "Start Cupel on phone.command") if not os.access(HERE / n, os.X_OK)], [])
    # the Mac launcher, run for real against stand-in Pythons: the choice it makes, without starting Cupel
    probe = tmp / "probe"; probe.mkdir()
    for n in ("Start Cupel.command", "cupel_start.py"):
        (probe / n).write_bytes((HERE / n).read_bytes())
    (probe / "cupel_start.py").write_text("import sys\nprint('STARTER', sys.version_info[:2] >= (3, 9), sys.argv[1:])\n", encoding="utf-8")
    bindir = tmp / "bin"; bindir.mkdir()
    old = bindir / "python3"; old.write_text("#!/bin/sh\n# an old Python: says no to the version question, and must never be handed the starter\ncase \"$*\" in *version_info*) exit 1;; esac\necho OLD-PYTHON-RAN\n", encoding="utf-8")
    old.chmod(0o755)
    (bindir / "python").symlink_to(sys.executable)
    # the usual places are set aside here, so the answer is about these stand-ins and not about the machine the suite runs on
    env = {"PATH": f"{bindir}:/usr/bin:/bin", "HOME": str(tmp / "home-probe"), "CUPEL_START_PLACES": ""}
    rp = subprocess.run(["/bin/bash", str(probe / "Start Cupel.command"), "--no-browser"], capture_output=True, text=True, timeout=120, env=env)
    check("run for real: an old Python first in line is passed over, and the next one that is new enough gets the starter, with the launcher's word passed on",
          (rp.returncode, rp.stdout.strip(), "OLD-PYTHON-RAN" in rp.stdout), (0, "STARTER True ['--no-browser']", False))
    # the same guard, run for real: a window that says it is a Mac with no developer tools. Whatever sits at /usr/bin/python3 on
    # the machine this runs on (a real Python on most; Apple's stand-in on such a Mac), it is passed over without being asked
    # anything, and the next Python in line gets the starter. Where nothing sits there, the next in line gets it all the same.
    mac_bin = tmp / "bin-mac"; mac_bin.mkdir()
    (mac_bin / "uname").write_text("#!/bin/sh\necho Darwin\n", encoding="utf-8"); (mac_bin / "xcode-select").write_text("#!/bin/sh\nexit 1\n", encoding="utf-8")
    for n in ("uname", "xcode-select"):
        (mac_bin / n).chmod(0o755)
    (mac_bin / "python").symlink_to(sys.executable)
    probe_mac = tmp / "probe-mac"; probe_mac.mkdir()
    (probe_mac / "Start Cupel.command").write_bytes((HERE / "Start Cupel.command").read_bytes())
    (probe_mac / "cupel_start.py").write_text("import sys\nprint('STARTER-BY', sys.executable)\n", encoding="utf-8")
    rs = subprocess.run(["/bin/bash", str(probe_mac / "Start Cupel.command")], capture_output=True, text=True, timeout=120,
                        env={"PATH": f"{mac_bin}:/usr/bin:/bin", "HOME": str(tmp / "home-probe-mac"), "CUPEL_START_PLACES": "", "CUPEL_START_NO_OPEN": "1"})
    check("  run for real, as a Mac with no developer tools: /usr/bin/python3 is passed over and the next Python gets the starter",
          (rs.returncode, *(os.path.join(os.path.realpath(os.path.dirname(w)), os.path.basename(w)) for w in rs.stdout.strip().split("STARTER-BY ")[1:])),
          (0, os.path.join(os.path.realpath(mac_bin), "python")))
    # A NEWER ONE BEFORE A 3.9, AND A 3.9 BEFORE NOTHING (20.13.0). Apple's own Python is 3.9 and comes first on many Macs. Cupel runs
    # on it; where there is a newer one as well, that is the one it uses. The stand-in answers as a 3.9 does and says when it is chosen
    nine = tmp / "bin-nine"; nine.mkdir()
    (nine / "python3").write_text("#!/bin/sh\ncase \"$*\" in *'(3,10)'*) exit 1;; *version_info*) exit 0;; esac\necho THE-3.9-GOT-IT \"$@\"\n", encoding="utf-8"); (nine / "python3").chmod(0o755)
    def chosen(path):
        return subprocess.run(["/bin/bash", str(probe / "Start Cupel.command")], capture_output=True, text=True, timeout=120,
                              env={"PATH": path, "HOME": str(tmp / "home-nine"), "CUPEL_START_PLACES": "", "CUPEL_START_NO_OPEN": "1"}).stdout.split()[:2]
    (tmp / "tools").mkdir()
    for tool in ("dirname", "uname", "cat"):
        w = shutil.which(tool, path="/usr/bin:/bin")
        if w:
            (tmp / "tools" / tool).symlink_to(w)
    check("  run for real, with a 3.9 first in line: it gets the starter where it is the only one, and a newer one further down gets it where there is one",
          (chosen(f"{nine}:{tmp / 'tools'}"), chosen(f"{nine}:{bindir}:{tmp / 'tools'}") == (["STARTER", "True"] if sys.version_info >= (3, 10) else ["THE-3.9-GOT-IT", "cupel_start.py"])),
          (["THE-3.9-GOT-IT", "cupel_start.py"], True))
    only_old = tmp / "bin2"; only_old.mkdir(); (only_old / "python3").write_bytes(old.read_bytes()); (only_old / "python3").chmod(0o755)
    for tool in ("dirname", "uname", "cat"):
        for d in ("/usr/bin", "/bin"):
            if os.path.exists(f"{d}/{tool}") and not (only_old / tool).exists():
                (only_old / tool).symlink_to(f"{d}/{tool}")
    rq = subprocess.run(["/bin/bash", str(probe / "Start Cupel.command")], capture_output=True, text=True, timeout=120, input="\n",
                        env={"PATH": str(only_old), "HOME": str(tmp / "home-probe2"), "CUPEL_START_NO_OPEN": "1", "CUPEL_START_PLACES": ""})
    check("  with only an old Python, nothing of Cupel's runs and the window says what to do",
          (rq.returncode, "STARTER" in rq.stdout, "python.org/downloads" in rq.stdout, "OLD-PYTHON-RAN" in rq.stdout), (1, False, True, False))

if CMD:
    # Windows' own launcher, run for real by Windows' own cmd, with the starter stood in for: which Python it picks, what it passes on
    probe_win = tmp / "a folder with spaces"; probe_win.mkdir()
    (probe_win / "Start Cupel.bat").write_bytes((HERE / "Start Cupel.bat").read_bytes())
    (probe_win / "cupel_start.py").write_text("import sys\nprint('STARTER', sys.version_info[:2] >= (3, 9), sys.argv[1:])\n", encoding="utf-8")

    def launch(path, *words):
        """Run the .bat as a double-click does, with only `path` to find a Python on. What its window said."""
        e = {**_te.bare_env(tmp / "home-win"), "PATH": path, "CUPEL_START_NO_OPEN": "1"}
        return subprocess.run([CMD, "/d", "/c", "Start Cupel.bat", *words], cwd=str(probe_win), env=e, stdin=subprocess.DEVNULL,
                              capture_output=True, text=True, errors="replace", timeout=120).stdout
    _sys32 = os.path.dirname(CMD)
    _said = launch(os.path.dirname(sys.executable) + os.pathsep + _sys32, "--no-browser")
    check("run for real on Windows, from a folder with spaces in its name: a new enough Python gets the starter, with the launcher's word passed on",
          "STARTER True ['--no-browser']" in _said)
    _said = launch(_sys32)
    if "STARTER" not in _said:                    # (Python's own `py` can live in the Windows folder itself, and then there is one)
        check("  with no Python to be found, nothing of Cupel's runs and the window says what to do", "python.org/downloads" in _said)

# ONE PROGRAM, SO THAT STOPPING IT STOPS CUPEL (20.8.0). The starter used to start the page's server and wait for it. Stop the
# starter alone and the server went on running behind it, holding Cupel's port, with no window to close. On a Mac or Linux
# the starter now BECOMES the server. Run for real against a stand-in for the page's server, in a folder of its own.
if BASH:
    import signal, time                                           # noqa: E402
    one = tmp / "one"; one.mkdir()
    (one / "cupel_start.py").write_bytes((HERE / "cupel_start.py").read_bytes())
    (one / "ring.py").write_text("import os, sys, time\nprint('SERVER', os.getpid(), sys.argv[1:], flush=True)\ntime.sleep(120)\n", encoding="utf-8")
    _p1 = subprocess.Popen([sys.executable, str(one / "cupel_start.py"), "--no-browser", "--not-a-launcher-word"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                           text=True, env={"HOME": str(tmp / "home-one"), "PATH": os.environ.get("PATH", "")})
    _line1 = _p1.stdout.readline().split()
    _server_pid = int(_line1[1]) if len(_line1) > 1 and _line1[0] == "SERVER" and _line1[1].isdigit() else -1
    _p1.send_signal(signal.SIGTERM)
    try:
        _p1.wait(timeout=20)
    except subprocess.TimeoutExpired:
        _p1.kill()
    def _alive(pid):
        try:
            os.kill(pid, 0)
            return True
        except (OSError, ValueError):
            return False
    _t1 = time.time()
    while _server_pid > 0 and _server_pid != _p1.pid and _alive(_server_pid) and time.time() - _t1 < 3:
        time.sleep(0.1)
    _left = _server_pid > 0 and _server_pid != _p1.pid and _alive(_server_pid)
    if _left:
        os.kill(_server_pid, signal.SIGKILL)                     # this suite leaves nothing running, whatever it found
    check("the starter becomes the page's server: one program, so stopping it stops Cupel and nothing is left running behind a closed window",
          (_server_pid == _p1.pid, _left, " ".join(_line1[2:])), (True, False, "['--launch', '--no-browser']"))
    _note1 = tmp / "home-one" / ".aissay" / S.PYTHON_NOTE
    check("  run for real, in a home that held nothing: before it hands over, it leaves the note, naming the Python it is running on",
          (_note1.exists() and _note1.read_text(encoding="utf-8"), sorted(f.name for f in (tmp / "home-one" / ".aissay").iterdir()) if (tmp / "home-one" / ".aissay").exists() else None),
          (os.path.abspath(sys.executable), ["cupel-python"]))

shutil.rmtree(tmp, ignore_errors=True)
if len(RAN) < FLOOR:
    fails.append(f"only {len(RAN)} checks ran; this suite has at least {FLOOR}")
if fails:
    print("failed:", fails)
print(f"ALL CUPEL-START TESTS PASS ({len(RAN)} checks)" if not fails else f"FAIL: {len(fails)}")
sys.exit(1 if fails else 0)
