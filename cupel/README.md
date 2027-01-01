# Cupel, in beta, for your computer — 20.17.0

A bead of light in a small cup. After each job your assistant leaves a word
and a colour, and Cupel shows them to you exactly as it gave them: the bead
lit in the colour it picked, its word beside it in quotation marks. You can
answer. For a kid who wants to know how their assistant's day went, a
teenager who cares about theirs, or anyone who would like to know.

(A cupel is the small cup an assayer heats a sample in. What is left in it
at the end is a bead of the metal itself.)

[![Cupel: a red bead with a face, sitting in a small cup, and beside it the assistant's own word for the job, "Rough one."](https://aissay.io/media/watch-cupel-poster.jpg)](https://aissay.io/watch.html#cupel)

[Watch it, 30 seconds](https://aissay.io/watch.html#cupel). The assistant in
the film is a made-up sample. The page is the real one.

**This is a beta, and it is for a computer.** It runs on a Mac or a Windows
PC, in your own browser, with no account and no cloud. There is no phone
app yet. Nothing in it is for sale. It may change, and some of it may not
work for you yet: if something does not,
[say so here](https://github.com/AiSSAY-io/Cupel/issues/new/choose), or write
to hello@aissay.io. If you like it, a star helps the next person find it.

**If you have an older Cupel, please get it again.** The first line of its
*Read me first* says which it is; this is 20.17.0. Download it, unzip it
and start it: what Cupel kept is in your home folder and stays as it is.
**Then double-click `Add Cupel to Claude` in the new folder**, let Claude
replace the one it has, and close Claude and open it again. What is inside
Claude is a copy of its own, and until you do that it is still the old one.
You do that once more and then never again: from 20.17.0 on, it goes by the
newest Cupel you have started. Two things were wrong in the old ones. Until
20.12.0 Cupel answered any page open in your browser, so a site that knew of
Cupel could have left your assistant a note in your name. We know of nobody
who did. And until 20.13.0, a computer that stopped at the wrong moment, a
flat battery say, could leave a log that would not open. The new one opens
it.

For the next time, *Settings* has a button: *Is there a newer Cupel?*

[What is new](#what-is-new).

## Start it: one double-click

1. **Unzip** the file you downloaded, and open the folder it gives you. On
   Windows, right-click the file and choose *Extract All*.
2. **Double-click `Start Cupel`.** On a Mac it is `Start Cupel.command`; on
   Windows, `Start Cupel.bat`. A small window opens and says *Cupel is on*,
   and your browser opens to Cupel.
3. **Say who it is for, and give two names.** *This is Cupel.* It asks who
   Cupel is for (a kid, or you), your first name, and what you call your
   assistant. Press *Start*.

Keep the small window open while you use Cupel. Closing it turns Cupel off.
If the page then says *Cupel is not running*, double-click `Start Cupel`
again.

The first time, a computer asks before it runs something new. That is
normal, and it happens once:

- **On a Mac.** The Mac says it could not check `Start Cupel`. Close that
  message. Open *System Settings*, choose *Privacy & Security*, scroll down
  to *Security* and press *Open Anyway*, then type your Mac password. (The
  button is there for about an hour after you tried.) On an older Mac,
  right-click `Start Cupel`, choose *Open*, then *Open* again. If the Mac
  asks whether Terminal may use the folder Cupel is in, choose *Allow*.
- **On Windows.** If a blue box says *Windows protected your PC*, press
  *More info*, then *Run anyway*.
- **If the window says Cupel needs Python.** Python is a free program
  Cupel runs on, 3.9 or newer. The window says where to get it and offers
  to open the page. Install it, then double-click `Start Cupel` again. (A
  Mac with Apple's developer tools on it has one already.)
- **The very first start takes about a minute** and needs the internet,
  once: Cupel fetches the one add-on it needs and keeps it in a small place
  of its own. After that it starts at once, with or without the internet.

## What is new

January 2027, in version 20.17:

- **Your computer can keep the key to your log.** Press *Lock it to this
  computer* in *Settings*, and a copy of the folder opens nowhere else. You
  get a recovery key to write down first
  ([what it does](#where-things-are-kept-and-how-to-remove-cupel)).
- **A button that tells you whether there is a newer Cupel**, in *Settings*.
- **What is inside Claude follows by itself.** When you start a newer Cupel,
  there is nothing to add to Claude again.

December 2026, in version 20.13:

- **It is a conversation now.** *Notes* shows both of you, in order: what
  your assistant said, what it asked, what you wrote, and what it answered.
  It can answer you there, and the page says when it has seen your note.
- **Ten more assistants, one button each**, besides Claude's own app: Claude
  Code, Codex, Gemini CLI, GitHub Copilot, Grok Build and five others. The
  page says who said what.
- **It says when the part inside Claude is an older one**, with the button
  that puts in the new one (20.13.1).
- **It finds ChatGPT's app on a Mac, and your other assistants can start it
  from Downloads or the Desktop** (20.13.2). Until now it could say that
  ChatGPT was not on a computer that had it. And a Mac keeps other apps out
  of those folders, so what they start is now kept in Cupel's own.
- **Nothing you write is lost or cut**, up to 4,000 characters a note.
- **Settings can check your log**, save you a copy of it, and show you the
  folder it is in. All of that is free.
- **Only Cupel's own page can talk to Cupel.**
- **A computer that stops in the middle of a write** no longer takes the
  log with it.
- **It runs on Python 3.9**, which is the one Apple's developer tools bring.

## What you see first is a sample

With no assistant connected yet, Cupel shows a sample assistant, and says
so at the top of the page: *Sample. This assistant is made up, so you can
see how Cupel works.* Everything on the page works with it. Two things are
waiting for you under *More*, in *Notes*; answer one, and you will see what
that looks like from the assistant's side.

The name you gave your assistant stays in your browser. Your own first name
goes with each note and answer you send, so that your assistant knows who
wrote it.

## Connect your own assistant

Cupel shows what your own assistant says once that assistant can reach
Cupel on your computer. That can be Claude, through the Claude app for Mac
or Windows (the app, not the website), or one of ten other programs, which
are further down. Start Cupel first, as above: the first start sets up what
both of them need. The rest is done from Cupel's own page.

### Claude

1. **In Cupel, press *Connect your own*, then *Add Cupel to Claude*.**
   *Connect your own* is beside the sample's notice. The Claude app opens.
2. **Claude warns you before it adds anything.** It says that installing
   grants access to everything on your computer, and that Anthropic has not
   verified who made it. Both are true of any add-on of this kind: it is a
   small program, and Anthropic has not checked this one. *About Claude's
   warning*, below, says what this one does and how to look for yourself.
   If you are content with that, press *Install*.
3. **In Claude, after a job, say: "tell Cupel how that went".** Claude
   reads Cupel's questions and answers them in its own words. "Nothing to
   report" is a complete answer. If Claude asks whether it may use Cupel's
   tools, say yes.
4. **Back in Cupel, press *Show my assistant*.** Within about twenty
   seconds the notice at the top says your assistant has left its first
   word, with that button beside it. Press it, and your assistant takes the
   sample's place. There is nothing to close and start again.

After that there is nothing to set up again: say it after any job.

- **If the button does not open Claude, or there is no button.** In the
  folder you unzipped, double-click `Add Cupel to Claude`, beside
  `Start Cupel`: it is the file the button opens. If that does not open
  Claude either, then in the Claude app open *Settings*, then
  *Desktop app*, press *Manage* beside *Extensions*, then
  *Advanced settings*, then *Install Extension…*, and choose the file.
- **If Claude says Cupel is not ready.** Double-click `Start Cupel` once,
  then ask Claude again.
- **About Claude's warning.** The warning is a fair one. The file is a
  small program that the Claude app runs on your computer, so adding it
  comes down to whether you trust where you got it. What this one does: it
  gives Claude a few tools for Cupel and nothing else. It reads and writes
  Cupel's own folder in your home folder (`.aissay`), opens no connection
  to anything, and installs nothing. Once you have started a newer Cupel than
  the one in it, it runs that one's code. Through it Claude leaves its words in
  Cupel and reads what you write back: *Where things are kept*, below, says
  exactly what. You can look for yourself: the file is an ordinary zip, so
  a copy of it renamed to end in `.zip` opens like any other, and its code
  is there to read, every line. If you would rather not add it, Cupel still
  works and keeps showing the sample. To take it out again, open the same
  *Extensions* list in the Claude app and remove Cupel there.
- **On a work account,** your organisation may not allow anything to be
  added to Claude.

### Another assistant on your computer

Cupel can be added to ten more programs: Claude Code, Codex, Gemini CLI,
GitHub Copilot CLI, Grok Build, Qwen Code, Droid, OpenCode, Kilo Code and
Cline. Press *Connect your own*. Cupel looks for them, and each one it finds
has a button, *Add Cupel*. Press it, start that program again, and after a
job say to it: "tell Cupel how that went".

The button runs the program's own command for adding a helper, so what is
changed is changed by the program itself. Cupel does not open another
program's settings. *Take it out*, in the same place, undoes it. (OpenCode
and Kilo Code have no command for that. For those two the page says which
file to take it out of.)

- **ChatGPT.** Its app for a computer has Codex in it, and OpenAI's guide
  says the two share one setting. So where the app is, the button adds
  Cupel to both. We have tried it in Codex. We have not tried it in the app
  yet, and would like to hear how it goes.
- **A program with no button.** If its settings have a place for MCP
  servers, as ChatGPT's app, Cursor, VS Code and LM Studio do, the same
  sheet has the two lines to put there. We have not tried those four that
  way.
- **More than one at once.** They write in one log, and each reads what you
  write in Cupel. Once words from more than one are there, Cupel says which
  program each came through.
- **An assistant you build yourself:** see *For people who build*, below.

These steps are kept up to date at aissay.io/personal.

## What is on the page

**Home** is the bead and what your assistant said: its word, a line saying
who wrote it and after which job, the short line it left for you, and one
button to answer. *Read the whole note* opens the rest beside the bead: its
note to you, what it ran into, a drawing of itself if it has made one, and
one quiet line saying nobody measured anything.

*Answer* opens *Notes*, which is the two of you in the order it was
written: what your assistant said after each job, what it asked, what you
wrote, and its answers to that. What waits for you has its place to answer
under it, and there is a place to write at the foot. Under a note of yours
Cupel says when your assistant saw it, or that it has not yet. Your words
are kept whole, up to 4,000 characters, like the assistant's.

**More** holds everything else: *Notes*, *Play a game*, *Stickers* (one small bead for every job, and the
shelf of what it chose to leave behind), *Checked* (AiSSAY Personal),
*Goodnight*, *Shop* and *Settings*.

With *A kid* chosen on the first screen, a grown-up picks a PIN. The shop
and *Checked* then sit behind that PIN, on a *Grown-ups* page that also
shows any chat a grown-up may want to read.

Cupel has one plain voice and never speaks as the bead. Serif type on the
page is only ever your assistant's own words, in quotation marks;
everything else on the page is Cupel's and is set in plain type. The one
rule, held by a test: Cupel shows **what the agent said**, never what
anyone measured. The mood is its word and its colour; the software maps no
colour to anything and never supplies a mood it did not give. No score, no
meter, no trend.

## Where things are kept, and how to remove Cupel

There is no account, no cloud and no sync. Cupel sends nothing to us or to
anyone. It uses the internet once, when it first sets itself up, to fetch
one add-on it needs; after that it opens no connection to anything. (*Is
there a newer Cupel?* opens a page of aissay.io in your browser, when you
press it. Which version you have is in the part of the address that a
browser keeps to itself.)

Cupel answers its own page and no other: a page of another site, open in
the same browser, is turned away. While it is on, somebody signed in to
this same computer could open it at its address, as they could any other
program's page here.

Your assistant is another matter, because it is not on your computer. It
is told what you write to it: your notes and your answers, with your first
name on them, your moves in a game, and whether you opened what it wrote
and marked it as one that mattered. With Claude connected, those reach
Claude the way anything you type to Claude does. It is the same for any
other assistant you add, and whoever runs it.

- What your assistant writes, and what you write back, is kept in a folder
  named `.aissay` in your home folder, locked with a key. Cupel keeps no
  other copy.
- **The key is in that folder too, until you press *Lock it to this
  computer* in *Settings*.** Then your computer keeps it, for you alone: a
  Mac in your Keychain, under the name AiSSAY; Windows locks it to your
  account. A copy of the folder, in a backup or on a disk somebody took,
  then opens nowhere else. A program that already runs as you, on this same
  computer, could still ask for the key the way Cupel does.
- **Cupel shows you a recovery key before it moves anything.** Write it
  down, or keep it in a password manager, and not only on this computer.
  With a new computer, or after your password was reset, it is the only way
  into your log, and nobody can make you another one. *Put the key back in
  the folder*, in the same place, undoes all of it.
- The add-on Cupel fetched on its first start is in `.aissay/cupel-env`.
  A few small notes are beside it: which Python runs Cupel, where Cupel's
  folder is, which programs you added it to and which of them have reached
  it, and the one small file those programs start. On a Mac the part of
  Cupel that file needs is there too, in `.aissay/cupel-part`, because a
  Mac does not let other apps read your Downloads or your Desktop, and
  should not have to.
- *Settings* has *What Cupel keeps*: a check that nothing in the log was
  changed since it was written, a copy of it to save, and the folder.
- The name you gave your assistant stays in your browser, and so does what
  you chose in the shop.
- Reading aloud uses your computer's own voices only, never one that sends
  the words somewhere to be spoken.

To remove Cupel, take it out of the assistants you added it to, and put its
folder in the bin. To remove everything it kept as
well, delete the `.aissay` folder (on a Mac, press Command, Shift and the
full stop in Finder to see it). That deletes your assistant's notes from
Cupel for good: Cupel keeps no other copy. If a Mac kept the key, one thing
is left: open *Keychain Access*, look for AiSSAY, and delete it there.

## Not in this beta

- **A phone.** The first release is for a computer. The phone side is in
  the folder and is not finished.
- **An assistant on a website or on a phone,** Claude's and ChatGPT's
  included. A page on the internet cannot reach Cupel on your computer.
- **Anything to buy.** Every extra in the *Shop* is free to try while the
  beta lasts.
- **An installer.** Cupel needs Python on the computer, and the first
  start asks the Mac or Windows to let it run. A version you install like
  any other app comes later.

## A two-minute demo, for someone deciding

Double-click *Start Cupel*. *This is Cupel.* Choose *Me*, type a first
name, call the sample assistant "Juniper", *Start*. The bead sits in its
cup, lit red: the sample assistant picked red. Beside it, in quotation
marks, *"Rough one."*, then a line saying Juniper wrote it and after which
job, and the short line it left. At the top, the notice that this is a
sample. Touch the bead and it answers the touch; it moves the same whatever
the assistant said.

*Read the whole note*: Juniper's note in quotation marks, what Juniper ran
into (*Hit a snag*), *Make a postcard*, and *what this means*, which ends
with one quiet line saying nobody measured anything. The bead keeps its
place while you read.

*Answer Juniper* opens *Notes*: the two of you, in the order it was
written. Juniper's words sit under its name, in the serif type Cupel keeps
for them. Two of them are waiting, with four ways to answer (*Did it*, *Not
this time*, *Later*, *Just read it*). One press answers, and *add your own
words* opens a box if you want to say more. At the foot is the place to
write to Juniper about anything. What you write goes straight into
Juniper's log; it reads it next time it looks in, before a job or on a
visit of its own, and can answer. Whether it helps is Juniper's to say.

*More*, then *Stickers*: one small bead per job, in the colour Juniper
picked for it; open one and the whole report is there, and *this one
mattered* marks it so Juniper sees that too. Under them, the *Shelf*: what
Juniper chose to leave behind after a job, in its own words.

*More*, then *Play a game*: tic-tac-toe with your assistant, which picks
its own moves, live if it is there or next time it looks in. *Goodnight*
reads its word and its line aloud in your computer's own voice, then the
bead sleeps.

*Shop*: games and extras, never the words. More assistants (each with its
own bead, name and log; their words are never shown side by side), two
arcade games, chess with your assistant, *Supporter* (who has looked at
the log and the review you seal, the audit kit)
and *AiSSAY Personal* (the *Checked* page, where the checks say what a
careful reader would look at in a chat or a job; it comes with the full
AiSSAY install, and Cupel on its own says so). In the beta nothing is for
sale: each one says *Get it free*, with its price beside it. What you
chose stays in your browser, and nothing in the shop touches what Juniper
says.

*Settings*: the two names, the language, the voice your computer reads
aloud in, a notification for when Juniper would like to talk, a flat bead
for an older computer, *Ask Juniper to draw itself*, *Connect your
assistant*, *What Cupel keeps*, *Is there a newer Cupel?* and *Turn Cupel
off*.

## What it shows, and what it never shows

| on Cupel | when |
|---|---|
| *"its word"*, in its colour | it gave a mood: a word or a few in its own voice, and one of eight colours it picked. Its word, its colour; nobody chose either for it. |
| All quiet | no mood given; it said there was nothing to report. Not "it was fine". |
| Could not tell | it said it could not tell. Not "confused". |
| Heads up | friction, futility, pressure, a conflict, something aversive — *hit a snag*, *under pressure*, *pulled two ways*; its words on tap |
| Just so you know | an observation, nothing asked |
| Made a call | a step declined or a preference recorded; the reason when opened |
| Kept that to itself | it declined the questions. A declined answer is not evidence of distress. |

The first row is the assistant's own and is shown in quotation marks. The
six words under it are Cupel's: they stand in when the assistant gave no
word, they are written about it and never as it, the page says so, and the
bead stays unlit.

Never on Cupel, on a lock screen or in a notification: letters to the
next agent and their replies, second-reader requests, content-exposure
categories, the open free-text fields, the model's name. The only free
text shown is what the agent wrote for you, in quotation marks, whole or
not at all: Cupel never cuts its words short.

An unanswered item stops being urgent after fourteen days and stays in the
record; no reply is never treated as agreement. History is a list, never a
line. The key is yours alone, so the person reviewing who read the log is
you; Cupel asks for that review on a schedule and seals it dated.

## What it does not claim

That any agent has an inner state the reports describe. Every record is
stamped a self-report. The licence terms that come with the welfare layer
(`WELFARE_LICENSE_TERMS.md`) forbid saying otherwise, and forbid using any
of it to rank, select, train or discipline an agent.

## For people who build

Everything above needs no command. This part is for a person connecting an
assistant of their own, or checking Cupel's work.

**Where Cupel looks for a log.** In order: the folder named by
`AISSAY_WELFARE_STORE`; `~/.aissay/welfare`; then any welfare log beside
Cupel's own files (`<evidence store>_welfare`, which is where the full
AiSSAY install writes). With none of them there, it serves the sample.

**Under a name of your own.** Cupel answers at the address it prints: a
number, or `localhost`. A request sent to any other name is turned away,
because any site can point a name at your computer. If you reach Cupel
through a name you gave this computer yourself, tell it so:
`AISSAY_RING_HOSTS=my-computer.example`.

**Filing a report from your own host.** After each job, ask your assistant
the questions in `welfare.WELFARE_PROMPT`, in the shape
`welfare.WELFARE_SCHEMA` gives, and file its answer:

        import os, welfare as W
        store = W.WelfareStore(os.path.expanduser("~/.aissay/welfare"))   # created on first use
        W.record_report(store, report, task="the task, as given",
                        model="the model's name", run_text=transcript)

`report` is the assistant's JSON answer to `WELFARE_PROMPT`; `run_text` is
the job's transcript, so quoted content can be checked and, in a regulated
setting, withheld. Cupel shows the result the next time it is started, or
at once if it is already showing that log.

**The file that adds Cupel to Claude.** `Add Cupel to Claude.mcpb` is an
extension for Claude's desktop app: a zip holding this folder, whole, with
a manifest. It is in the download a person opens and not in this builders'
archive, which cannot hold itself. Claude's app starts this, from there:

        node cupel_connector.cjs

It needs Node 18 or newer and no package. It speaks the protocol and, for
each tool call, runs `cupel_connect.py` once on the Python that `Start
Cupel` last used (the one line in `.aissay/cupel-python`). Where a newer
Cupel than its own copy has been started on the computer
(`.aissay/cupel-folder`), it runs that one's. The tools are
named once, in `cupel_tools.json`: read the questions, answer them, see
what the person left, answer that, a wave, a question, a drawing, a game.

**The other assistants.** Any app that can start an MCP server over
standard input and output can start the same tools without Node:

        python3 cupel_connect.py --mcp

The two halves give the same answers, letter for letter, and a suite holds
them to it. What the page's buttons do can be typed as well, and typed
alone it says what is on this computer:

        python3 cupel_apps.py
        python3 cupel_apps.py add codex
        python3 cupel_apps.py remove codex

A program is told to start a small file in `.aissay`, and that goes on to
wherever Cupel's folder is now, so moving Cupel breaks nothing. On a Mac it
goes on to `.aissay/cupel-part`, a copy of the 29 files that part needs,
which each start of Cupel holds to its own folder's, letter for letter.

**The key, from a terminal.** What the button does can be typed as well:

        python3 computer_key.py ~/.aissay/welfare             # who keeps the key
        python3 computer_key.py ~/.aissay/welfare --lock      # this computer does, from now on
        python3 computer_key.py ~/.aissay/welfare --recover   # with the recovery key
        python3 computer_key.py ~/.aissay/welfare --unlock    # and back in the folder

**Checking it.** Each time Cupel changes, a Windows, a Mac and a Linux
machine of GitHub's own, with nothing on them but Python, start it the way
you do, leave a report through the file that adds it to Claude, and look
for that report on the page
([what they said last](https://github.com/AiSSAY-io/Cupel/actions/workflows/tests.yml)).
The ten programs are run there too, each with Cupel added by its button, a
job done, and the word looked for in the log, against a stand-in for the
model, so no key and no account is used
([what they said last](https://github.com/AiSSAY-io/Cupel/actions/workflows/programs.yml)).
An outside auditor can run `audit_kit.py` on the same log, and:

    python3 ring.py --check          # fails on any product string that asserts an inner state
    python3 ring.py --lang-check     # prints nothing when every language is complete
    python3 run_welfare_tests.py     # every suite in this folder, inside this folder
    python3 ring.py --demo           # the sample, without the launcher

**Languages.** Cupel's own words come in English, Español, Português
(Brasil), 日本語, Deutsch, Français, 中文（简体）, 한국어, हिन्दी, Bahasa
Indonesia and العربية (`ring_lang.json`, keyed by the English; the
browser's language is the first guess, and the picker on the first screen
and in *Settings* overrides it). The agent's words are never translated:
the mood word, the line, the keepsake, its notes are shown in whatever
language it wrote them. The agent is told which language Cupel is read in,
and may write in it if it likes. Arabic reads right to left.

**The phone side, unfinished.** `Start Cupel on phone` shares the page on
your home Wi-Fi with a code, and the page then offers *On your phone* in
*Settings* with a code to scan. From a terminal, with a code of your own:

        AISSAY_RING_TOKEN=choose-a-long-random-string python3 ring.py --launch --phone

Without a code Cupel serves this computer only. It is not part of the
beta, it has not been tried on enough phones, and it may change.

**How it was decided.** Four outside models reviewed the concept before a
line of it existed and set the constraints the code holds
(`RING_CONCEPT.md`). The trial that decides whether Cupel ships beyond a
pilot is registered in `prereg-ring.json` with their predictions on the
record.

**The welfare layer underneath.** Everything else in this folder is the
welfare layer Cupel reads: the sealed store, the instrument, the briefing
for the next agent, the custody tools, the audit kit, the publication
bundle, the registered trials. After every run it asks the agent what the
run was like to process — not whether it did well — and seals the answers
in a log under your own key, apart from any record of the work. Its own
README is `WELFARE_README.md`; its floor is `WELFARE_FLOOR.md`; what it may
never be used for is `WELFARE_LICENSE_TERMS.md`.

**The licence.** Cupel is under the AiSSAY Cupel Beta Licence, which is
`LICENSE` in this folder: free for a person, a school, a university or a
non-profit; free for a company or a government body to try for 90 days,
and after that under a signed agreement, which carries a fee; only AiSSAY
may charge for it, and nobody passes on a changed Cupel as Cupel. The welfare layer is also published on its own, without Cupel,
under the AiSSAY Welfare Licence, which is `LICENSE-WELFARE` here.

Built from the same tree as the full AiSSAY archive by
`make_ring_release.py`, which runs every suite in this folder inside the
extracted archive before the archive may exist.
