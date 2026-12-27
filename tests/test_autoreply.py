import copy
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import autoreply  # noqa: E402


def load(rel):
    with open(os.path.join(ROOT, rel), encoding="utf-8") as fh:
        return json.load(fh)


B = load("config/business.json")
C = load("config/classifier.json")
T = load("config/templates.json")
INBOX = load("samples/inbox.json")


def run_checker(root):
    p = subprocess.run([sys.executable, os.path.join(ROOT, "check_invariants.py"), "--root", root],
                       capture_output=True, text=True)
    return p.returncode, p.stdout


class ClassifierTests(unittest.TestCase):
    def test_priority_complaint_beats_positive(self):
        self.assertEqual(autoreply.classify("Delicious but the service was terrible", C), "complaint")

    def test_priority_dietary_beats_question(self):
        self.assertEqual(autoreply.classify("Do you have gluten free bread?", C), "dietary")

    def test_unknown_is_none(self):
        self.assertEqual(autoreply.classify("ok", C), "none")

    def test_case_insensitive(self):
        self.assertEqual(autoreply.classify("AMAZING DINNER", C), "positive")

    def test_positive(self):
        self.assertEqual(autoreply.classify("Loved the brunch", C), "positive")


class SimulatorTests(unittest.TestCase):
    def test_draft_sends_nothing(self):
        out = autoreply.run(INBOX, B, C, T, "draft")
        self.assertTrue(all(d["replies_sent"] == 0 and d["reply_text"] is None for d in out["decisions"]))

    def test_published_sends_at_most_once(self):
        out = autoreply.run(INBOX, B, C, T, "published")
        self.assertTrue(all(d["replies_sent"] <= 1 for d in out["decisions"]))
        self.assertEqual(sum(d["replies_sent"] for d in out["decisions"]), 10)

    def test_own_page_comment_skipped(self):
        out = autoreply.run(INBOX, B, C, T, "published")
        own = [d for d in out["decisions"] if d["author"] == "samplebistro.example"]
        self.assertEqual(len(own), 1)
        self.assertEqual(own[0]["state"], "skipped")
        self.assertEqual(own[0]["replies_sent"], 0)

    def test_own_page_detected_with_at_sign_and_case(self):
        self.assertTrue(autoreply.is_own("@SampleBistro.Example", B))
        self.assertFalse(autoreply.is_own("sample_guest_01", B))

    def test_duplicate_delivery_skipped(self):
        out = autoreply.run(INBOX, B, C, T, "published")
        dup = [d for d in out["decisions"] if d["skip_reason"] == "already handled (duplicate delivery)"]
        self.assertEqual(len(dup), 1)
        self.assertEqual(dup[0]["replies_sent"], 0)

    def test_second_level_comment_skipped(self):
        out = autoreply.run(INBOX, B, C, T, "published")
        lvl = [d for d in out["decisions"] if d["id"] == "s09"]
        self.assertEqual(lvl[0]["state"], "skipped")

    def test_every_escalation_has_task(self):
        out = autoreply.run(INBOX, B, C, T, "draft")
        esc = [d for d in out["decisions"] if d["state"] == "escalated"]
        self.assertTrue(esc)
        self.assertTrue(all(d["human_task"] and d["task"] and d["assignees"] for d in esc))

    def test_complaint_never_gets_positive_template(self):
        out = autoreply.run(INBOX, B, C, T, "published")
        positive = {t["key"] for g in ("comment_positive", "dm_positive") for t in T[g]}
        for d in out["decisions"]:
            if d["class"] in autoreply.ESCALATE:
                self.assertNotIn(d["planned_reply_key"], positive)

    def test_comment_and_dm_use_their_channel_templates(self):
        out = autoreply.run(INBOX, B, C, T, "published")
        for d in out["decisions"]:
            if d["planned_reply_key"]:
                self.assertEqual(" C" in d["planned_reply_key"], d["kind"] == "comment")

    def test_deterministic(self):
        a = autoreply.run(INBOX, B, C, T, "published")
        b = autoreply.run(copy.deepcopy(INBOX), B, C, T, "published")
        self.assertEqual(a, b)

    def test_invalid_mode_rejected(self):
        with self.assertRaises(ValueError):
            autoreply.run(INBOX, B, C, T, "live")

    def test_recorded_outputs_match(self):
        for mode in ("draft", "published"):
            self.assertEqual(autoreply.run(INBOX, B, C, T, mode)["decisions"],
                             load(f"samples/decisions_{mode}.json")["decisions"])


class CheckerTests(unittest.TestCase):
    def test_checker_passes_on_project(self):
        code, out = run_checker(ROOT)
        self.assertEqual(code, 0, out)
        self.assertIn("FAIL 0", out)

    def _mutated(self, edit):
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp)
        dst = os.path.join(tmp, "copy")
        shutil.copytree(ROOT, dst, ignore=shutil.ignore_patterns("__pycache__"))
        edit(dst)
        return run_checker(dst)

    @staticmethod
    def _edit_json(root, rel, fn):
        path = os.path.join(root, rel)
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
        fn(data)
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(data, fh, indent=2)

    def test_mutation_price_in_template_fails(self):
        def edit(dst):
            self._edit_json(dst, "config/templates.json",
                            lambda t: t["comment_positive"][0].update(text="Thanks! Lunch is $9 today."))
        code, out = self._mutated(edit)
        self.assertEqual(code, 1)
        self.assertIn("FAIL no-price:SB AR C1", out)

    def test_mutation_complaint_routed_to_thanks_fails(self):
        def edit(dst):
            self._edit_json(dst, "config/classifier.json",
                            lambda c: c["route"]["complaint"].update(comment="comment_positive", human=False))
        code, out = self._mutated(edit)
        self.assertEqual(code, 1)
        self.assertIn("FAIL never-thanks-on:complaint", out)
        self.assertIn("FAIL escalates-to-human:complaint", out)

    def test_mutation_draft_send_fails(self):
        def edit(dst):
            def f(d):
                d["decisions"][0]["replies_sent"] = 1
                d["decisions"][0]["reply_text"] = d["decisions"][0]["planned_reply_text"]
            self._edit_json(dst, "samples/decisions_draft.json", f)
        code, out = self._mutated(edit)
        self.assertEqual(code, 1)
        self.assertIn("draft-silent:draft:0:s01", out)

    def test_mutation_changed_workflow_fails(self):
        def edit(dst):
            self._edit_json(dst, "samples/snapshots/workflows_after.json",
                            lambda w: w["workflows"][0].update(status="published", version=4))
        code, out = self._mutated(edit)
        self.assertEqual(code, 1)
        self.assertIn("FAIL existing-workflows-unchanged", out)

    def test_mutation_real_location_id_fails(self):
        def edit(dst):
            self._edit_json(dst, "config/business.json", lambda b: b.update(location_id="abc123"))
        code, out = self._mutated(edit)
        self.assertEqual(code, 1)
        self.assertIn("FAIL location-id-is-placeholder", out)


if __name__ == "__main__":
    unittest.main()
