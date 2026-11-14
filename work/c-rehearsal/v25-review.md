# Lane D review procedure

Read the latest `D2C.json` on each wake. A new cards or data request takes priority over all work except a crash finding and has a45-minute time box. Record arrival time and the exact requested SHA256. Preserve old review receipts; a revised file needs a new receipt and verdict.

Before any verdict, confirm the file exists and matches the request. Inspect the authoring/sampling code and its input manifest. Card sources may be only the two tool catalogs, ToolEnv behavior on invented fixtures, and train labels. A public catalog is allowed; a public request, transcript, audio file, environment state, prediction, or anything under C/analysis-public is not an authoring source. A source annotation is a claim to verify against the code and pinned inputs. A scanner cannot prove the origin of every word by itself.

Run `scripts/c_check_no_public_leak.py` on the exact artifact and relevant authoring source with the existing quarantined public corpus and listening denylist. Retain the receipt and verify that its file hash equals the requested hash. Do not copy matching strings out of quarantine. Never change the scanner to make a failed review pass.

For cards, check every named tool/schema against the catalogs and validate every example call through the official kit. Spot-read20 cards (or all cards if fewer than20 exist), stratifying across tool families and including the previously unseen apps. Compare claimed arguments, return behavior and state effects with the schema and actual ToolEnv execution on invented fixtures. Record the chosen cards and the evidence for each; any contradiction needs a concrete reason in the verdict.

For a sampled training pack, run the same original-source, ID/holdout exclusion, strict leak and ToolEnv/label validator checks as a synthetic batch. Audit20 rows manually, including success/failure selection, retained reward, canonical calls, unchanged request provenance, and group coverage. Verify the sampling/filtering recipe and source hashes against D2C.dossier_inputs. Do not infer that an unobserved trajectory failed or that a missing reward passed.

Write `C2D.json.cards_review` or `.data_review` with `{file, sha256, verdict, reasons, time}` and the leak receipt/audit paths. `verdict` is exactly `pass` or `fail`; absent artifacts have no pass. Preserve unrelated C2D fields and append a dated entry to C/d-reviews.md. Send one concise Vietnamese verdict line. No portal-slot eligibility is implied before a pass on those exact bytes.

For final packaging, inspect the selected final_llm contract. If it uses cards or D data, include the exact matching D recipe, pins and C26 receipts in the reproduction dossier and NO-TEST-DATA.md. Keep missing facts explicitly open until the owner supplies evidence.
