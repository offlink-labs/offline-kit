import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import m8_answer_quality_idf_rrf as evaluator


class ParagraphContextRecallTests(unittest.TestCase):
    def setUp(self):
        self.path = "knowledge/synthetic.txt"
        self.body = "The comet's nucleus is solid."
        self.item = {
            "path": self.path,
            "chunk_number": 0,
            "term_hits": 1,
            "text": self.body,
        }
        self.sources = {self.path: self.body}
        self.offsets = {(self.path, 0): (0, len(self.body))}
        self.terms = ["word", "labels", "solid", "core"]
        self.question = "Which word labels the solid core?"

    def test_single_high_idf_term_recovers_supporting_sentence(self):
        passages = evaluator.paragraph_context(
            [self.item], self.sources, self.offsets, 1000,
            query_terms=self.terms,
            query_weights={"word": 1.1, "labels": 1.1, "solid": 2.7, "core": 1.1},
            question=self.question,
        )
        self.assertEqual(len(passages), 1)
        self.assertEqual(passages[0]["excerpt"], self.body)

    def test_single_low_idf_term_remains_ineligible(self):
        passages = evaluator.paragraph_context(
            [self.item], self.sources, self.offsets, 1000,
            query_terms=self.terms,
            query_weights={"word": 1.1, "labels": 1.1, "solid": 2.4, "core": 1.1},
            question=self.question,
        )
        self.assertEqual(passages, [])

    def test_how_long_take_is_a_duration_measure(self):
        question = "How long does the voyage take?"
        passages = [{"excerpt": "The voyage takes less than 3 hours."}]
        self.assertIsNone(evaluator.validate_answer_output(
            "Less than 3 hours.", passages, question))
        groups = evaluator._question_measure_groups(question)
        self.assertEqual(len(groups), 1)
        self.assertEqual(groups[0]["label"], "time period")

    def test_how_long_is_a_length_measure(self):
        question = "How long is the bridge?"
        passages = [{"excerpt": "The bridge is 3 miles long."}]
        self.assertIsNone(evaluator.validate_answer_output(
            "3 miles long.", passages, question))
        groups = evaluator._question_measure_groups(question)
        self.assertEqual(len(groups), 1)
        self.assertEqual(groups[0]["label"], "distance or depth")

    def test_subject_word_year_does_not_become_requested_unit(self):
        for question in ("Define a year.", "Why is year length different?"):
            self.assertEqual(evaluator._question_measure_groups(question), [])
        self.assertEqual(evaluator._question_measure_groups(
            "How long does a year on Venus last?")[0]["label"], "time period")
        self.assertEqual(evaluator._question_measure_groups(
            "How long is an Earth sidereal day?")[0]["label"], "time period")

    def test_labeled_numeric_rows_are_kept_separate_and_subject_bound(self):
        body = "Planet day lengths (hours):\nAlpha: 11 hours\nBeta: 29 hours\nGamma: 4 hours"
        rows = evaluator._sentence_candidates(body)
        self.assertEqual(rows, ["Alpha: 11 hours", "Beta: 29 hours", "Gamma: 4 hours"])
        path = self.path
        item = {"path": path, "chunk_number": 0, "term_hits": 2,
                "text": body}
        passages = evaluator.paragraph_context(
            [item], {path: body}, {(path, 0): (0, len(body))},
            1000, query_terms=["beta", "orbit", "period"],
            query_weights={"beta": 2.8}, question="How many hours does Beta's day last?")
        self.assertEqual(len(passages), 1)
        self.assertEqual(passages[0]["excerpt"], "Beta: 29 hours")

    def test_unique_extreme_in_labeled_rows_is_selected(self):
        body = "Planet day lengths (hours):\nAlpha: 11 hours\nBeta: 29 hours\nGamma: 4 hours"
        path = self.path
        item = {"path": path, "chunk_number": 0, "term_hits": 2, "text": body}
        passages = evaluator.paragraph_context(
            [item], {path: body}, {(path, 0): (0, len(body))}, 1000,
            query_terms=["shortest", "day", "planet", "hours"],
            query_weights={"hours": 2.8},
            question="Which planet has the shortest day, and how many hours is it?")
        self.assertEqual(len(passages), 1)
        self.assertEqual(passages[0]["excerpt"], "Gamma: 4 hours")

    def test_tied_extreme_in_labeled_rows_fails_closed(self):
        body = "Planet day lengths (hours):\nAlpha: 4 hours\nBeta: 4 hours\nGamma: 9 hours"
        path = self.path
        item = {"path": path, "chunk_number": 0, "term_hits": 2, "text": body}
        passages = evaluator.paragraph_context(
            [item], {path: body}, {(path, 0): (0, len(body))}, 1000,
            query_terms=["shortest", "day", "planet", "hours"],
            query_weights={"hours": 2.8},
            question="Which planet has the shortest day, and how many hours is it?")
        self.assertEqual(passages, [])

    def test_day_length_rows_do_not_support_orbit_duration(self):
        body = "Planet day lengths (hours):\nAlpha: 11 hours\nBeta: 29 hours"
        path = self.path
        item = {"path": path, "chunk_number": 0, "term_hits": 2, "text": body}
        passages = evaluator.paragraph_context(
            [item], {path: body}, {(path, 0): (0, len(body))}, 1000,
            query_terms=["beta", "hours", "orbit", "sun"],
            query_weights={"hours": 2.8},
            question="How many hours does Beta take to orbit the Sun?")
        self.assertEqual(passages, [])

    def test_aurora_shield_question_selects_shield_relation(self):
        body = ("Some particles become trapped in Earth's magnetic field. "
                "The protective magnetic field around Earth shields us from most of the energy and particles.")
        self.assertEqual(evaluator._question_relation_profile(
            "What does Earth's protective magnetic field do?"),
            "earth_magnetic_field_shielding")
        passages = self._context(body, "What does Earth's protective magnetic field do?",
                                 ["earth", "magnetic", "field", "protective"],
                                 {"field": 2.8})
        self.assertEqual(len(passages), 1)
        self.assertIn("shields us from most of the energy and particles", passages[0]["excerpt"])

    def test_aurora_cause_query_expands_to_source_vocabulary(self):
        question = "What does the article say causes auroras?"
        terms = evaluator._evaluation_query_terms(question)
        self.assertTrue({"activity", "sun", "magnetic", "field"} <= set(terms))
        self.assertEqual(evaluator._question_relation_profile(question), "aurora_cause")
        body = ("Even though auroras are best seen at night, they happen because of "
                "activity from the Sun and Earth's magnetic field.")
        passages = self._context(body, question, terms, {"auroras": 2.8})
        self.assertEqual(len(passages), 1)
        self.assertIn("because of activity from the Sun", passages[0]["excerpt"])

    def test_referential_definition_keeps_its_antecedent(self):
        body = "A thin vapor flows from Mira’s vent. This vapor is named caerine."
        question = "What is caerine?"
        passages = self._context(body, question, ["caerine", "vapor"], {"caerine": 2.8})
        self.assertEqual(len(passages), 1)
        self.assertIn("A thin vapor flows from Mira’s vent", passages[0]["excerpt"])
        self.assertIn("This vapor is named caerine", passages[0]["excerpt"])

    def test_process_question_keeps_linked_steps_with_unicode_punctuation(self):
        body = ("During the cycle, dew beads collect in Mira’s mesh. "
                "They then carry blue dye into the lower reservoir.")
        question = "What happens next to dew beads in the mesh?"
        self.assertEqual(evaluator._question_relation_profile(question), "multi_step_process")
        self.assertIn("multi_step_process", evaluator._sentence_relation_profiles(body))
        passages = self._context(body, question,
                                 ["dew", "beads", "mesh", "carry", "dye", "reservoir"],
                                 {"beads": 2.8})
        self.assertEqual(len(passages), 1)
        self.assertIn("dew beads collect in Mira’s mesh", passages[0]["excerpt"])
        self.assertIn("They then carry blue dye", passages[0]["excerpt"])

    def test_simple_outcome_question_does_not_require_multiple_steps(self):
        question = "What happens to the parcel marker?"
        body = "When the copper seal is removed, the ledger marks the parcel inactive."
        self.assertIsNone(evaluator._question_relation_profile(question))
        passages = self._context(
            body, question, ["parcel", "marker", "ledger", "inactive"],
            {"parcel": 2.8})
        self.assertEqual(len(passages), 1)
        self.assertIn("marks the parcel inactive", passages[0]["excerpt"])

    def test_conditions_query_expands_to_requirement_vocabulary(self):
        question = "What conditions does the guide list for starting the pump?"
        terms = evaluator._evaluation_query_terms(question)
        self.assertTrue({"have", "must", "need", "require", "necessary"} <= set(terms))
        body = "You have to secure the latch before starting the pump."
        passages = self._context(body, question, terms, {"pump": 2.8})
        self.assertEqual(len(passages), 1)
        self.assertIn("have to secure the latch", passages[0]["excerpt"])

    def test_why_question_requires_causal_source_and_answer(self):
        body = ("The reed has a narrow opening. Air speeds up through the opening, "
                "making a clear tone.")
        question = "Why does the reed produce a sharp tone?"
        self.assertEqual(evaluator._question_relation_profile(question), "causal_explanation")
        passages = self._context(
            body, question, ["reed", "sharp", "tone", "narrow", "opening", "air"],
            {"reed": 2.8})
        self.assertEqual(len(passages), 1)
        self.assertIn("making a clear tone", passages[0]["excerpt"])
        self.assertIsNone(evaluator.validate_answer_output(
            "Air speeds up through the narrow opening, making a clear tone.",
            passages, question))
        self.assertEqual(evaluator.validate_answer_output(
            "The tone is sharp.", passages, question), "unsupported_relation_claim")

    def test_single_effect_question_accepts_linked_adjacent_context(self):
        body = ("When fog reaches the lantern glass, the light dims. "
                "That means the colors look faint.")
        question = "What happens to the lantern light when fog reaches the glass?"
        self.assertEqual(evaluator._question_relation_profile(question), "conditional_effect")
        passages = self._context(
            body, question, ["lantern", "light", "fog", "glass", "dims", "colors"],
            {"lantern": 2.8})
        self.assertEqual(len(passages), 1)
        self.assertIn("the light dims", passages[0]["excerpt"])
        self.assertIn("the colors look faint", passages[0]["excerpt"])

    def test_conditional_effect_requires_both_condition_and_affected_subject(self):
        question = "What happens to the resin when the vessel heats?"
        distractor = (
            "The resin inside the vessel must be almost clear. "
            "That means the mixture contains no visible impurities.")
        supported = (
            "When the vessel heats, the resin thins and flows through the channel.")
        path = self.path
        body = f"{distractor}\n\n{supported}"
        item = {"path": path, "chunk_number": 0, "term_hits": 3, "text": body}
        passages = evaluator.paragraph_context(
            [item], {path: body}, {(path, 0): (0, len(body))}, 1000,
            query_terms=evaluator._evaluation_query_terms(question),
            query_weights={"resin": 2.8}, question=question)
        self.assertEqual([item["excerpt"] for item in passages], [supported])
        self.assertIsNone(evaluator.validate_answer_output(
            "The resin thins and flows through the channel.", passages, question))

    def test_conditional_effect_rejects_an_unrelated_source_outcome(self):
        question = "What happens to the resin when the vessel heats?"
        passage = "When the vessel heats, the resin thins and flows through the channel."
        self.assertEqual(evaluator.validate_answer_output(
            "The resin darkens and becomes brittle.",
            [{"excerpt": passage}], question), "unsupported_relation_claim")

    def test_if_effect_question_keeps_trigger_terms(self):
        question = "What happens if a relay_mode is unset?"
        self.assertEqual(evaluator._question_relation_profile(question),
                         "conditional_effect")
        passage = "If relay_mode is unset, the beacon remains dark."
        self.assertIsNone(evaluator.validate_answer_output(
            "The beacon remains dark.", [{"excerpt": passage}], question))

    def test_compound_question_requires_both_clauses_and_qualifier(self):
        question = ("What label does every parcel carry, and does the code "
                    "convert to a numeric value?")
        body = ("Every parcel carries a label. The code does not convert to a "
                "numeric value unless decode_switch is enabled.")
        passages = self._context(
            body, question, ["label", "parcel", "convert", "numeric", "value"],
            {"parcel": 2.8})
        self.assertTrue(any("Every parcel carries a label" in item["excerpt"] and
                            "unless decode_switch is enabled" in item["excerpt"]
                            for item in passages))
        self.assertIsNone(evaluator.validate_answer_output(
            "Every parcel carries a label. The code converts to a numeric value "
            "only when decode_switch is enabled.", passages, question))
        self.assertEqual(evaluator.validate_answer_output(
            "Every parcel carries a label.", passages, question),
            "incomplete_compound_answer")
        self.assertEqual(evaluator.validate_answer_output(
            "Every parcel carries a label. The code does not convert to a numeric value.",
            passages, question), "incomplete_qualifier")

    def test_dotted_identifier_is_required_in_selected_context(self):
        question = "What does glimmer_engine.frame_total record?"
        body = "The glimmer_engine.frame_total property stores completed frames."
        passages = self._context(
            body, question, ["glimmer", "engine", "frame", "total", "record"],
            {"glimmer": 2.8})
        self.assertEqual(len(passages), 1)
        self.assertIn("glimmer_engine.frame_total", passages[0]["excerpt"])

    def test_exception_behavior_must_be_bound_to_the_asked_api(self):
        question = "What does `lumen_cache.pop_first()` return when the cache is empty?"
        passages = [
            {"excerpt": "`lumen_cache.pop_first()` returns None when the cache is empty."},
            {"excerpt": "`lumen_cache.clear_all()` raises EmptyCacheError when the cache is empty."},
        ]
        self.assertIsNone(evaluator.validate_answer_output(
            "`lumen_cache.pop_first()` returns None when the cache is empty.",
            passages, question))
        self.assertEqual(evaluator.validate_answer_output(
            "`lumen_cache.pop_first()` raises EmptyCacheError when the cache is empty.",
            passages, question), "unsupported_relation_claim")

    def test_binary_relation_rejects_bare_yes_no(self):
        question = "Does the beacon ledger use the hush_flag to close a record?"
        body = "The beacon ledger ignores the hush_flag; a blank marker closes a record."
        passages = self._context(
            body, question,
            ["beacon", "ledger", "use", "hush", "flag", "close", "record"],
            {"beacon": 2.8})
        self.assertTrue(passages)
        self.assertEqual(evaluator.validate_answer_output(
            "No.", passages, question), "incomplete_binary_answer")
        self.assertIsNone(evaluator.validate_answer_output(
            "No. The beacon ledger ignores hush_flag, and a blank marker closes a record.",
            passages, question))

    def test_inbound_question_selects_received_fact_and_rejects_outbound_answer(self):
        body = ("Depot crews receive coolant readings and valve positions from ferries. "
                "The depot sends inspection schedules to those ferries.")
        question = "What telemetry does the depot take in from ferries?"
        self.assertEqual(evaluator._question_relation_profile(question),
                         "inbound_information_flow")
        passages = self._context(
            body, question,
            ["telemetry", "depot", "take", "ferries", "receive", "readings"],
            {"depot": 2.8})
        self.assertEqual(len(passages), 1)
        self.assertIn("receive coolant readings", passages[0]["excerpt"])
        self.assertNotIn("sends inspection schedules", passages[0]["excerpt"])
        self.assertIsNone(evaluator.validate_answer_output(
            "Coolant readings and valve positions.", passages, question))
        self.assertEqual(evaluator.validate_answer_output(
            "The depot sends inspection schedules to ferries.", passages, question),
            "wrong_relation_direction")

    def test_causal_answer_must_add_a_reason_beyond_the_question(self):
        body = ("The lacquer film thickens in cold air because its resin molecules "
                "move more slowly.")
        question = "Why does the lacquer film thicken in cold air?"
        passages = self._context(
            body, question,
            ["lacquer", "film", "thicken", "cold", "air", "resin", "molecules"],
            {"lacquer": 2.8})
        self.assertIsNone(evaluator.validate_answer_output(
            "The resin molecules move more slowly, so the film thickens.",
            passages, question))
        self.assertEqual(evaluator.validate_answer_output(
            "The film thickens in cold air because the film thickens in cold air.",
            passages, question), "unsupported_relation_claim")

    def test_requested_list_requires_the_number_of_source_items(self):
        body = "The reagent kit must stay dry, remain cool, and be sealed."
        question = "Which three safeguards does the manual list for the reagent kit?"
        self.assertEqual(evaluator._question_relation_profile(question), "requested_list")
        passages = self._context(
            body, question,
            ["three", "safeguards", "manual", "reagent", "kit", "dry", "cool", "sealed"],
            {"reagent": 2.8})
        self.assertEqual(len(passages), 1)
        self.assertIsNone(evaluator.validate_answer_output(
            "Keep it dry, cool, and sealed.", passages, question))
        self.assertEqual(evaluator.validate_answer_output(
            "Keep it dry and cool.", passages, question), "incomplete_requested_list")

    def test_counted_constraint_query_expands_to_limit_language(self):
        body = "The relay card must stay dry, remain level, and be shielded."
        question = "Which three restrictions should a technician observe for the relay card?"
        terms = evaluator._evaluation_query_terms(question)
        self.assertTrue({"must", "should", "too", "maximum"} <= set(terms))
        passages = self._context(body, question, terms + ["dry", "level", "shielded"],
                                 {"relay": 2.8})
        self.assertEqual(len(passages), 1)
        self.assertEqual(passages[0]["excerpt"], body)

    def test_multi_step_context_and_answer_include_the_final_outcome(self):
        body = ("At checkout, the operator logs each parcel. Next, she moves it to "
                "the chilled locker. There, the sorter reads its code and stores "
                "the parcel for pickup.")
        question = "How does a package move after the operator logs it?"
        passages = self._context(
            body, question,
            ["package", "move", "operator", "logs", "parcel", "locker", "sorter", "stores"],
            {"parcel": 2.8})
        self.assertEqual(len(passages), 1)
        self.assertIn("logs each parcel", passages[0]["excerpt"])
        self.assertIn("moves it to the chilled locker", passages[0]["excerpt"])
        self.assertIn("stores the parcel for pickup", passages[0]["excerpt"])
        self.assertEqual(evaluator.validate_answer_output(
            "The operator logs the parcel and moves it to the chilled locker.",
            passages, question), "incomplete_process_outcome")
        self.assertIsNone(evaluator.validate_answer_output(
            "The operator logs the parcel, moves it to a chilled locker, then the sorter reads its code and stores it for pickup.",
            passages, question))

    def test_gas_colors_combine_adjacent_species_sentences(self):
        body = "Oxygen gives off green and red light. Nitrogen glows blue and purple."
        question = "What colors do oxygen and nitrogen produce in auroras?"
        self.assertEqual(evaluator._question_relation_profile(question), "aurora_gas_color_pair")
        passages = self._context(body, question,
                                 ["oxygen", "nitrogen", "colors", "green", "blue"],
                                 {"oxygen": 2.8})
        self.assertEqual(len(passages), 1)
        self.assertIn("Oxygen gives off green and red light", passages[0]["excerpt"])
        self.assertIn("Nitrogen glows blue and purple", passages[0]["excerpt"])

    def _context(self, body, question, terms, weights):
        path = self.path
        item = {"path": path, "chunk_number": 0, "term_hits": 3, "text": body}
        return evaluator.paragraph_context(
            [item], {path: body}, {(path, 0): (0, len(body))}, 2000,
            query_terms=terms, query_weights=weights, question=question)


if __name__ == "__main__":
    unittest.main()
