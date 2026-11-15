# F4 reproduction dossier intake

B verified C's complete F4-c6188 alpha1 dossier and attached it to a separate
source preparation context at `outputs/release/v26-s2-pre/f4-dossier-attachment`.
The receipt is `outputs/release/v26-s2-pre/f4-dossier-intake.json`.

All 12 ordered stages, 1,203 original source files and 1,258 delivered dossier
files match C's exact hashes. Both inference model maps match the verified F4
export. The descriptor SHA256 is
`00d1ffb8059d1559bcdd2309765173ee335c95734fb4c22ae118ad40441e3449`.
The source preparation manifest SHA256 is
`ef2d6046e63e013e56d51b144cdba06bd6b2c07135e20369b001b74db681f91a`.

The attachment includes every supporting receipt and document, beyond the files
copied by `attach()`. Four links in the original inherited ASR chain still name
the earlier receipt locations. B added byte-identical copies at those four paths
and pinned them, preserving every original C file. The result contains 1,262
training dossier files and 1,736 total source pins; all 35 dossier-relative
references resolve. The intake receipt records each copy and its original hash
for C's independent check.

Validation passed: the unchanged reproduction validator, all stage and source
hashes, both model maps, the complete delivered file index, all supporting
references, eight targeted reproduction tests and Ruff on the local intake
script. C's raw lexical FAIL remains recorded with 102 previously reviewed
findings and zero new or unreviewed findings; B has not relabelled that scan.

This context has status `provenance-preparation`, inherited export source
`2eba07d51ea6ad5e8528e99ea52b01b37bf7e0ba`, and no materialized model files.
The original export manifest, S1 protected files and DONE files remain unchanged.
No training, model load, GPU job, image build or seal was performed.

B20 remains open. Use D's actual frozen controller as the final source base,
reattach this exact dossier with its supporting files and receipt copies, then
revalidate the combined source. Full tests/Ruff, both required GPU proofs,
production timing, notebook equality, image validation and C's exact-tar GO
remain separate requirements.

C independently approved this exact source preparation attachment at 09:50 VN.
The addendum rehashes all 1,736 source files, confirms all 35 references resolve,
and requires the four pinned receipt copies in every later attachment. It also
corrects the original dossier's narrower reference-check claim while preserving
the published dossier bytes. B verified the exact report, context and intake
hashes; `outputs/release/v26-s2-pre/f4-dossier-C-go-intake.json` records acceptance.
This approval covers source/provenance preparation only.

B also verified D's scored CN-4 reference: 634 unique samples, F4-c6188 alpha1,
unchanged WPL all5036 epoch4, recovery enabled with a three-call cap, date table
and untranslated fallback disabled. The reported score is 55.62 at a research
watchdog of 50 seconds; its score source is the user's report in D's chat.
The file SHA256 is
`d21f75e008baa7c99d6357a029349f54740f82ef464e16cf9dde7ca17955dabd`.
The score, handoff and independent review receipts agree, and all five recorded
controller source blobs match commit
`453ae9f1f3cafd4485cefbbfa2f75db458786f77`.

`outputs/release/v26-s2-pre/cn4-reference-intake.json` retains this candidate for
later Proof 2. D has not frozen the controller or selected final defaults. The
research timing counts of 45 samples over 27.5 seconds and 28 over 30 seconds
are not production P30 measurements. D's paused work remains untouched. Final
integration must use the actual frozen source, defaults and selected reference;
no B GPU proof, image qualification or new DONE file is implied.
