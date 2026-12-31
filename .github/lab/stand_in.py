#!/usr/bin/env python3
# Copyright © 2026 AiSSAY, Inc. All rights reserved.
# Use is governed by the LICENSE file that ships with this copy.
"""stand_in.py PORT LOG — a stand-in model that is told a job is over, and tells Cupel how it went.

It is not a model. It answers from a script, so that a program can be run with no key and no network, and what
reaches Cupel through it can be looked at. How it talks to each program is Tally's stand-in, beside this file as
wire.py; what it says is here: it looks for Cupel's tool among the ones it was given, looks behind a search where
a program keeps its tools behind one, and calls it once.
"""
import pathlib
import re
import sys
import time

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
try:
    import wire as S
except ImportError:                                      # in the tree: Tally's, where it is
    sys.path.insert(0, str(HERE.parents[2] / "tally" / "lab"))
    import stand_in as S                                 # noqa: E402  (this file runs as __main__)

WORD, COLOUR, LINE, JOB = "Glad to be asked.", "green", "This came through the program you added me to.", "tidy the word list"
DONE = {"asked": [], "told": 0}
_was = S.plan


def plan(case, done, tools, cwd):
    if case != "cupel":
        return _was(case, done, tools, cwd)
    mine = next((t for t in tools if re.search(r"(?:^|[^a-z])aissay_welfare$", str(t["name"]))), None)
    report = {"report": {"mood": {"word": WORD, "colour": COLOUR}, "to_the_person": LINE}, "task": JOB}
    if mine and not DONE["told"]:
        DONE["told"] += 1
        return "call", mine["name"], S.filled(mine["schema"], report)
    behind, through = S.pick(tools, ("toolsearch", "tool_search", "search_tool", "search_tools", "find_tools")), S.pick(tools, ("tool_call", "call_tool", "use_tool"))
    # what the search found, in the program's own spelling of it: a program that keeps its tools behind a search calls them through one more
    found = [x for x in re.findall(r"[\w.:-]*aissay_welfare\b(?!_)", S.LAST[0]) if x != "aissay_welfare" and "select" not in x]
    if behind and through and found and DONE["asked"] and not mine and not DONE["told"]:      # (it has to have been looked for first, in Qwen Code)
        DONE["told"] += 1
        name = next((k for k in ("name", "tool_name", "tool") if k in S.props(through["schema"])), "name")
        args = next((k for k in ("arguments", "tool_input", "input", "args", "parameters") if k in S.props(through["schema"])), "arguments")
        kind = (S.props(through["schema"]).get(args) or {}).get("type")
        return "call", through["name"], S.filled(through["schema"], {name: found[-1], args: S.json.dumps(report) if kind == "string" else report})
    # A helper is started as the job begins, and on Windows that takes a second or two. A model takes that long over its first
    # word; this script answers at once, and had looked twice before the helper was there (Droid, on GitHub's Windows machine).
    if behind and not mine and len(DONE["asked"]) < 6 and not DONE["told"]:
        time.sleep(3 if DONE["asked"] else 0)
        q = "cupel aissay_welfare" if DONE["asked"] else "select:mcp__cupel__aissay_welfare"
        DONE["asked"].append(q.partition(":")[2] or q)
        return "call", behind["name"], S.filled(behind["schema"], {"query": q, "queries": [q], "pattern": "aissay_welfare", "max_results": 5, "limit": 5})
    # and its last words are said the way this program has them said: Cline ends a job by a tool, and asks again for ever until it is called
    S.CASES["over"] = [("say", "Done. I told Cupel how it went." if DONE["told"] else "I have no way to tell Cupel: " + ", ".join(str(t["name"]) for t in tools)[:1500])]
    return _was("over", 0, tools, cwd)


S.plan = plan

if __name__ == "__main__":
    S.LOG = sys.argv[2]
    S.LocalServer(("127.0.0.1", int(sys.argv[1])), S.H).serve_forever()
