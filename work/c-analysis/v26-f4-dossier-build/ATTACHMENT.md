# Attachment contract for B

This dossier is for a fresh unsealed S2 context with exactly the inference model maps in reproduction.json. It grants no controller, parity, image or tar approval. Keep S1 unchanged.

1. Validate the descriptor against the new context's release.json with scripts/v22_release_reproduction.py validate(). Independently verify every descriptor stage source and every manifest.json file hash before copying.
2. Call the existing attach() on the fresh S2 context only. This copies stage sources, writes reproduction.json and generates a README from the stage commands.
3. Copy all remaining files from this dossier into training_code at the same relative paths, including receipts/, README.md, COMMANDS.md, LLM-CHAIN.md, DOWNLOADS.md, ATTACHMENT.md, FILES.json, manifest.json and reproduction.draft.json. Replace only attach()'s generated README with this dossier's README. Do not replace existing sealed snapshots.
4. Add every copied file hash to release.source_sha256, then run verify(). Check that every manifest.json entry matches the attached bytes, every declared source hash matches, both model maps match, and all dossier-relative references resolve.
5. Continue the required final source/config integration, full tests/Ruff, GPU proofs and sealing. Request C's exact tar review on the resulting tar. This source/provenance attachment must not import S1 qualification evidence.

The copying contract is necessary because attach() intentionally transports only stage sources and its generated descriptor/README. A successful call alone does not prove the supporting receipts were delivered.
