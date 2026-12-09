# PLC Study Agent — upgrade log (2026-12-09)

Upgrade driven by an external review with two findings:

1. **"The agent is not really an agent"** — `quiz` asked questions in fixed
   bank order and never looked at the stored history.
2. **README overclaimed** — it said progress history "is read back from the
   disk to decide what to review", but no code did that.

Plus: the exercise bank was expanded from 6 to 30 questions.

## What changed

- `agent.py`
  - New `review` command: aggregates `progress.json` into per-topic error
    rates and per-question miss counts, prints the weakest topics, the
    specific missed question ids, and a suggested review order — all
    computed from the stored records.
  - `quiz` is now adaptive: missed questions first (most-missed, then most
    recent), then questions from the weakest topics, then a random fill.
    It opens with a hint line derived from the real history. With no
    history it falls back to bank order.
  - Robust answer input: non-numeric or out-of-range entries are rejected
    with a hint and re-asked instead of crashing (`int(raw)` used to throw).
  - The agent can also run directly on a mounted disk without the SDK
    (`LocalDisk`, selected when `ARCHIL_API_KEY` is unset or
    `ARCHIL_DISK_DIR` points at the mount). This is how the on-disk test
    below was run inside Archil disk exec.
  - `seed` now also uploads `agent.py`, so the disk is self-contained.
- `grader.py` — `progress.json` is now rewritten atomically (temp file +
  `os.replace`); unknown question ids in an attempt are skipped instead of
  crashing. The original attempt format is graded exactly as before.
- `exercises.json` — 6 → 30 questions, 21 topics. New questions were
  Gemini-reviewed before admission (24 of 25 admitted, 1 dropped);
  see `REVIEW-bank.md`.
- `README.md` — demo video link added; exercise-bank source section added;
  feature descriptions rewritten to match the code.

## On-disk verification (Archil disk `plc-tutor`, dsk-0000000000285cd8)

Files synced to the disk and md5-verified against the local copies:
`exercises.json` (30 questions), `grader.py`, `agent.py`.
Existing `progress.json` (6 records) was not modified or deleted; the test
quiz appended a 7th record.

### Scripted adaptive quiz (pty driver, learner `upgrade-test`)

The driver first typed `abc` at the first prompt (invalid input), then
deliberately answered the first question wrong and the rest correctly.

```text
PLC Study Agent quiz. Type the option number, or q to stop.
Last time you missed the star-delta starting question (ex05) -- it comes first.

[Star-delta starting] During star-delta starting, why must the star contactor and the delta contactor be interlocked?
  0. To reduce the starting current
  1. To prevent a phase-to-phase short circuit if both close at once
  2. To make the changeover faster
  3. To protect the thermal relay
> abc
Please enter a number from 0 to 3, or q to stop.
> 2

[TON on-delay timer] An S7-1200 TON timer has PT = T#5s. ...
> 1

[Star-delta starting] In a star-delta starter, a short changeover pause (dead time) is inserted ...
> 1

[PID control basics] Industrial PID controllers usually apply derivative action to the process value ...
> 1

[CTU up counter] A CTU counter has PV = 4. ...
> 1

[Analog scaling] An S7-1200 analog input channel is configured for a 4-20 mA transmitter ...
> 1

Score: 5 / 6

Missed: Star-delta starting (ex05)
If the star and delta contactors are closed at the same time, phases are shorted together. ...
```

Selection order in the graded record: `ex05, ex02, ex27, ex19, ex03, ex16`

- `ex05` first: most-missed question in history (5 misses in 6 records) and
  missed in the most recent session — the opening hint says exactly this.
- `ex02` second: the only other previously missed question.
- `ex27` third: weakest-topic pull — it is the other Star-delta question
  (topic error rate was 5/6 = 83% before this run).
- `ex19, ex03, ex16`: random fill (includes new-bank questions).
- Invalid input `abc` produced a hint and a re-prompt, no crash.
- Score 5/6 with exactly the one deliberate miss; the record was appended
  by the grader running on Archil, as before.

### `review` command output (after the test quiz)

```text
Review based on 7 stored session(s) on the disk: 42 answers, 7 wrong (17% error rate).

Topics by error rate (weakest first):
  Star-delta starting: 6/8 wrong (75%)
  TON on-delay timer: 1/7 wrong (14%)
  Analog scaling: 0/1 wrong (0%)
  CTU up counter: 0/7 wrong (0%)
  PID control basics: 0/1 wrong (0%)
  Quiz buzzer interlock: 0/6 wrong (0%)
  Start-stop self-locking: 0/6 wrong (0%)
  Two-place control: 0/6 wrong (0%)

Questions missed most often:
  ex05 (Star-delta starting): missed 6 of 7 attempts
  ex02 (TON on-delay timer): missed 1 of 7 attempts

Suggested review order:
  1. Star-delta starting -- redo ex05
  2. TON on-delay timer -- redo ex02

Start with Star-delta starting: it has your highest error rate (6 wrong of 8 answers).
```

Cross-check against `progress.json`: 7 records; Star-delta attempts =
6× ex05 + ex27 (this run) + ex05 (this run) = 8, wrong = 5 old ex05 misses
+ this run's ex05 miss = 6. ✔ Consistent.

### `progress` command output

```text
2026-12-09T07:18:08.185511Z  demo: 5/6
2026-12-09T08:38:05.222770Z  demo-run: 5/6
2026-12-09T08:48:26.538109Z  demo-v2: 5/6
2026-12-09T08:49:55.681285Z  demo-v2: 5/6
2026-12-09T09:00:11.589282Z  demo-v3: 5/6
2026-12-09T09:01:21.413441Z  demo-v3: 5/6
2026-12-09T09:50:22.369892Z  upgrade-test: 5/6
```

Note: during the sync, an early chunked-upload attempt briefly truncated
the disk's `exercises.json` to 0 bytes (a shell redirection ran before its
input file existed in the stateless exec environment). It was immediately
replaced with the new 30-question bank and md5-verified; `progress.json`
and `attempt.json` were never touched.
