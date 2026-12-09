#!/usr/bin/env python3
"""PLC Study Agent: an agent that does real work for PLC students.

The agent keeps its exercise bank and every learner's progress on an
Archil disk, and it grades attempts by running a deterministic grader
with Archil serverless execution against that disk. An LLM (Groq) is
used only to phrase explanations; grading itself never depends on it.

Usage:
  export ARCHIL_API_KEY=...        # from the Archil console
  export ARCHIL_REGION=aws-us-east-1
  export GROQ_API_KEY=...          # optional, for LLM explanations
  python3 agent.py seed            # create the disk and upload the bank
  python3 agent.py quiz            # take a quiz in the terminal
  python3 agent.py progress        # show stored progress from the disk
"""
import json, os, sys

import archil

DISK_NAME = "plc-tutor"
HERE = os.path.dirname(os.path.abspath(__file__))


def get_disk():
    for d in archil.list_disks():
        if getattr(d, "name", None) == DISK_NAME:
            return archil.get_disk(d.id)
    return archil.create_disk(name=DISK_NAME).disk


def seed():
    disk = get_disk()
    with open(os.path.join(HERE, "exercises.json"), "rb") as f:
        disk.put_object("exercises.json", f.read())
    with open(os.path.join(HERE, "grader.py"), "rb") as f:
        disk.put_object("grader.py", f.read())
    print(f"Seeded disk {disk.id} with exercises.json and grader.py")


def load_bank(disk):
    return json.loads(disk.get_object("exercises.json").decode())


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


def quiz():
    disk = get_disk()
    bank = load_bank(disk)
    answers = {}
    print("PLC Study Agent quiz. Type the option number, or q to stop.\n")
    for ex in bank:
        print(f"[{ex['topic']}] {ex['question']}")
        for i, opt in enumerate(ex["options"]):
            print(f"  {i}. {opt}")
        raw = input("> ").strip()
        if raw.lower() == "q":
            break
        answers[ex["id"]] = int(raw)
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
    progress = json.loads(disk.get_object("progress.json").decode())
    last = progress[-1]
    by_id = {e["id"]: e for e in bank}
    for r in last["results"]:
        if not r["correct"]:
            ex = by_id[r["id"]]
            print(f"\nMissed: {ex['topic']}")
            print(explain_with_llm(ex["question"], ex["options"][r["chosen"]],
                                   ex["options"][r["correct_answer"]],
                                   r["explanation"]))


def progress():
    disk = get_disk()
    try:
        data = json.loads(disk.get_object("progress.json").decode())
    except Exception:
        print("No progress recorded yet.")
        return
    for rec in data:
        print(f"{rec['timestamp']}  {rec['learner']}: {rec['score']}/{rec['total']}")


if __name__ == "__main__":
    archil.configure(api_key=os.environ["ARCHIL_API_KEY"],
                     region=os.environ.get("ARCHIL_REGION", "aws-us-east-1"))
    cmd = sys.argv[1] if len(sys.argv) > 1 else "quiz"
    {"seed": seed, "quiz": quiz, "progress": progress}[cmd]()
