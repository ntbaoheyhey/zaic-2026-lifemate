"""Opt-in train-only augmentation with a pinned C implementation and exact RNG."""

import copy
import hashlib
import importlib
import json
from pathlib import Path

PROFILE = "C1b-train-augmentation-v1"
SPEC_AUGMENT = {
    "apply_spec_augment": True,
    "mask_time_prob": 0.05,
    "mask_time_length": 10,
    "mask_feature_prob": 0.025,
    "mask_feature_length": 8,
}


def validate_arguments(args):
    final = args.mode == "final"
    schedule = (
        args.epochs == 4 and args.lr_multiplier == 1
        and not getattr(args, "final_stage_continuation", False)
    ) or (
        final and args.epochs == 6 and args.lr_multiplier == 0.5
        and getattr(args, "final_stage_continuation", False)
    )
    if (
        args.candidate != "W-PM"
        or args.mode not in {"screen", "final"}
        or not schedule
        or getattr(args, "world_size", 1) != 1
        or not getattr(args, "save_resume", False)
        or getattr(args, "allow_weights_only", False)
        or getattr(args, "finish_fixed_epochs", False)
    ):
        raise ValueError("Augmentation requires the approved held-out or final W-PM schedule")
    return "ASR_ALL5036" if final else "ASR_TRAIN4502"


def validate_config(config, source_root, training_scope="ASR_TRAIN4502"):
    if (
        training_scope not in {"ASR_TRAIN4502", "ASR_ALL5036"}
        or config.get("id") != PROFILE
        or config.get("leak_check") != "pass"
        or config.get("seed") != 231113
        or config.get("training_scope") != training_scope
        or config.get("specaugment") != SPEC_AUGMENT
        or set(config.get("files_sha256", {}))
        != {"c_train_augmentation.py", "c_audio_preproc.py"}
    ):
        raise ValueError("Require the approved train-only C augmentation profile")
    for name, expected in config["files_sha256"].items():
        if hashlib.sha256((Path(source_root) / name).read_bytes()).hexdigest() != expected:
            raise ValueError("C augmentation implementation changed")
    return {
        key: copy.deepcopy(config[key])
        for key in ("id", "seed", "training_scope", "specaugment", "files_sha256")
    }


class TrainingAugmentation:
    def __init__(self, transform, identity, receipt_path=None):
        import numpy as np

        self.transform = transform
        self.identity = copy.deepcopy(identity)
        self.rng = np.random.default_rng(identity["seed"])
        self.receipt_path = Path(receipt_path) if receipt_path is not None else None
        self.counts = {"seen": 0, "raw": 0, "augmented": 0, "speed": 0, "noise": 0, "reverb": 0}

    def __call__(self, audio):
        output, receipt = self.transform(audio, self.rng, enabled=True)
        self.counts["seen"] += 1
        self.counts["raw" if receipt["raw"] else "augmented"] += 1
        self.counts["speed"] += receipt.get("speed", 1.0) != 1.0
        self.counts["noise"] += "noise" in receipt
        self.counts["reverb"] += "reverb" in receipt
        if self.receipt_path is not None and self.counts["seen"] <= 64:
            # C's receipt contains only transform settings, never clip IDs or text.
            with self.receipt_path.open("a") as stream:
                stream.write(json.dumps({"occurrence": self.counts["seen"], **receipt}) + "\n")
        return output

    def state_dict(self):
        return copy.deepcopy({
            "identity": self.identity,
            "rng": self.rng.bit_generator.state,
            "counts": self.counts,
        })

    def load_state_dict(self, state):
        if not state or state.get("identity") != self.identity:
            raise ValueError("Exact augmentation resume profile changed or is missing")
        self.rng.bit_generator.state = copy.deepcopy(state["rng"])
        self.counts = copy.deepcopy(state["counts"])


def load_profile(path, *, receipt_path, training_scope="ASR_TRAIN4502"):
    root = Path(__file__).resolve().parent
    identity = validate_config(json.loads(Path(path).read_text()), root, training_scope)
    implementation = importlib.import_module("c_train_augmentation")
    dependency = importlib.import_module("c_audio_preproc")
    for module in (implementation, dependency):
        if Path(module.__file__).resolve() != root / (module.__name__ + ".py"):
            raise ValueError("C augmentation imported an unpinned module")
    if implementation.WHISPER_SPEC_AUGMENT != SPEC_AUGMENT:
        raise ValueError("C SpecAugment settings differ from the accepted profile")
    return TrainingAugmentation(implementation.augment_audio, identity, receipt_path)
