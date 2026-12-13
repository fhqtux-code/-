import unittest
import logic
"""Run: python -m unittest. Evon's output is simulated; no API calls."""
import tempfile, unittest
from pathlib import Path
import database, logic
from escalation import check

FULL = dict(zip(logic.FIELDS, ["गेहूं", "1 नवंबर", "कल्ले", "धब्बे", "5 एकड़", "3 हफ्ते"]))


def run(text, updates=None, state=None, lang="hi-IN", signs=()):
    return logic.apply_turn(state or logic.new_state(), text, lang, {"updates": updates or {}, "signs": list(signs)})


class Tests(unittest.TestCase):
    def test_languages_quantities_missing(self):
        for text, lang, area in [("गेहूं में धब्बे", "hi-IN", "5 एकड़"), ("spots on wheat", "en-IN", "5 acres"), ("do acre, teen hafte se", "hi-IN", "2 एकड़")]:
            s, reply = run(text, {"area_affected": area}, lang=lang)
            self.assertEqual(s["report"], {"area_affected": area})
            self.assertEqual(s["current_field"], "crop")
            self.assertTrue(reply)


    def test_unknown_answer_skips_field_and_moves_forward(self):
        s = logic.new_state()
        s["current_field"] = "crop"
        s, reply = run("I don't know", state=s, lang="en-IN")
        self.assertEqual(s["report"]["crop"], "Not known")
        self.assertIn("sowing_date", s["current_field"])
        self.assertIn("When was this crop sown?", reply)
        s, reply = run("not sure", state=s, lang="en-IN")
        self.assertEqual(s["report"]["sowing_date"], "Not known")
        self.assertIn("growth_stage", s["current_field"])
        self.assertEqual(len(s["skipped_fields"]), 2)

    def test_hindi_unknown_is_not_repeated(self):
        s = logic.new_state()
        s["report"]["crop"] = "गेहूँ"
        s["current_field"] = "sowing_date"
        s, reply = run("मुझे नहीं पता", state=s)
        self.assertEqual(s["report"]["sowing_date"], "पता नहीं")
        self.assertEqual(s["current_field"], "growth_stage")
        self.assertIn("किस अवस्था", reply)

    def test_unknown_does_not_accept_model_guess(self):
        s = logic.new_state()
        s["current_field"] = "crop"
        s, _ = logic.apply_turn(s, "I don't know", "en-IN", {"updates": {"crop": "Wheat"}})
        self.assertEqual(s["report"]["crop"], "Not known")

    def test_correction_and_confirmation(self):
        s, _ = run("x", FULL)
        self.assertFalse(s["confirmed"])
        s, reply = run("नहीं, दो एकड़", {"area_affected": "2 एकड़"}, s)
        self.assertIn("2 एकड़", reply)
        s, _ = run("हाँ सही है", state=s)
        self.assertTrue(s["confirmed"])
        logic.set_field(s, "crop", "धान")
        self.assertFalse(s["confirmed"])

    def test_escalation(self):
        for text, want in [("पूरे खेत में पीलापन है", ["whole_plot_yellowing"]), ("कुछ पौधों में पीलापन है", []),
                           ("पत्ते पीले नहीं हैं", []), ("रातों रात पूरी फसल मुरझा गई", ["sudden_wilting"]),
                           ("खेत में टिड्डियों का झुंड है", ["pest_swarm"])]:
            self.assertEqual(check(text), want, text)

    def test_model_alone_cannot_escalate(self):
        s, _ = run("कुछ गड़बड़ है", signs=["pest_swarm"])
        self.assertEqual((s["signs"], s["pending"]), ([], "pest_swarm"))
        s, _ = run("हाँ", state=s)
        self.assertEqual(s["signs"], ["pest_swarm"])

    def test_sessions_isolated(self):
        database.DB = Path(tempfile.mkdtemp()) / "t.db"
        database.save("a", run("x", FULL)[0])
        database.save("b", logic.new_state())
        self.assertEqual(database.load("b")["report"], {})




class PortalTests(unittest.TestCase):
    def test_timeline_refs_and_pdf(self):
        import copy, pdf
        database.DB = Path(tempfile.mkdtemp()) / "t.db"
        self.assertEqual([database.next_ref(), database.next_ref()], ["KV-00001", "KV-00002"])
        old = logic.new_state()
        new, reply = run("field", FULL, copy.deepcopy(old))
        new = logic.record(old, new, "field", reply)
        self.assertEqual(logic.status(new), "draft")
        new.update(ref="KV-00001", confirmed=True)
        self.assertEqual(logic.status(new), "submitted")
        self.assertEqual(len(new["history"]), 6)
        self.assertTrue(pdf.build(new).startswith(b"%PDF"))


class ConversationUnderstandingTests(unittest.TestCase):
    def test_evons_specific_clarification_is_used_once(self):
        s = logic.new_state()
        s["current_field"] = "symptom"
        s["question"] = logic.QUESTIONS["en-IN"]["symptom"]
        n, reply = logic.apply_turn(s, "It's kind of strange", "en-IN",
            {"updates": {}, "clarification": "What exactly looks different: leaf colour, spots, wilting or insects?", "intent": "clarification"})
        self.assertIn("What exactly looks different", reply)
        self.assertEqual(n["current_field"], "symptom")

    def test_known_fact_is_not_overwritten_by_unknown(self):
        s = logic.new_state()
        s["current_field"] = "sowing_date"
        n, _ = logic.apply_turn(s, "Likely January", "en-IN",
            {"updates": {}, "clarification": "", "intent": "answer"})
        self.assertEqual(n["report"]["sowing_date"], "Around January (approx.)")

    def test_multiple_facts_extracted_by_evons_updates(self):
        s = logic.new_state()
        s["current_field"] = "crop"
        n, _ = logic.apply_turn(s, "Mustard was sown in November", "en-IN",
            {"updates": {"crop": "Mustard", "sowing_date": "November"}, "intent": "answer"})
        self.assertEqual(n["report"]["crop"], "Mustard")
        self.assertEqual(n["report"]["sowing_date"], "November")


class OutbreakClusterTests(unittest.TestCase):
    def test_cluster_requires_two_submitted_reports_and_location(self):
        import tempfile, database, logic, main
        from pathlib import Path
        database.DB = Path(tempfile.mkdtemp()) / "outbreak.db"
        base = logic.new_state()
        base["report"] = dict(zip(logic.FIELDS, ["Wheat", "November", "Growth", "Yellow leaves", "2 acres", "5 days"]))
        base["confirmed"] = True
        base["location"] = "Rampura, Jhalawar"
        base["ref"] = "KV-00001"
        base["submitted_at"] = logic.now()
        database.save("a", base)
        self.assertEqual(main.outbreaks()["clusters"], [])
        second = dict(base)
        second["ref"] = "KV-00002"
        database.save("b", second)
        result = main.outbreaks()
        self.assertEqual(len(result["clusters"]), 1)
        self.assertEqual(result["clusters"][0]["level"], "WATCH")
        self.assertTrue(result["clusters"][0]["provisional"])
