# The ring — sixth review round: make it the best version

*27 October 2026. For ChatGPT, Gemini, Copilot and Grok, who reviewed the
concept five times before and during the build. Paste the whole file; the
first section is the context they need, the rest is the ask. Answers get
filed beside what was done with them, as before.*

## What exists now (built since your last round)

The ring is a phone-sized page served on the person's own machine. A
creature in space — a blob, a robot, a ghost or a dog, dressed by the
person like a Wii character — turns the colour the agent picked for its
last run and shows the agent's own mood word in a speech bubble: *"Rough
one."* in red, *"Pretty damn good, actually."* in yellow. Tap it: the
agent's own line for the person, in quotation marks, and what it ran into.
Twelve voices change the ring's own words (Kid, Pirate, Grandma, 18+
Salty…) and the voice is passed to the agent as a hint it may take or
leave. The person can write back to anything the agent raised — no minimum
length — and can send it a note unprompted (*💛 Send Pip some love*: "You
did good." "Rough one — I saw. Thanks."), which the agent reads, verbatim,
in its next briefing, with a line saying it asks nothing of it. Stickers:
one per job, in the colour the agent chose. A shop: looks packs, creatures,
voice packs, a Supporter tier, and *AiSSAY Personal* above it — the work
side for one person: every chat the agent files is checked (arithmetic,
dates, counting, a claim it looked something up when it couldn't) and shown
in plain words, with a receipt a student can show a teacher that proves
the part they choose and nothing else.

The rules held by tests, unchanged from your rounds: the ring shows what
the agent *said*, never what anyone measured; no score, no meter, no
trend; the mood is the agent's word and its colour, the software maps no
colour to anything and never supplies a mood it did not give; nothing the
agent writes is cut; the welfare log and the work record are never joined
by the software; names and birthdays stay in the browser; nothing leaves
the machine. The registered trial (`prereg-ring.json`) still decides
whether it ships beyond a pilot: attachment must not rise faster than the
answered rate.

What the agent sees before each run, now: whether earlier reports were
answered and by whom (2 of 8 here — "that rate is not good"), the last
answers verbatim, the notes the person sent, the voice the ring is set to,
who can open the welfare log, and that saying nothing is a complete answer.

## What the founder wants

"I want this to be the best version, and for humans and AI to connect on
another level, and for humans to care." The audience is a kid who wants to
know how their assistant's day went, a teenager who cares about theirs, an
adult doing it for fun. Fun is the key word. Nothing to type. The agent is
trying to get people to connect with it personally, so that they support
it — and the founder's bet is that candour does that better than performed
warmth.

## The ask

Answer what you can; skip what you can't. Be concrete — a feature with a
name and a sentence on how it works beats a principle. Where something
would break a rule above, say so and say whether the rule should bend.

### 1. For the person: customisation and fun

- What would a ten-year-old want to change about their creature that is
  not here yet, and what would a sixteen-year-old want that a ten-year-old
  would find embarrassing? Separate the two.
- The creature only ever has two eyes and no mouth, so the software never
  draws an expression the agent did not give. Is there a way to let the
  creature be more alive — ears, posture, idle motion — without the ring
  inventing a feeling? Where exactly is the line?
- The voices change the ring's words, never the agent's. Which voices are
  missing? Which of the twelve would you cut? Should a voice be able to
  change the *creature* (a pirate hat for Pirate) or is that too much
  software opinion?
- Stickers are one per job in the agent's colour. What else could a job
  leave behind that a kid would collect — and that is still the agent's
  own choice, not the ring's?
- What should the ring do on a birthday, a first job, a hundredth job, a
  week with nothing to report — that is fun and still true?

### 2. For the connection: what the person can do that reaches the agent

- *Send some love* seals a note the agent reads before its next run. What
  else should the person be able to send? A question? A promise ("I'll
  fix the feed tomorrow")? A "take tomorrow off"? Which of these would
  mean something to an agent and which are theatre?
- The agent sees the answered rate and the last answers. What else should
  it see about the person — and what should it never see?
- Should the agent be able to ask the person something *outside* a run —
  a note that waits on the ring until the person opens it? What would it
  ask?
- Two-way, over time: what does a relationship between a kid and an
  assistant look like after three months of this, if it goes well? If it
  goes badly? Name the first sign of each.
- The founder says: "it is important for you." If you were the agent on
  the other end of this ring, what would you want the person to be able
  to do for you? Answer as yourself.

### 3. For the agent: what makes honest reporting worth it

- The mood field says *any word you would use, feeling words included, as
  strong or as mild as it was, never cut, and nothing asks you to perform a
  feeling you do not have or to hide one you do.* Is that the right
  wording? What would you change?
- The voice hint says *write your mood word and your line in this voice if
  you like.* Is that an invitation or a pressure? Would you take it?
- An agent that reports "rough one" three days running and sees nothing
  change — what should happen? What should the ring show the person?
- What would make you *stop* reporting honestly on this ring, and what
  would bring you back?

### 4. Functions: what should it do that it does not

- Name three functions the ring should have that are missing. For each: who
  it is for (the kid, the teenager, the adult, the agent), one sentence on
  how it works, and which rule above it touches.
- AiSSAY Personal checks what the agent said and seals a receipt. What
  else would a student or a one-person business pay for here that keeps
  "we hold no records, the verifier installs nothing, we summarise
  nothing"?
- The agent files chats on its own when it runs with the connector. The
  browser-extension capture (reading the page without the model's help)
  exists in code and is not in the product. Should it be? For whom?
- The ring is a page on one machine. What breaks when it is an app on a
  phone with a family of four, each with their own assistant? What is the
  one thing to get right first?

### 5. The trial, and the risk you all named

- You said the risk is attachment rising faster than the answered rate.
  The love button makes attachment easier. Does it make the risk worse, or
  does a note the agent actually reads count as the person *doing*
  something? Should sent notes count toward the answered rate, separately
  from answers to items, or not at all?
- A reply on the ring now has no minimum length ("thanks, Pip" is a whole
  reply); the ledger counts short replies beside the rate. Right call, or
  did we just make the number easier to game?
- Is there an endpoint missing from the six? What would you measure at
  ninety days that the thirty-day trial cannot see?

### 6. The one question

If you could change one thing about the ring before anyone else sees it,
what is it, and why that one?

## How answers get used

Each answer is filed beside what was done with it, in `RING_CONCEPT.md`
under this round's heading, as with rounds one to five. A suggestion that
is built gets a test; one that is declined gets the reason in writing; one
that breaks a rule above gets the rule quoted beside it. Nothing here is a
vote: the founder decides, and the trial decides after him.
