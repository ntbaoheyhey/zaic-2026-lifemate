"""Optional source and explicit destination language must survive rendering."""

import copy
import importlib
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch


class TranslationLanguageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        root = Path(__file__).resolve().parents[1]
        bank_dir = root / "work/c-synth/c34-banks"
        if not bank_dir.exists():
            raise unittest.SkipTest("C translation-language banks absent")
        cls.scenarios = importlib.import_module("c_synth_scenarios")
        cls.banks = cls.scenarios.banks_at(bank_dir)
        importlib.import_module("c_synth_intake")
        cls.runtime = importlib.import_module("synthlib")
        cls.validator = importlib.import_module("validate_synth")
        cls.module = importlib.import_module("c_synth_translation_languages")
        cls.templates = cls.scenarios.blueprints(cls.runtime.CATALOG)

    def row(self, explicit, direction, seed=4400000, banks=None):
        return self.module.make_row(
            self.runtime.CATALOG, banks or self.banks, "translator",
            "syn-c-c99-000301" if explicit else "syn-c-c99-000300",
            seed, self.templates, explicit_source=explicit, direction_index=direction,
            fixture_sid="syn-c-c99-000300", wording_seed=seed + int(explicit),
        )

    def test_every_direction_replays_with_and_without_optional_source(self):
        for direction, (source, target) in enumerate(self.module.DIRECTIONS):
            for seed in range(4400000, 4400010):
                auto, explicit = self.row(False, direction, seed), self.row(True, direction, seed)
                self.assertEqual(auto["environment"], explicit["environment"])
                self.assertEqual(auto["context"], explicit["context"])
                self.assertEqual(auto["meta"]["contrast_group"], explicit["meta"]["contrast_group"])
                self.assertEqual(auto["state_hash_final"], explicit["state_hash_final"])
                for row, required_source in ((auto, None), (explicit, source)):
                    calls = row["label"]["tool_calls"]
                    self.assertEqual(len(calls), 1)
                    self.assertEqual(calls[0]["name"], "translator.translate")
                    args = calls[0]["arguments"]
                    self.assertEqual(args["to_lang"], target)
                    self.assertEqual(args.get("from_lang"), required_source)
                    self.assertEqual(set(args), {"text", "to_lang", "from_lang"} if required_source else {"text", "to_lang"})
                    env, before, results = self.runtime.replay(row)
                    self.assertEqual(env.get_state(), before)
                    self.assertEqual(results[0]["text"], args["text"])
                    self.assertEqual(results[0]["to_lang"], target)
                    self.assertEqual(results[0]["from_lang"], required_source)
                    self.assertNotEqual(results[0]["translation"], args["text"])
                    self.assertTrue(self.validator.worker((self.runtime.render(row), "trainer"))["pass"])

    def test_language_names_and_exact_literal_are_locked_in_spoken_request(self):
        names = self.banks["translator"]["translation_languages"]["names"]
        for direction, (source, target) in enumerate(self.module.DIRECTIONS):
            for explicit in (False, True):
                row = self.row(explicit, direction)
                args = row["label"]["tool_calls"][0]["arguments"]
                for literal in (args["text"], names[target]):
                    self.assertIn(literal, row["audio_text"])
                    self.assertIn(literal, row["meta"]["locked_spoken_slots"])
                if explicit:
                    self.assertIn("tiếng " + names[source], row["audio_text"])

    def test_wording_cannot_select_languages_or_change_literal(self):
        banks = copy.deepcopy(self.banks)
        for mode in ("auto", "explicit"):
            banks["translator"]["translation_languages"][mode] = [
                "Nha bạn, " + text for text in banks["translator"]["translation_languages"][mode]
            ]
        for explicit in (False, True):
            original, altered = self.row(explicit, 5), self.row(explicit, 5, banks=banks)
            self.assertNotEqual(original["audio_text"], altered["audio_text"])
            for key in ("environment", "label", "state_hash_final"):
                self.assertEqual(original[key], altered[key])

    def test_schema_requiring_source_language_fails_closed(self):
        changed = copy.deepcopy(self.runtime.SPECS["translator.translate"])
        changed["parameters"]["required"].append("from_lang")
        with (
            patch.dict(self.runtime.SPECS, {"translator.translate": changed}),
            self.assertRaisesRegex(ValueError, "remain optional"),
        ):
            self.row(False, 0)

    def test_unknown_direction_is_not_silently_wrapped(self):
        for direction in (-1, len(self.module.DIRECTIONS)):
            with self.assertRaisesRegex(ValueError, "Unknown language direction"):
                self.row(False, direction)

    def test_resume_keeps_prior_choice_pair_when_new_choice_sampling_is_disabled(self):
        generator = importlib.import_module("c_generate_synth")
        choices = importlib.import_module("c_synth_disambiguation")
        row = choices.make_row(
            self.runtime.CATALOG, self.banks, "ecommerce", "syn-c-c99-000000",
            4400000, self.templates,
        )
        row["meta"]["contrast_group"] = "contrast-" + row["id"]

        class BeforeCutoff(datetime):
            @classmethod
            def now(cls, tz=None):
                return cls(2026, 11, 14, tzinfo=tz)

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "accepted").mkdir()
            checkpoint = root / "checkpoint.jsonl"
            generator.checkpoint(checkpoint, [row])
            args = SimpleNamespace(
                batch="c99", seed=4400000, count=2, offset=0, jobs=1,
                output=root / "generation", banks=Path(__file__).resolve().parents[1] / "work/c-synth/c34-banks",
                resume_from=checkpoint, coverage_first=False, richer_context=False,
                clarifications=False, candidate_choice=False,
            )
            with (
                patch.object(generator, "SYNTH", root),
                patch.object(generator, "FAMILIES", {"ask": 50, "lookup_act": 50, "single": 0}),
                patch.object(generator, "datetime", BeforeCutoff),
            ):
                generator.generate(args)
            sources = self.runtime.load_rows(args.output / "sources.jsonl")
            self.assertEqual(len(sources), 2)
            resolved = sources[1]
            self.assertTrue(resolved["meta"].get("candidate_choice"))
            self.assertTrue(resolved["meta"]["choice_specified"])
            self.assertEqual(resolved["environment"], row["environment"])
            self.assertEqual(resolved["meta"]["contrast_group"], row["meta"]["contrast_group"])
            self.assertEqual(resolved["label"]["tool_calls"][-1]["name"], "ecommerce.add_to_cart")
            self.assertEqual(len(resolved["label"]["tool_results"][0]["products"]), 1)
