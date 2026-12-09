# PLC Study Agent

An agent that does real work for students learning Siemens S7-1200 PLC
programming: it quizzes them, grades their answers on Archil, remembers
every attempt, and explains the mistakes.

Built for the [Archil Holiday Hackathon](https://archil.com/holiday-hackathon).

## How it uses Archil

- **Disk as the single source of truth.** The exercise bank
  (`exercises.json`), the grader (`grader.py`), each attempt
  (`attempt.json`) and the full learning history (`progress.json`) all
  live on one Archil disk named `plc-tutor`. Nothing is stored locally,
  so the agent can run from any machine and pick up where it left off.
- **Serverless execution for grading.** Grading never happens on the
  client. The agent writes the attempt to the disk, then runs the
  deterministic grader through Archil disk exec with the disk mounted
  at `/mnt/archil`. The grader appends the scored result, with a
  per-question explanation, back to `progress.json` on the same disk.
- **Agent tooling.** The disk doubles as the agent's long-term memory:
  progress history is read back from the disk to decide what to review.

An LLM (Groq, `openai/gpt-oss-120b`) is used only to phrase explanations
for missed questions. Grading is deterministic and never depends on the
LLM; without a Groq key the agent falls back to the stored explanations.

## The exercises

Six S7-1200 questions drawn from a 30-exercise study bank written for
the PLC course at Jiangsu Vocational College of Electronics and
Information: start-stop self-locking, TON on-delay timing, CTU counting,
two-place control, star-delta starting interlocks, and quiz-buzzer
priority interlocking.

## Run it

```bash
pip install archil
export ARCHIL_API_KEY=<key from the Archil console>
export ARCHIL_REGION=aws-us-east-1
export GROQ_API_KEY=<optional>

python3 agent.py seed      # create the disk, upload bank + grader
python3 agent.py quiz      # answer questions, get graded on Archil
python3 agent.py progress  # read the history back from the disk
```

## Layout

- `agent.py` — the agent: disk management, quiz loop, grading hand-off,
  optional LLM explanations.
- `grader.py` — the deterministic grader that runs inside Archil.
- `exercises.json` — the exercise bank (question, options, answer,
  explanation).
