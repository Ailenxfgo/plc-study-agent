"""Offline regression tests for PLC Study Agent."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import agent


ROOT = Path(__file__).resolve().parent


class ExerciseTests(unittest.TestCase):
    def test_bank_integrity(self):
        bank = json.loads((ROOT / "exercises.json").read_text(encoding="utf-8"))
        self.assertIsInstance(bank, list)
        self.assertTrue(bank)
        ids = set()
        for index, exercise in enumerate(bank):
            with self.subTest(index=index, exercise_id=exercise.get("id")):
                for field in ("id", "topic", "question", "explanation"):
                    self.assertIsInstance(exercise[field], str, field)
                    self.assertTrue(exercise[field].strip(), field)
                self.assertNotIn(exercise["id"], ids)
                ids.add(exercise["id"])
                self.assertIs(type(exercise["difficulty"]), int)
                self.assertGreater(exercise["difficulty"], 0)
                options = exercise["options"]
                self.assertIsInstance(options, list)
                self.assertGreaterEqual(len(options), 2)
                for option in options:
                    self.assertIsInstance(option, str)
                    self.assertTrue(option.strip())
                answer = exercise["answer"]
                self.assertIs(type(answer), int)
                self.assertGreaterEqual(answer, 0)
                self.assertLess(answer, len(options))


class GraderTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.disk = Path(directory.name)
        bank = [
            {"id": "a", "topic": "Timers", "answer": 0, "explanation": "First"},
            {"id": "b", "topic": "Counters", "answer": 1, "explanation": "Second"},
        ]
        (self.disk / "exercises.json").write_text(json.dumps(bank))

    def grade(self, answers):
        attempt = {"learner": "student", "answers": answers}
        (self.disk / "attempt.json").write_text(json.dumps(attempt))
        output = subprocess.check_output(
            [sys.executable, ROOT / "grader.py", self.disk], text=True
        )
        history = json.loads((self.disk / "progress.json").read_text())
        record = history[-1]
        self.assertEqual(record["learner"], "student")
        self.assertEqual(json.loads(output), {
            "score": record["score"], "total": record["total"]
        })
        return history

    def test_correct_and_incorrect_attempts_append_to_history(self):
        first = self.grade({"a": 0, "b": 1})
        self.assertEqual((first[0]["score"], first[0]["total"]), (2, 2))
        self.assertTrue(all(r["correct"] for r in first[0]["results"]))

        history = self.grade({"a": 1, "b": 0})
        self.assertEqual(history[:-1], first)
        last = history[-1]
        self.assertEqual((last["score"], last["total"]), (0, 2))
        self.assertFalse(any(r["correct"] for r in last["results"]))

    def test_mixed_score_and_feedback(self):
        record = self.grade({"a": 0, "b": 0})[-1]
        self.assertEqual((record["score"], record["total"]), (1, 2))
        self.assertEqual(record["results"], [
            {"id": "a", "topic": "Timers", "chosen": 0, "correct_answer": 0,
             "correct": True, "explanation": "First"},
            {"id": "b", "topic": "Counters", "chosen": 0, "correct_answer": 1,
             "correct": False, "explanation": "Second"},
        ])

    def test_partial_attempt_counts_only_known_submissions(self):
        record = self.grade({"b": 1, "retired": 0})[-1]
        self.assertEqual((record["score"], record["total"]), (1, 1))
        self.assertEqual([r["id"] for r in record["results"]], ["b"])

    def test_empty_attempt(self):
        record = self.grade({})[-1]
        self.assertEqual((record["score"], record["total"]), (0, 0))
        self.assertEqual(record["results"], [])


def session(*results):
    return {"results": list(results)}


class HistoryTests(unittest.TestCase):
    timer = {"id": "timer", "topic": "Timers"}
    counter = {"id": "counter", "topic": "Counters"}
    missed_timer = dict(timer, correct=False)
    missed_counter = dict(counter, correct=False)
    correct_timer = dict(timer, correct=True)

    def test_history_groups_attempts_and_remembers_last_miss(self):
        other = {"id": "other", "topic": "Timers", "correct": False}
        questions, topics = agent.analyze_history([
            session(self.missed_timer), session(self.correct_timer, other)
        ])
        self.assertEqual(questions["timer"], {
            "topic": "Timers", "attempts": 2, "wrong": 1, "last_wrong": 0
        })
        self.assertEqual(topics, {"Timers": {"attempts": 3, "wrong": 2}})
        self.assertEqual(agent._error_rate(topics["Timers"]), 2 / 3)
        self.assertEqual(agent._error_rate(None), 0)
        self.assertEqual(agent._error_rate({"attempts": 0, "wrong": 0}), 0)

    def test_first_quiz_uses_bank_order(self):
        bank = [self.timer, self.counter]
        self.assertEqual(agent.select_questions(bank, [], size=1), [self.timer])
        self.assertIsNone(agent.history_hint([], bank))
        self.assertIsNone(agent.history_hint([session(self.missed_timer)], []))

    def test_frequent_miss_precedes_more_recent_miss(self):
        progress = [session(self.missed_timer), session(self.missed_timer),
                    session(self.missed_counter)]
        selected = agent.select_questions([self.counter, self.timer], progress, size=1)
        self.assertEqual(selected, [self.timer])
        self.assertIn("counter", agent.history_hint(progress, selected))

    def test_hint_follows_recency_tiebreak_after_perfect_session(self):
        progress = [session(self.missed_timer), session(self.missed_counter),
                    session(self.correct_timer)]
        selected = agent.select_questions([self.timer, self.counter], progress)
        self.assertEqual(selected[0], self.counter)
        self.assertIn("counter", agent.history_hint(progress, selected))

    def test_hint_does_not_promise_a_retired_question(self):
        progress = [session(self.missed_counter), session(self.correct_timer)]
        selected = agent.select_questions([self.timer], progress)
        self.assertIsNone(agent.history_hint(progress, selected))

    def test_weak_topics_then_random_fill_without_duplicates(self):
        unseen = {"id": "new", "topic": "Timers"}
        extra = {"id": "extra", "topic": "Counters"}
        other = {"id": "other", "topic": "Safety"}
        bank = [other, self.timer, unseen, self.counter, extra]
        retired = {"id": "retired", "topic": "Timers", "correct": False}
        progress = [session(retired, self.correct_timer, self.missed_counter)]
        selected = agent.select_questions(bank, progress, size=10)
        self.assertEqual(selected, [self.counter, extra, unseen, self.timer, other])
        self.assertIn("counter", agent.history_hint(progress, selected))

    def test_perfect_history_mixes_bank(self):
        bank = [self.timer, self.counter]
        progress = [session(self.correct_timer)]
        selected = agent.select_questions(bank, progress)
        self.assertCountEqual(selected, bank)
        self.assertIn("No misses", agent.history_hint(progress, selected))
