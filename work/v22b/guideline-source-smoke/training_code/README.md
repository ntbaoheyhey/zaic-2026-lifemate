# Training reproduction

The complete training programs are under `../package/scripts` and the library is
under `../package/src/lifemate`. Inference imports only the supplied split's
`zaic_tools`; it does not bundle an alternate evaluation environment.

The frozen selection's `reproduction.json` records the exact training commands,
seeds, ordered checkpoint chain, pinned original-model revisions and immutable
training-data URLs with hashes. This manifest is added when the final model
selection is sealed; a source-only context is not a submission.

Training reproduction may access the Internet, as permitted by the official guide.
Obtain the pinned data/model sources listed in the manifest and verify each hash
before running its commands. Private Kaggle resources are shared with the Zalo AI
Challenge 2026 group. Access must be verified before handing over the Docker image.
Do not substitute updated datasets or models after the submission deadline.
Base training weights are fetched from their pinned sources and are not embedded
in the inference image. Public/private test data is never a training input.
