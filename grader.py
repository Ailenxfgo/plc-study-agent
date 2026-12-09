#!/usr/bin/env python3
"""Deterministic grader that runs inside Archil (disk exec or sandbox).
Reads exercises.json and attempt.json from the mounted disk, grades the
attempt, and appends the result to progress.json on the same disk."""
import json, sys, datetime

BASE = sys.argv[1] if len(sys.argv) > 1 else "/mnt/archil"
with open(f"{BASE}/exercises.json") as f:
    exercises = {e["id"]: e for e in json.load(f)}
with open(f"{BASE}/attempt.json") as f:
    attempt = json.load(f)

results, score = [], 0
for ex_id, chosen in attempt["answers"].items():
    ex = exercises[ex_id]
    correct = chosen == ex["answer"]
    score += 1 if correct else 0
    results.append({"id": ex_id, "topic": ex["topic"], "chosen": chosen,
                    "correct_answer": ex["answer"], "correct": correct,
                    "explanation": ex["explanation"]})

record = {"timestamp": datetime.datetime.utcnow().isoformat() + "Z",
          "learner": attempt.get("learner", "anonymous"),
          "score": score, "total": len(attempt["answers"]), "results": results}
try:
    with open(f"{BASE}/progress.json") as f:
        progress = json.load(f)
except FileNotFoundError:
    progress = []
progress.append(record)
with open(f"{BASE}/progress.json", "w") as f:
    json.dump(progress, f, indent=2, ensure_ascii=False)
print(json.dumps({"score": score, "total": record["total"]}))
