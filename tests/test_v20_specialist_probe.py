import hashlib
import unittest

from v20_specialist_probe import no_thinking_template


class SpecialistTemplateTests(unittest.TestCase):
    def test_repair_is_scoped_to_generation_and_requires_original_pin(self):
        from jinja2 import Environment

        original = (
            "{{ history }}"
            "{%- if add_generation_prompt %}"
            "{{- '<|im_start|>assistant\\n' }}"
            "{%- endif %}"
        )
        pin = hashlib.sha256(original.encode()).hexdigest()
        repaired = no_thinking_template(original, pin)
        env = Environment()
        for history in ("tool observation", "past <think>reason</think> and tool"):
            for generation in (True, False):
                for thinking in (True, False):
                    kwargs = {
                        "history": history,
                        "add_generation_prompt": generation,
                        "enable_thinking": thinking,
                    }
                    expected = env.from_string(original).render(**kwargs)
                    if generation and not thinking:
                        expected += "<think>\n\n</think>\n\n"
                    self.assertEqual(env.from_string(repaired).render(**kwargs), expected)
        for changed in (original + " ", repaired):
            with self.assertRaises(ValueError):
                no_thinking_template(changed, pin)

    def test_rejects_unknown_or_already_supported_templates(self):
        for original in (
            "no assistant header",
            "{{- '<|im_start|>assistant\\n' }}" * 2,
            "{{- '<|im_start|>assistant\\n' }} enable_thinking",
        ):
            pin = hashlib.sha256(original.encode()).hexdigest()
            with self.assertRaises(ValueError):
                no_thinking_template(original, pin)


if __name__ == "__main__":
    unittest.main()
