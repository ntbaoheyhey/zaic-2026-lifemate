import math
import unittest
from types import SimpleNamespace

from v19_rollout_sampling import SamplingConfig, TrainingSampler, generation_seed

try:
    import torch

    if not hasattr(torch, "Tensor") or not hasattr(torch, "random"):
        torch = None  # Another CPU-only suite may have installed a torch stub.
except ImportError:
    torch = None


class SamplingRecipeTests(unittest.TestCase):
    def test_invalid_recipes_and_source_streams(self):
        for args in (
            (0, 0.95, 40, 193),
            (math.nan, 0.95, 40, 193),
            (0.7, 1.1, 40, 193),
            (0.7, 0.95, -1, 193),
            (0.7, 0.95, 40, -1),
        ):
            with self.subTest(args=args), self.assertRaises(ValueError):
                SamplingConfig(*args)
        for args in ((193, "", 0, 0), (193, "source", -1, 0), (193, "source", 0, True)):
            with self.subTest(args=args), self.assertRaises(ValueError):
                generation_seed(*args)

    def test_streams_ignore_processing_order(self):
        ids = [
            (source, attempt, step)
            for source in ("a", "b")
            for attempt in range(2)
            for step in range(3)
        ]
        seeds = {key: generation_seed(193, *key) for key in ids}
        self.assertEqual(len(set(seeds.values())), len(ids))
        self.assertEqual(seeds, {k: generation_seed(193, *k) for k in reversed(ids)})

    def test_source_exclusion_and_attempt_cleanup(self):
        backend = SimpleNamespace(start_sample=lambda: None)
        config = SamplingConfig(0.7, 0.95, 40, 193)
        with self.assertRaises(ValueError):
            TrainingSampler(
                backend, config, allowed_sources=["a"], heldout_sources=["a"]
            )
        sampler = TrainingSampler(
            backend, config, allowed_sources=["a"], heldout_sources=["b"]
        )
        with self.assertRaises(ValueError), sampler.attempt("b", 0):
            self.fail("Heldout source admitted")
        with (
            sampler.attempt("a", 0),
            self.assertRaises(ValueError),
            sampler.attempt("a", 1),
        ):
            self.fail("Overlapping attempt admitted")
        with self.assertRaises(ValueError):
            sampler.complete([], 10, 30)


@unittest.skipIf(torch is None, "optional CPU torch contract")
class SamplingRngTests(unittest.TestCase):
    def setUp(self):
        class Model:
            device = "cpu"

            def __init__(self):
                self.calls = []

            def generate(self, tokens, **kwargs):
                self.calls.append(kwargs)
                if kwargs["do_sample"]:
                    return torch.multinomial(
                        torch.ones(97), 64, replacement=True
                    ).tolist()
                return [0] * 64

            def __call__(self, **kwargs):
                return kwargs

        class Backend:
            def __init__(self):
                self.model = Model()
                self.clears = 0
                self.fail = False
                self.marker = object()

            def start_sample(self):
                self.clears += 1

            def complete(self, messages, max_tokens, deadline, tools=None):
                assert self.model(input_ids=messages) == {"input_ids": messages}
                result = self.model.generate(
                    messages,
                    do_sample=False,
                    max_new_tokens=max_tokens,
                    stopping_criteria=self.marker,
                    logits_processor=self.marker,
                    eos_token_id=3,
                )
                if self.fail:
                    raise TimeoutError("Simulated deadline after sampling")
                return result

        self.backend = Backend()
        self.model = self.backend.model
        self.sampler = TrainingSampler(
            self.backend,
            SamplingConfig(0.7, 0.95, 40, 193),
            allowed_sources=["a", "b"],
            heldout_sources=["heldout"],
        )

    def sample(self, source="a", attempt=0):
        with self.sampler.attempt(source, attempt) as receipt:
            a = self.sampler.complete([], 64, 30)
            b = self.sampler.complete([], 64, 30)
        return (a, b), receipt

    def test_reproducible_diverse_attempts_preserve_outer_rng_and_backend(self):
        torch.manual_seed(17)
        before = torch.random.get_rng_state().clone()
        first, receipt = self.sample()
        second, _ = self.sample(attempt=1)
        other, _ = self.sample(source="b")
        repeated, again = self.sample()
        self.assertEqual(first, repeated)
        self.assertEqual(receipt, again)
        self.assertNotEqual(first, second)
        self.assertNotEqual(first, other)
        self.assertNotEqual(first[0], first[1])
        self.assertTrue(torch.equal(before, torch.random.get_rng_state()))
        self.assertIs(self.model, self.backend.model)
        self.assertEqual(self.backend.clears, 8)
        call = self.model.calls[0]
        self.assertEqual(
            (call["do_sample"], call["temperature"], call["top_p"], call["top_k"]),
            (True, 0.7, 0.95, 40),
        )
        self.assertIs(call["stopping_criteria"], self.backend.marker)
        self.assertIs(call["logits_processor"], self.backend.marker)
        self.assertEqual((call["eos_token_id"], call["max_new_tokens"]), (3, 64))
        self.assertEqual(self.backend.complete([], 64, 30), [0] * 64)
        self.assertNotIn("temperature", self.model.calls[-1])

    def test_error_restores_rng_model_and_attempt(self):
        before = torch.random.get_rng_state().clone()
        self.backend.fail = True
        with self.assertRaises(TimeoutError):
            self.sample()
        self.assertIs(self.backend.model, self.model)
        self.assertTrue(torch.equal(before, torch.random.get_rng_state()))
        self.assertIsNone(self.sampler._active)
        self.assertEqual(self.backend.clears, 2)
        self.backend.fail = False
        self.sample(attempt=1)


@unittest.skipIf(torch is None, "optional CPU torch contract")
class SamplingNativeBackendTests(unittest.TestCase):
    def test_native_backend_with_tiny_real_transformers_model(self):
        import time

        from tokenizers import Tokenizer
        from tokenizers.models import WordLevel
        from transformers import GPT2Config, GPT2LMHeadModel, PreTrainedTokenizerFast

        from lifemate.backends import TransformersBackend

        tokenizer = PreTrainedTokenizerFast(
            tokenizer_object=Tokenizer(
                WordLevel(
                    {
                        "synthetic": 0,
                        "<unk>": 1,
                        **{f"token{i}": i for i in range(2, 64)},
                    },
                    unk_token="<unk>",
                )
            ),
            unk_token="<unk>",
            chat_template="{{ messages[0]['content'] }}",
        )
        with torch.random.fork_rng(devices=[]):
            torch.manual_seed(3)
            model = GPT2LMHeadModel(
                GPT2Config(
                    n_layer=1,
                    n_head=2,
                    n_embd=16,
                    n_positions=64,
                    vocab_size=64,
                    bos_token_id=0,
                    eos_token_id=None,
                    pad_token_id=1,
                )
            ).eval()
        backend = TransformersBackend.__new__(TransformersBackend)
        backend.tokenizer, backend.model = tokenizer, model
        backend.context_limit, backend.prefix_cache = 64, None
        sampler = TrainingSampler(
            backend,
            SamplingConfig(0.7, 0.95, 40, 193),
            allowed_sources=["a"],
            heldout_sources=["b"],
        )
        messages = [{"role": "user", "content": "synthetic"}]
        original_config = model.generation_config.to_dict()
        greedy = backend.complete(messages, 12, time.monotonic() + 10)
        outputs = []
        for attempt in (0, 1, 0):
            with sampler.attempt("a", attempt):
                outputs.append(sampler.complete(messages, 12, time.monotonic() + 10))
        self.assertEqual(outputs[0], outputs[2])
        self.assertNotEqual(outputs[0], outputs[1])
        self.assertEqual(greedy, backend.complete(messages, 12, time.monotonic() + 10))
        self.assertEqual(original_config, model.generation_config.to_dict())


if __name__ == "__main__":
    unittest.main()
