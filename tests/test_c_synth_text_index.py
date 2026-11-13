"""Indexed decisions must match the existing exhaustive duplicate rule."""

import difflib
import random
import unittest

from c_synth_text_index import NearTextIndex


def exhaustive(text, previous):
    if text in previous:
        return "EXACT"
    tokens = set(text.split())
    for other in previous:
        old = set(other.split())
        if (
            len(tokens & old) / max(1, len(tokens | old)) >= 0.8
            and difflib.SequenceMatcher(None, text, other).ratio() >= 0.90
        ):
            return "NEAR"
    return None


class NearTextIndexTests(unittest.TestCase):
    def test_all_short_token_set_boundaries_and_order_variations(self):
        for length in range(1, 31):
            base = [f"token{i:02d}" for i in range(length)]
            texts = [" ".join(base)]
            index = NearTextIndex(texts)
            for removed in range(length + 1):
                for additions in ([], ["fresh"], ["fresh", "other"]):
                    query = " ".join(base[removed:] + additions)
                    self.assertEqual(index.duplicate(query), exhaustive(query, texts))
            reordered = " ".join(base[1:] + base[:1])
            self.assertEqual(index.duplicate(reordered), exhaustive(reordered, texts))

    def test_random_shared_words_and_incremental_additions(self):
        rng = random.Random(923)
        vocab = [f"word{i:03d}" for i in range(70)]
        previous = []
        index = NearTextIndex()
        for _ in range(450):
            tokens = rng.choices(vocab, k=rng.randrange(0, 50))
            if previous and rng.random() < 0.6:
                tokens = rng.choice(previous).split()
                if tokens:
                    tokens[rng.randrange(len(tokens))] = rng.choice(vocab)
            query = " ".join(tokens)
            self.assertEqual(index.duplicate(query), exhaustive(query, previous))
            previous.append(query)
            index.add(query)


if __name__ == "__main__":
    unittest.main()
