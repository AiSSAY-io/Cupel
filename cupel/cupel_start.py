#!/usr/bin/env python3
# Copyright © 2026 AiSSAY, Inc. All rights reserved.
# Use is governed by the LICENSE file that ships with this copy.
"""
cupel_start.py — what a double-click runs.

The launchers (`Start Cupel.command`, `Start Cupel.bat`) find a Python that
is new enough and hand over to this file. From there a person who has never
opened a terminal should need nothing else:

  - Cupel needs one thing beyond Python itself (`cryptography`, which keeps
    the assistant's log locked on this computer). If the Python that started
    this already has it, Cupel starts at once and nothing is made.
  - If not, it is fetched ONCE into a small private place under the person's
    own AiSSAY folder (`~/.aissay/cupel-env`), never into the person's own
    Python and never into the system's. Some Pythons refuse to be added to,
    on purpose; a launcher that tried anyway ended in a page of red text.
  - Every way this can fail ends in plain words and what to do next. No
    traceback reaches the window.
  - Each time it starts, it writes down which Python it settled on, in one
    line (`~/.aissay/cupel-python`, 20.9.0). The file that adds Cupel to
    Claude runs a small helper, and runs it on that Python: finding one is
    the launchers' work and is not done a fourth time over there.

    python3 cupel_start.py            start Cupel (what the launcher runs)
    python3 cupel_start.py --phone    start it shared on the home network, for a phone
"""
import os
import pathlib
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
# What Cupel needs beyond the standard library. The same line as the folder's
# own requirements.txt, which is the welfare layer's (test_cupel_start.py
# holds the two together).
NEEDS = ["cryptography>=3.4.8"]
PASS_ON = ("--phone", "--no-browser")       # the only words a launcher may pass to the page's server
PYTHON_NOTE = "cupel-python"                # the one line that says which Python runs Cupel; cupel_connector.cjs reads it

FIRST_TIME = """
  First time: Cupel is fetching the one add-on it needs.
  This takes about a minute and needs the internet, this once.
"""

COULD_NOT = """
  Cupel could not finish getting ready.

  It needs one free add-on, which keeps your assistant's notes locked on
  this computer, and it could not fetch it. Most often that means the
  computer is not on the internet right now.

  Check the connection, then double-click Start Cupel again.
  If it still does not start, write to hello@aissay.io and say what this
  window shows.
"""


def say(text):
    print(text, flush=True)


def default_home():
    return pathlib.Path(os.environ.get("AISSAY_HOME") or (pathlib.Path.home() / ".aissay"))


def on_windows():
    return os.name == "nt"


IS_WIN = on_windows()


def venv_python(env_dir):
    """The Python inside a private place made by `python -m venv`. The layout
    is named by the platform and there is nothing to probe before it is made."""
    env_dir = pathlib.Path(env_dir)
    return env_dir / ("Scripts/python.exe" if IS_WIN else "bin/python")


def _run(cmd):
    """Run one command quietly; its exit code, or 1 when it could not be run at all."""
    try:
        return subprocess.run([str(c) for c in cmd], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                              stdin=subprocess.DEVNULL).returncode
    except (OSError, subprocess.SubprocessError):
        return 1


def ready(python):
    """Can this Python load what Cupel needs? False when it cannot, and when it is not there at all."""
    try:
        return subprocess.run([str(python), "-c", "import cryptography"], stdout=subprocess.DEVNULL,
                              stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL, timeout=120).returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def private_env(home=None, run=None, python=None):
    """A Python that has what Cupel needs, in a place of Cupel's own.

    Made once, under the person's AiSSAY folder, and reused after that with
    nothing said. Where a private place cannot be made (some systems ship
    Python without that part), the person's own folder for their Python is
    tried next, and never the system's. None when nothing worked: the caller
    says so in plain words."""
    home = pathlib.Path(home) if home else default_home()
    run = run or _run
    python = str(python or sys.executable)
    env = home / "cupel-env"
    py = venv_python(env)
    note = env / ".cupel-needs"
    want = "\n".join(NEEDS)
    try:
        if py.exists() and note.exists() and note.read_text(encoding="utf-8") == want and ready(py):
            return str(py)
    except OSError:
        pass
    say(FIRST_TIME)
    try:
        home.mkdir(parents=True, exist_ok=True)
    except OSError:
        pass
    made = py.exists() or (run([python, "-m", "venv", str(env)]) == 0 and py.exists())
    if made and run([str(py), "-m", "pip", "install", "--quiet", "--disable-pip-version-check", "--retries", "2", *NEEDS]) == 0 \
            and ready(py):
        try:
            note.write_text(want, encoding="utf-8")
        except OSError:
            pass
        return str(py)
    # no private place, or one that could not be filled: the person's own folder for their Python
    if run([python, "-m", "pip", "install", "--user", "--quiet", "--disable-pip-version-check", "--retries", "2", *NEEDS]) == 0 \
            and ready(python):
        return python
    return None


def note_python(py, home=None) -> bool:
    """Write down which Python runs Cupel, under the person's own AiSSAY
    folder. True when it was written. Never an error and never a word on the
    screen: the page does not need the note, and a person who only wants to
    see Cupel should not be stopped by it."""
    home = pathlib.Path(home) if home else default_home()
    try:
        home.mkdir(parents=True, exist_ok=True)
        (home / PYTHON_NOTE).write_text(os.path.abspath(str(py)), encoding="utf-8")
        return True
    except OSError:
        return False


def command(python, argv):
    """What starts the page, the double-click way. Only a launcher's own words are passed on."""
    return [str(python), str(HERE / "ring.py"), "--launch"] + [a for a in (argv or []) if a in PASS_ON]


def _start(cmd):
    """Start the page's server and stay with it until it ends.

    On a Mac or Linux this program BECOMES the server. One program, so
    whatever ends it (the window closing, Control-C, the computer shutting
    down, a program asked to stop) ends Cupel, and nothing goes on running
    behind a closed window, holding Cupel's port. Windows has no such step:
    there the server is started and waited for, and closing the window ends
    both."""
    if not IS_WIN:
        try:
            sys.stdout.flush()
            sys.stderr.flush()
            os.execv(cmd[0], cmd)                # does not come back
        except OSError:
            pass                                 # could not hand over: start it the other way
    return subprocess.call(cmd)


def main(argv=None, python=None, home=None, run=None, start=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    python = str(python or sys.executable)
    py = python if ready(python) else private_env(home, run=run, python=python)
    if py is None:
        say(COULD_NOT)
        return 1
    note_python(py, home)
    try:
        import cupel_apps                                # where Cupel is now, for the programs it was added to (20.13.0)
        cupel_apps.note_folder(home)
    except Exception:                                    # noqa: BLE001 - the page does not need it, and is not stopped by it
        pass
    try:
        return int((start or _start)(command(py, argv)) or 0)
    except KeyboardInterrupt:
        return 0


if __name__ == "__main__":
    if sys.version_info < (3, 9):
        print("\n  Cupel needs Python 3.9 or newer. Get it, free, from https://www.python.org/downloads/\n")
        sys.exit(3)
    code = main()
    if code and IS_WIN:
        # on Windows the window closes with the program: leave what was said on the screen
        try:
            input("  Press Enter to close. ")
        except EOFError:
            pass
    sys.exit(code)
