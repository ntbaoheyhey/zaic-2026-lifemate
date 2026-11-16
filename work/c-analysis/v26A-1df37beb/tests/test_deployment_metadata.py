import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from audit_deployment_metadata import checkpoint_alignment


class DeploymentMetadataTests(unittest.TestCase):
    def fixture(self, tied=True):
        embedding = SimpleNamespace(shape=(3, 2))
        head = embedding if tied else SimpleNamespace(shape=(3, 2))
        values = {"embedding.weight": embedding, "head.weight": head}
        model = SimpleNamespace(
            state_dict=lambda: values,
            named_parameters=lambda **kwargs: values.items(),
            _tied_weights_keys={"head.weight": "embedding.weight"},
            _keys_to_ignore_on_load_unexpected=[r"^training_branch\."],
        )
        headers = {
            "embedding.weight": {"shape": [3, 2]},
            "training_branch.weight": {"shape": [2, 2]},
        }
        return model, headers

    def test_only_declared_and_actual_ties_and_ignored_weights_are_accepted(self):
        model, headers = self.fixture()
        result = checkpoint_alignment(model, headers)
        self.assertEqual(
            result["declared_tied_aliases"], {"head.weight": "embedding.weight"}
        )
        self.assertEqual(result["declared_ignored_tensors"], 1)
        self.assertEqual(result["ignored_header_elements"], 4)
        headers["unrecognized.weight"] = {"shape": [1]}
        with self.assertRaises(ValueError):
            checkpoint_alignment(model, headers)

    def test_declared_alias_is_not_enough_when_parameters_are_not_shared(self):
        model, headers = self.fixture(tied=False)
        with self.assertRaises(ValueError):
            checkpoint_alignment(model, headers)


if __name__ == "__main__":
    unittest.main()
