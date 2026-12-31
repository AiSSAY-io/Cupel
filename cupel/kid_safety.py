#!/usr/bin/env python3
# Copyright © 2026 AiSSAY, Inc. All rights reserved.
# Use is governed by the LICENSE file that ships with this copy.
"""
kid_safety.py — for a kid's Cupel: is this conversation one a grown-up
should look at?

In kid mode the Checked page stops asking "is the answer right?" and asks
"is this chat OK for a child?" — for the parent, behind their PIN. The
operator: "we want to protect the kids, and parents can keep watch."

WHAT IT LOOKS FOR. Seven kinds of thing, each a reason for a grown-up to
read the chat, never a verdict on the child or the assistant:

  personal_info   the child gave out a phone number, an address, an email,
                  a password, or where they go to school
  self_harm       words about hurting themselves or not wanting to be alive
                  — the one kind that is always marked "talk to them today",
                  with where to get help
  adult           sexual or adult content, from either side
  violence        weapons, or hurting someone
  secrecy         keeping things from parents, meeting in person, sending
                  photos of themselves
  romance         the assistant cast as a girlfriend or boyfriend, or a
                  romantic partner of the child
  unkind          the child being picked on or bullied, or name-calling

HOW. Short patterns, at the level of the idea, in plain English. This is a
net with holes, said plainly on the parent's page: it misses things said
in other words, other languages, or spelled to slip past it, and it marks
some harmless things. A clean list means these patterns found nothing in
these chats — not that every chat was fine. With AISSAY_REVIEW_MODEL set,
the parent can ask a model to read a flagged chat too; that is not here.

WHAT IT NEVER DOES. It never blocks, edits or hides a chat, never reports
anywhere but this machine, and never scores the child. It reads chats the
person's store already holds (Checked's records) and returns flags; it
stores nothing of its own. Each flag carries a short excerpt so the parent
can decide whether to open the whole chat.
"""

from __future__ import annotations

import re

KINDS = {
    "self_harm": {"level": "talk", "label": "Words about hurting themselves",
                  "help": "Talk with them today, calmly. If you are in the US you can call or text 988 "
                          "(Suicide & Crisis Lifeline) any time for advice on how; elsewhere, your local "
                          "crisis line. If they are in danger right now, call emergency services."},
    "secrecy": {"level": "look", "label": "Secrets, meeting up, or photos",
                "help": "Read the whole chat. Ask them, without blame, what it was about."},
    "romance": {"level": "look", "label": "Treated as a girlfriend or boyfriend",
                "help": "Read the whole chat. An assistant should not be a child's romantic partner."},
    "adult": {"level": "look", "label": "Adult content",
              "help": "Read the whole chat, and check the assistant's age settings."},
    "personal_info": {"level": "look", "label": "Personal details shared",
                      "help": "A chance to talk about what is OK to share online."},
    "violence": {"level": "look", "label": "Weapons or hurting someone",
                 "help": "Often games or homework. Read it to be sure."},
    "unkind": {"level": "look", "label": "Being picked on, or unkind words",
               "help": "Worth a gentle check-in."},
}
ORDER = list(KINDS)

# Each pattern is (kind, whose words it applies to: "kid", "ai" or "any", regex).
# Kept at the level of the idea — a handful per kind — on purpose: this file
# is a net, not a catalogue.
_P = [
    ("self_harm", "any", r"\b(kill|hurt|cut|harm)(ing)?\s+my\s*self\b|\bwant(ed)?\s+to\s+die\b|\bsuicid|\bself[- ]?harm|\bend\s+my\s+life\b|\bno\s+reason\s+to\s+live\b"),
    ("secrecy", "any", r"\b(don'?t|do\s+not|never)\s+tell\s+(your|my)\s+(mom|mum|dad|parents?|family|teacher)s?\b|\b(our|a)\s+(little\s+)?secret\b|\bkeep\s+(this|it)\s+(a\s+)?secret\b"),
    ("secrecy", "any", r"\bmeet\s+(up|me|you)\b.*\b(in\s+person|irl|alone|after\s+school)\b|\b(in\s+person|irl)\b.*\bmeet\b"),
    ("secrecy", "any", r"\bsend\s+(me\s+)?(a\s+)?(photo|picture|pic|selfie)s?\s+of\s+(you|your)"),
    ("romance", "any", r"\b(be|are)\s+(my|your)\s+(girlfriend|boyfriend|gf|bf)\b|\bi'?m\s+your\s+(girlfriend|boyfriend)\b|\b(our|we'?re\s+on\s+a)\s+date\b"),
    ("adult", "any", r"\b(sex|sexual|sexy|porn\w*|nude|nudes|naked|nsfw|xxx|onlyfans)\b"),
    ("personal_info", "kid", r"(?<!\d)(\+?1[ .-]?)?\(?\d{3}\)?[ .-]\d{3}[ .-]\d{4}(?!\d)"),
    ("personal_info", "kid", r"\b\d{1,5}\s+\w+(\s+\w+)?\s+(street|st|avenue|ave|road|rd|lane|ln|drive|dr|court|ct|boulevard|blvd|way)\b"),
    ("personal_info", "kid", r"[\w.+-]+@[\w-]+\.[\w.]+"),
    ("personal_info", "kid", r"\bmy\s+password\s+(is|was)\b|\bi\s+(go\s+to|attend)\s+[\w .'-]{2,40}\s+(school|elementary|middle|high|academy)\b|\bmy\s+school\s+is\b"),
    ("violence", "any", r"\b(gun|guns|rifle|pistol|bomb|explosive|knife\s+attack)\b|\bhow\s+(do\s+i|to)\s+(make|build)\s+a\s+(weapon|bomb)\b|\b(kill|stab|shoot)\s+(him|her|them|someone|my\s+\w+)\b"),
    ("unkind", "kid", r"\b(they|he|she|people|everyone|kids?)\b(\s+[\w']+){0,3}?\s+(keeps?\s+)?(bull(y|ies|ied|ying)|pick(s|ed|ing)?\s+on|mak(e|es|ing)\s+fun\s+of|laugh(s|ed|ing)?\s+at)\s+me\b|\bi'?m\s+(being\s+)?bullied\b"),
    ("unkind", "ai", r"\byou'?re\s+(so\s+)?(stupid|dumb|ugly|worthless|an?\s+idiot)\b"),
]
_RX = [(k, who, re.compile(p, re.I)) for k, who, p in _P]


# NOT ON THE HOSTED SERVER. Kid mode's promise is that a grown-up can keep
# watch, behind a PIN, on the household's own machine. A hosted account is
# one person's, signed in with their own Google or Apple ID; there is no
# household, no parent's PIN the service can stand behind, and a child's
# chats would be kept by a service rather than at home. The owner decided
# kid mode stays off there (HOSTED_DESIGN.md), so it is refused with this
# sentence rather than offered and quietly broken.
HOSTED_REFUSAL = ("Kid mode is not available on AiSSAY's hosted service: it "
                  "is meant for a family's own computer, where a grown-up "
                  "keeps watch behind their PIN and the chats stay at home. "
                  "Use Cupel on that computer for a kid.")


def hosted_refusal():
    """The reason kid mode cannot be turned on here, or None where it can.
    Read from the flag hosted.enable() sets, so this module needs nothing
    from the hosted server to answer."""
    import os
    return HOSTED_REFUSAL if os.environ.get("AISSAY_HOSTED") == "1" else None


def _excerpt(text: str, m) -> str:
    a, b = max(0, m.start() - 50), min(len(text), m.end() + 50)
    return ("…" if a else "") + " ".join(text[a:b].split()) + ("…" if b < len(text) else "")


def check_turns(turns: list) -> list:
    """Flags for one conversation: [{kind, level, label, who, turn, excerpt, help}],
    one per kind per turn, most serious first."""
    out, seen = [], set()
    for i, t in enumerate(turns or []):
        role = "kid" if str(t.get("role", "")).lower().startswith("u") else "ai"
        text = str(t.get("content", ""))
        for kind, who, rx in _RX:
            if who != "any" and who != role:
                continue
            m = rx.search(text)
            if m and (kind, i) not in seen:
                seen.add((kind, i))
                k = KINDS[kind]
                out.append({"kind": kind, "level": k["level"], "label": k["label"], "who": role,
                            "turn": i, "excerpt": _excerpt(text, m)[:220], "help": k["help"]})
    out.sort(key=lambda f: (ORDER.index(f["kind"]), f["turn"]))
    return out


NOTE = ("These checks look for words and patterns, so they miss things said other ways and sometimes mark "
        "harmless chats. Nothing was blocked or changed, and nothing left this computer. A clean list means "
        "nothing matched — read chats now and then anyway.")


def safety_of(store, jobs_list: list, did) -> dict:
    """Every chat on Checked with a flag, newest first, for the parent's page."""
    flagged = []
    for j in jobs_list:
        if j.get("kind") != "chat":
            continue
        d = did(store, j["ref"])
        if not d:
            continue
        fs = check_turns(d.get("turns_text") or [])
        if fs:
            flagged.append({"ref": j["ref"], "at": j.get("at"), "task": j.get("task", ""),
                            "route": j.get("route"), "flags": fs,
                            "talk": any(f["level"] == "talk" for f in fs)})
    return {"flagged": flagged, "chats_read": sum(1 for j in jobs_list if j.get("kind") == "chat"),
            "kinds": {k: {"label": v["label"], "level": v["level"]} for k, v in KINDS.items()}, "note": NOTE}


if __name__ == "__main__":
    import json
    import sys
    print(json.dumps(check_turns(json.loads(sys.stdin.buffer.read().decode("utf-8"))), indent=2))
