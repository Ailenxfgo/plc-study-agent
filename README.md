# PLC Study Agent

An agent that does real work for students learning Siemens S7-1200 PLC
programming: it quizzes them, grades their answers on Archil, remembers
every attempt, and explains the mistakes. It also reads its own memory
back: quizzes are adaptive, and a `review` command turns the stored
history into a concrete study plan.

Built for the [Archil Holiday Hackathon](https://archil.com/holiday-hackathon).

**Demo video:** https://youtu.be/5vpSxrh2nHk

## How it uses Archil

- **Disk as the single source of truth.** The exercise bank
  (`exercises.json`), the grader (`grader.py`), the agent itself
  (`agent.py`), each attempt (`attempt.json`) and the full learning
  history (`progress.json`) all live on one Archil disk named
  `plc-tutor`. Nothing is stored locally, so the agent can run from any
  machine and pick up where it left off.
- **Serverless execution for grading.** Grading never happens on the
  client. The agent writes the attempt to the disk, then runs the
  deterministic grader through Archil disk exec with the disk mounted
  at `/mnt/archil`. The grader appends the scored result, with a
  per-question explanation, back to `progress.json` on the same disk
  (rewritten atomically, so a crash cannot corrupt the history).
- **The disk is the agent's memory — and the agent uses it.** Before
  each quiz, the agent reads `progress.json` and selects the questions
  adaptively: questions the learner has missed before come first, then
  questions from their weakest topics, then a random fill. The `review`
  command reads the same history and reports per-topic error rates, the
  specific questions missed most often, and a suggested review order.

An LLM (Groq, `openai/gpt-oss-120b`) is used only to phrase explanations
for missed questions. Grading is deterministic and never depends on the
LLM; without a Groq key the agent falls back to the stored explanations.

## The exercises

Thirty multiple-choice questions on S7-1200 topics: start-stop
self-locking and fault diagnosis, jog + continuous control,
forward/reverse and double interlocking, two-place control, sequential
start/stop control, star-delta starting and changeover timing, TON /
TOF / TP timers, CTU / CTD counters, a two-timer blinker, quiz-buzzer
priority interlocking, analog scaling and 4–20 mA wire-break
diagnostics, PID basics, PROFINET device-name diagnostics, HMI
operation and alarms, safety relays and E-stop design, motor overload
protection, first-out alarm indication, and level control with
hysteresis.

### Where the bank comes from

The questions were adapted by the author from his own 30-exercise
S7-1200 ladder-logic workbook, written for the PLC course at Jiangsu
Vocational College of Electronics and Information (the workbook itself
is sold as a study aid: start-stop and interlock drills, timer and
counter applications, sequential step control, and integrated projects
such as traffic lights, liquid mixing and a simplified elevator). The
workbook's ladder exercises were reworked into multiple-choice
questions and extended with new topics (analog, PID, PROFINET, HMI,
safety). Every new question's answer and explanation was independently
reviewed with Gemini before admission — 24 of 25 candidates passed, one
was dropped as misleading; see `REVIEW-bank.md` for the full record.

## Run it

```bash
pip install archil
export ARCHIL_API_KEY=<key from the Archil console>
export ARCHIL_REGION=aws-us-east-1
export GROQ_API_KEY=<optional>

python3 agent.py seed      # create the disk, upload bank + grader + agent
python3 agent.py quiz      # adaptive quiz, graded on Archil
python3 agent.py review    # weakest topics and what to redo, from history
python3 agent.py progress  # read the history back from the disk
```

The agent can also run directly on a mounted disk (for example inside
Archil disk exec, where the disk is mounted at `/mnt/archil`) without
the SDK: set `ARCHIL_DISK_DIR` to the mount path, or run it where
`/mnt/archil` exists and no `ARCHIL_API_KEY` is set.

## Run the tests

From the repository root, run the offline suite with Python 3:

```bash
python3 -m unittest discover
```

The tests use the standard library and run the grader in a temporary
directory. They require no Archil SDK, API keys, or network access.

## Layout

- `agent.py` — the agent: disk management, adaptive quiz selection,
  `review` analysis, grading hand-off, optional LLM explanations.
- `grader.py` — the deterministic grader that runs inside Archil.
- `exercises.json` — the exercise bank (30 questions: question, options,
  answer, explanation).
- `REVIEW-bank.md` — how the expanded bank was reviewed before admission.
- `UPGRADE-LOG.md` — the adaptive-memory upgrade and its on-disk test log.
