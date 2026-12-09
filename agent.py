#!/usr/bin/env python3
"""PLC Study Agent: an agent that does real work for PLC students.

The agent keeps its exercise bank and every learner's progress on an
Archil disk, and it grades attempts by running a deterministic grader
with Archil serverless execution against that disk. An LLM (Groq) is
used only to phrase explanations; grading itself never depends on it.

The disk is also the agent's memory, and the agent actually uses it:

- `quiz` is adaptive. Before asking anything it reads the stored
  history: questions the learner has missed before come first, then
  questions from their weakest topics, then a random fill. With no
  history it simply starts with the bank in order.
- `review` reads the same history and reports, per topic, the real
  error rates, the specific questions missed most, and a suggested
  review order -- all computed from the stored records.

Usage:
  export ARCHIL_API_KEY=...        # from the Archil console
  export ARCHIL_REGION=aws-us-east-1
  export GROQ_API_KEY=...          # optional, for LLM explanations
  python3 agent.py seed            # create the disk and upload the bank
  python3 agent.py quiz            # take an adaptive quiz in the terminal
  python3 agent.py review          # weakest topics + what to review, from history
  python3 agent.py progress        # show stored progress from the disk

The agent can also run directly on a mounted disk (e.g. inside Archil
disk exec, where the disk is at /mnt/archil) without the SDK: set
ARCHIL_DISK_DIR to the mount path, or just run it where /mnt/archil
exists and no ARCHIL_API_KEY is set.
"""
import json, os, random, subprocess, sys

try:
    import archil
except ImportError:  # SDK not installed: local-disk mode only
    archil = None

DISK_NAME = "plc-tutor"
QUIZ_SIZE = 6
HERE = os.path.dirname(os.path.abspath(__file__))


class LocalDisk:
    """File-backed stand-in for an Archil disk mounted at a local path.

    Implements the small part of the disk interface the agent uses
    (get_object / put_object / exec) against plain files, so the same
    agent code runs inside Archil disk exec with the disk mounted at
    /mnt/archil. Writes are atomic (temp file + os.replace)."""

    def __init__(self, base):
        self.base = base
        self.id = "local:" + base

    def get_object(self, name):
        with open(os.path.join(self.base, name), "rb") as f:
            return f.read()

    def put_object(self, name, data):
        path = os.path.join(self.base, name)
        tmp = path + ".tmp"
        with open(tmp, "wb") as f:
            f.write(data)
        os.replace(tmp, path)

    def exec(self, command):
        proc = subprocess.run(command.replace("/mnt/archil", self.base),
                              shell=True, capture_output=True, text=True)

        class Result:
            pass

        result = Result()
        result.stdout = proc.stdout
        result.stderr = proc.stderr
        return result


def _sdk_mode():
    return archil is not None and bool(os.environ.get("ARCHIL_API_KEY"))


def get_disk():
    if _sdk_mode():
        for d in archil.list_disks():
            if getattr(d, "name", None) == DISK_NAME:
                return archil.get_disk(d.id)
        return archil.create_disk(name=DISK_NAME).disk
    return LocalDisk(os.environ.get("ARCHIL_DISK_DIR", "/mnt/archil"))


def seed():
    disk = get_disk()
    for name in ("exercises.json", "grader.py", "agent.py"):
        with open(os.path.join(HERE, name), "rb") as f:
            disk.put_object(name, f.read())
    print(f"Seeded disk {disk.id} with exercises.json, grader.py and agent.py")


def load_bank(disk):
    return json.loads(disk.get_object("exercises.json").decode())


def load_progress(disk):
    try:
        return json.loads(disk.get_object("progress.json").decode())
    except Exception:
        return []


# ---------------------------------------------------------------------------
# History analysis: the agent's memory, shared by `quiz` and `review`.
# ---------------------------------------------------------------------------

def analyze_history(progress):
    """Aggregate stored records into per-question and per-topic stats."""
    per_question, per_topic = {}, {}
    for idx, rec in enumerate(progress):
        for r in rec.get("results", []):
            q = per_question.setdefault(
                r["id"], {"attempts": 0, "wrong": 0, "last_wrong": -1,
                          "topic": r["topic"]})
            q["attempts"] += 1
            t = per_topic.setdefault(r["topic"], {"attempts": 0, "wrong": 0})
            t["attempts"] += 1
            if not r["correct"]:
                q["wrong"] += 1
                q["last_wrong"] = idx
                t["wrong"] += 1
    return per_question, per_topic


def _error_rate(stats):
    return stats["wrong"] / stats["attempts"] if stats and stats["attempts"] else 0.0


def select_questions(bank, progress, size=QUIZ_SIZE):
    """Adaptive selection: missed questions first (most-missed, then most
    recent), then questions from the learner's weakest topics, then a
    random fill from what is left. No history -> bank order."""
    if not progress:
        return list(bank[:size])
    per_question, per_topic = analyze_history(progress)
    by_id = {e["id"]: e for e in bank}

    missed = [qid for qid, s in per_question.items()
              if s["wrong"] > 0 and qid in by_id]
    missed.sort(key=lambda qid: (-per_question[qid]["wrong"],
                                 -per_question[qid]["last_wrong"]))
    selected = [by_id[qid] for qid in missed]
    chosen_ids = {e["id"] for e in selected}

    rest = [e for e in bank if e["id"] not in chosen_ids]
    # Weakest-topic priority: unseen questions of a weak topic still rank
    # by their topic's error rate; topics never attempted have rate 0.
    weak_first = sorted(
        (e for e in rest if _error_rate(per_topic.get(e["topic"])) > 0),
        key=lambda e: (-_error_rate(per_topic[e["topic"]]),
                       0 if e["id"] not in per_question else 1))
    for e in weak_first:
        if len(selected) >= size:
            break
        selected.append(e)
        chosen_ids.add(e["id"])

    rest = [e for e in bank if e["id"] not in chosen_ids]
    random.shuffle(rest)
    for e in rest:
        if len(selected) >= size:
            break
        selected.append(e)
    return selected[:size]


def history_hint(progress, selected):
    """One opening line grounded in the learner's real history, or None."""
    if not progress or not selected:
        return None
    last_missed = [r for r in progress[-1].get("results", [])
                   if not r["correct"]]
    if last_missed:
        first = last_missed[0]
        if selected[0]["id"] == first["id"]:
            return (f"Last time you missed the {first['topic'].lower()} "
                    f"question ({first['id']}) -- it comes first.")
        return (f"Last time you missed: "
                + ", ".join(r["id"] for r in last_missed)
                + ". Missed questions come first today.")
    per_question, per_topic = analyze_history(progress)
    missed = [qid for qid, s in per_question.items() if s["wrong"] > 0]
    if missed:
        top = max(missed, key=lambda qid: per_question[qid]["wrong"])
        return (f"You have missed {top} ({per_question[top]['topic']}) "
                f"{per_question[top]['wrong']} time(s) before -- "
                f"it comes first today.")
    return "No misses in your history so far -- keeping it mixed."


def explain_with_llm(question, chosen_text, correct_text, fallback):
    """Optional Groq explanation. Falls back to the stored explanation."""
    key = os.environ.get("GROQ_API_KEY")
    if not key:
        return fallback
    try:
        import urllib.request
        body = json.dumps({
            "model": "openai/gpt-oss-120b",
            "messages": [{"role": "user", "content":
                f"A PLC student answered a quiz question.\nQuestion: {question}\n"
                f"They chose: {chosen_text}\nCorrect answer: {correct_text}\n"
                f"Explain in 2-3 short sentences why the correct answer is right "
                f"and what misconception the chosen answer shows."}],
            "max_tokens": 400,
        }).encode()
        req = urllib.request.Request("https://api.groq.com/openai/v1/chat/completions",
                                     data=body, method="POST")
        req.add_header("Authorization", f"Bearer {key}")
        req.add_header("Content-Type", "application/json")
        with urllib.request.urlopen(req, timeout=30) as resp:
            out = json.loads(resp.read())
        return out["choices"][0]["message"]["content"].strip() or fallback
    except Exception:
        return fallback


def ask_choice(ex):
    """Prompt until a valid option number, 'q', or end of input.
    Non-numeric or out-of-range input is rejected with a hint, never a crash."""
    while True:
        try:
            raw = input("> ").strip()
        except EOFError:
            return None
        if raw.lower() == "q":
            return None
        try:
            n = int(raw)
        except ValueError:
            print(f"Please enter a number from 0 to "
                  f"{len(ex['options']) - 1}, or q to stop.")
            continue
        if 0 <= n < len(ex["options"]):
            return n
        print(f"Out of range -- enter 0 to {len(ex['options']) - 1}, "
              f"or q to stop.")


def quiz():
    disk = get_disk()
    bank = load_bank(disk)
    progress = load_progress(disk)
    selected = select_questions(bank, progress)
    print("PLC Study Agent quiz. Type the option number, or q to stop.")
    hint = history_hint(progress, selected)
    if hint:
        print(hint)
    print()
    answers = {}
    for ex in selected:
        print(f"[{ex['topic']}] {ex['question']}")
        for i, opt in enumerate(ex["options"]):
            print(f"  {i}. {opt}")
        n = ask_choice(ex)
        if n is None:
            break
        answers[ex["id"]] = n
        print()
    if not answers:
        print("No answers given.")
        return
    attempt = {"learner": os.environ.get("USER", "learner"), "answers": answers}
    disk.put_object("attempt.json", json.dumps(attempt).encode())
    # Grading runs on Archil: serverless exec with the disk mounted.
    proc = disk.exec("python3 /mnt/archil/grader.py /mnt/archil")
    result = json.loads(proc.stdout.strip().splitlines()[-1])
    print(f"Score: {result['score']} / {result['total']}")
    progress = load_progress(disk)
    last = progress[-1]
    by_id = {e["id"]: e for e in bank}
    for r in last["results"]:
        if not r["correct"]:
            ex = by_id[r["id"]]
            print(f"\nMissed: {ex['topic']} ({r['id']})")
            print(explain_with_llm(ex["question"], ex["options"][r["chosen"]],
                                   ex["options"][r["correct_answer"]],
                                   r["explanation"]))


def review():
    disk = get_disk()
    progress = load_progress(disk)
    if not progress:
        print("No progress recorded yet -- take a quiz first.")
        return
    per_question, per_topic = analyze_history(progress)
    total_q = sum(s["attempts"] for s in per_topic.values())
    total_wrong = sum(s["wrong"] for s in per_topic.values())
    print(f"Review based on {len(progress)} stored session(s) on the disk: "
          f"{total_q} answers, {total_wrong} wrong "
          f"({(total_wrong / total_q * 100 if total_q else 0):.0f}% error rate).\n")

    ranked_topics = sorted(
        ((t, s) for t, s in per_topic.items() if s["attempts"]),
        key=lambda kv: (-_error_rate(kv[1]), -kv[1]["wrong"], kv[0]))
    print("Topics by error rate (weakest first):")
    for topic, s in ranked_topics:
        print(f"  {topic}: {s['wrong']}/{s['attempts']} wrong "
              f"({_error_rate(s) * 100:.0f}%)")

    missed = sorted((qid for qid, s in per_question.items()
                     if s["wrong"] > 0),
                    key=lambda qid: (-per_question[qid]["wrong"],
                                     -per_question[qid]["last_wrong"]))
    if missed:
        print("\nQuestions missed most often:")
        for qid in missed:
            s = per_question[qid]
            print(f"  {qid} ({s['topic']}): missed {s['wrong']} of "
                  f"{s['attempts']} attempts")

    weak = [t for t, s in ranked_topics if s["wrong"] > 0]
    if weak:
        by_topic = {}
        for qid in missed:
            by_topic.setdefault(per_question[qid]["topic"], []).append(qid)
        print("\nSuggested review order:")
        for i, topic in enumerate(weak, 1):
            ids = ", ".join(by_topic.get(topic, []))
            print(f"  {i}. {topic}" + (f" -- redo {ids}" if ids else ""))
        print(f"\nStart with {weak[0]}: it has your highest error rate "
              f"({per_topic[weak[0]]['wrong']} wrong of "
              f"{per_topic[weak[0]]['attempts']} answers).")
    else:
        print("\nNo misses recorded -- nothing to review. "
              "The next quiz will mix the whole bank.")


def progress_cmd():
    disk = get_disk()
    data = load_progress(disk)
    if not data:
        print("No progress recorded yet.")
        return
    for rec in data:
        print(f"{rec['timestamp']}  {rec['learner']}: {rec['score']}/{rec['total']}")


if __name__ == "__main__":
    if _sdk_mode():
        archil.configure(api_key=os.environ["ARCHIL_API_KEY"],
                         region=os.environ.get("ARCHIL_REGION", "aws-us-east-1"))
    cmd = sys.argv[1] if len(sys.argv) > 1 else "quiz"
    commands = {"seed": seed, "quiz": quiz, "review": review,
                "progress": progress_cmd}
    if cmd not in commands:
        print(f"Unknown command: {cmd}. Use one of: {', '.join(commands)}")
        sys.exit(2)
    commands[cmd]()
