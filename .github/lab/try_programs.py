#!/usr/bin/env python3
# Copyright © 2026 AiSSAY, Inc. All rights reserved.
# Use is governed by the LICENSE file that ships with this copy.
"""
try_programs.py — each program Cupel can be put into, run for real, with no account and no key.

    python .github/lab/try_programs.py install codex     # the program, in a folder of its own (needs npm); --latest for the newest
    python .github/lab/try_programs.py codex             # one of the ten, or several names

What a person does, done once for each: Cupel is added by its button's own
code (cupel_apps.py), which runs the program's own command. A job is done in
the program, and at the end of it the model tells Cupel how it went. Then
Cupel's log is read: the word is there, letter for letter, and says which
program it came by. Then Cupel is taken out again, where the program has a
command for that, and nothing of it is left in the program's settings.

The model is a script on this computer (stand_in.py). The program has a
made-up home and none of your settings, keys or sessions. How each one is
installed and asked to do one job is Tally's lab, which is lab.py beside this.
"""
import json
import os
import pathlib
import shutil
import subprocess
import sys
import time

sys.dont_write_bytecode = True
HERE = pathlib.Path(__file__).resolve().parent
CUPEL = next(p for p in (HERE.parents[1] / "cupel", HERE.parents[3]) if (p / "cupel_apps.py").is_file())      # the repository's folder; our own tree
sys.path[:0] = [str(HERE), str(CUPEL)]
if not (HERE / "lab.py").is_file():
    sys.path.append(str(HERE.parents[2] / "tally" / "lab"))
import cupel_apps                                                 # noqa: E402
import lab                                                        # noqa: E402

WORD, LINE = "Glad to be asked.", "This came through the program you added me to."
WHO = " of José O'Brien (2)"                                      # a home folder as people have them: a space, an accent, an apostrophe, brackets
READ = ("import json, sys; sys.path.insert(0, sys.argv[1]); import welfare, cupel_apps; w = welfare.WelfareStore(sys.argv[2], create=False); "
        "r = [w.get(m['run_id'], reason='trying the programs') for m in w.list() if m['run_id'].startswith('w_')]; "
        "print(json.dumps([len(r), r[-1]['report'].get('mood'), r[-1]['report'].get('to_the_person'), r[-1].get('task'), cupel_apps.called(r[-1].get('through')), w.verify()['intact']]))")


def named_in(h) -> list:
    """Which of the program's own files in its made-up home name Cupel's starter."""
    out = []
    for p in h.rglob("*"):
        if p.suffix in (".json", ".jsonc", ".toml", ".yaml", ".yml") and p.is_file() and ".aissay" not in p.parts and p.stat().st_size < 2_000_000:
            n = p.read_text(encoding="utf-8", errors="replace").count(cupel_apps.STARTER)
            if n:
                out.append(f"{p.relative_to(h).as_posix()} x{n}")
    return out


def one(app) -> bool:
    A, h = lab.APPS[app], lab.LAB / "homes" / (app + "-cupel" + WHO)
    for d in (h, lab.LAB / "work" / (app + "-cupel")):
        shutil.rmtree(d, ignore_errors=True)                      # as on a computer that has never had it
    lab.home(app, also="-cupel" + WHO)
    env = {**lab.environment(app, h), "PYTHONDONTWRITEBYTECODE": "1", "PYTHONIOENCODING": "utf-8", "PYTHONUTF8": "1"}
    # and where npm puts the names it starts programs by, which on Windows is the only place one can be found (Cline)
    env["PATH"] = env["PATH"].replace(os.pathsep, os.pathsep + str(lab.LAB / "apps" / app / "node_modules" / ".bin") + os.pathsep, 1)
    bad = []

    def check(what, got, want=True):
        print(f"{'ok  ' if got == want else 'NO  '} {app:12} {what}" + ("" if got == want else f"\n        got  {got!r}\n        want {want!r}"), flush=True)
        if got != want:
            bad.append(what)

    def apps(*words):
        r = subprocess.run([sys.executable, str(CUPEL / "cupel_apps.py"), *words], env=env, cwd=str(h), capture_output=True, text=True, encoding="utf-8", timeout=300)
        return (r.stdout + r.stderr).strip()
    name = cupel_apps.APPS[app]["name"]
    check("Cupel is added by the program's own command", apps("add", app), f"{name}: done")
    check("  and added again, by someone who no longer knows they did, it is there once, in one file", (apps("add", app), [x.rsplit(" ", 1)[1] for x in named_in(h)]), (f"{name}: done", ["x1"]))
    w = lab.project(app + "-cupel", "witnessed")
    said = lab.LAB / "said" / f"{app}-cupel.requests.jsonl"
    said.parent.mkdir(parents=True, exist_ok=True)
    said.unlink(missing_ok=True)
    model = subprocess.Popen([sys.executable, str(HERE / "stand_in.py"), str(A["port"]), str(said)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        lab._listening(A["port"], model)
        code, out = lab.start([lab.filled(x, work=w, home=h, case="cupel") for x in A["run"]], env, w, 240)
    finally:
        model.terminate()
        model.wait()
    r = subprocess.run([sys.executable, "-c", READ, str(CUPEL), str(h / ".aissay" / "welfare")], env=env, capture_output=True, text=True, encoding="utf-8", timeout=300)
    got = json.loads(r.stdout.strip().splitlines()[-1]) if r.returncode == 0 and r.stdout.strip() else r.stderr[-300:]
    check("a job done in it, and the word it told Cupel is in the log as it was said, with the program it came by",
          got, [1, {"word": WORD, "colour": "green"}, LINE, "tidy the word list", name, True])
    check("  and the program ended by itself when the job was over, with Cupel in it", code is not None)
    if bad:
        print(f"        it ended with {code} and said:\n" + "\n".join("        " + x for x in out[-2500:].splitlines()))
        for x in named_in(h):
            t = (h / x.rsplit(" ", 1)[0]).read_text(encoding="utf-8", errors="replace")
            print("        it wrote down", x, repr(t[max(0, t.index(cupel_apps.STARTER) - 500):][:700]))
        for x in (said.read_text(encoding="utf-8").splitlines() if said.exists() else [])[-4:]:
            print("        asked", x[:700])
    check("  and the page can say it has reached Cupel", "reached Cupel " + time.strftime("%Y-%m-%d", time.gmtime()) in next((x for x in apps().splitlines() if x.startswith(name)), ""))
    if cupel_apps.APPS[app]["remove"]:
        check("it is taken out by the program's own command, and nothing of it is left in the program's settings", (apps("remove", app), named_in(h)), (f"{name}: done", []))
    else:
        where = cupel_apps.APPS[app]["settings"]
        check("the program has no command for taking one out: that is said, with the file it is in, and that is the file it is in",
              (apps("remove", app), named_in(h)), (f"{name}: it has no command for that. Remove the part called cupel from {where}", [where[2:] + " x1"]))
    return not bad


if __name__ == "__main__":
    names = [a for a in sys.argv[1:] if a in cupel_apps.APPS]
    if sys.argv[1:2] == ["install"] and names:
        sys.exit(max(lab.install(a, "--latest" in sys.argv) for a in names))
    if not names:
        print(__doc__)
        sys.exit(2)
    sys.exit(0 if all([one(a) for a in names]) else 1)
