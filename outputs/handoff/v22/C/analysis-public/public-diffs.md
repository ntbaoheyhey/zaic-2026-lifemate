# Label-free public differences

Analysis only. No labels, prompts, training examples, or inference rules are derived here. New apps means at least one installed app absent from the train catalog (410 samples; 224 old-app-only).

| File | Vs BEST identical | Empty | Final ask | Empty to nonempty | Nonempty to empty | Mean calls | Over 30s | Flag |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| v23-f5-c1646-alpha1-wpm-all-e6-public.jsonl | 58.6751% | 59 | 63 | 3 | 9 | 2.067823 | 23 (T4) | None |
| v24-f5-c1646-alpha1-wpl-low-lr-e6-public.jsonl | 73.1861% | 55 | 64 | 4 | 6 | 2.064669 | 21 (T4) | None |

| v24-f4-c00006188-final-alpha1-wpl-e4-742ac441-public.jsonl | 45.8991% | 34 | 95 | 22 | 3 | 2.298107 | 23 (T4) | None |

Detailed groups, parent comparison, hashes, and official validation are in diff-v23-f5-c1646-wpm-all-e6.json. No portal score inferred.


Low-LR detail: 410 new-app samples are 67.8049% identical (33 empty, 29 final asks); 224 old-app-only samples are 83.0357% identical (22 empty, 35 final asks). The unchanged-LLM parent is BEST. All 634 lines pass the official validator. No identity or empty-count flag applies; B owns its separate adoption threshold. Exact file and parent pins, scored comparisons and trace timing are in v24-f5-wpl-low-lr-e6-diff.json. No labels or portal score were inferred.

Duplicate-slot check covers all 13 explicitly scored files recorded in PUBLIC.md; maximum identity is 73.1861%, against BEST. No 97% flag applies.


F4-c6188 final: all634 lines independently pass the kit validator. Identity to BEST is45.8991%; new apps43.6585% (19empty/52final asks), old apps50.0000% (15empty/43final asks). Relative to prior F4-c3216, identity42.5868% and empties decrease39to34; its W-PM e4 ASR differs, so this is not an isolated training-effect comparison. All13 scored files were checked; no97% duplicate or greater-than10-empty regression flag. Both317-row T4 trace hashes match A's receipt:23samples exceed30s, maximum41.6682s; this does not establish RTX5090 compliance. Exact aggregate evidence: v24-f4-c6188-final-diff.json. No labels or score inferred.


## F4/F4s final soup — 2026-11-14T21:05:20.226131+07:00

The exact 634-row file independently passes the official kit validator. Compared with BEST, 46.2145% of call lists are identical, 23 empty results become nonempty and two become empty. There are 32 empty results and 93 final asks. Mean calls per sample: 2.287066.

| Group | Samples | Identical to BEST | Empty | Final ask | Empty to nonempty | Nonempty to empty | Mean calls |
|---|---:|---:|---:|---:|---:|---:|---:|
| Installs an app absent from train | 410 | 43.9024% | 17 | 51 | 16 | 1 | 2.087805 |
| Old apps only | 224 | 50.4464% | 15 | 42 | 7 | 1 | 2.651786 |

The same-ASR F4-c6188 component is 71.6088% identical to the soup; empty results decrease from 34 to 32, both in the new-app group. New-app identity to that parent is 68.5366%; old-app identity is 77.2321%. No standalone F4s-c5904 public file exists for the other component comparison.

All 13 explicitly scored files were checked. Maximum identity is 49.8423%, against the scored C2-c1178 plus all-clips W-PL file. Neither the 97% duplicate flag nor the greater-than-ten-empty regression flag applies. This does not decide the conditional CN-4 slot or establish a public score.

Both 317-row trace hashes match A’s pinned validation receipt. Twenty-four T4 samples exceed 30 seconds; maximum duration is 42.1791 seconds. These durations do not establish RTX 5090 compliance. No labels or training inputs are produced. Exact file, parent, trace and score-inventory pins: `v24-soup-f4-f4s-final-diff.json`.

## v25.1 pairwise refresh 2026-11-14T21:28:51.902581+07:00

22 kit-valid paths; 22 distinct hashes; 231 symmetric pairs. Snapshot: `outputs/handoff/v22/C/analysis-public/public-pairwise-20261114T212851.json`. Transitions are BEST to candidate. Identity never implies score.

| File | Status | Identical to BEST | Empty | Final asks | Flags |
|---|---|---:|---:|---:|---|
| v21-r1-a070-public-01.jsonl | scored | 22.8707% | 33 | 94 | No score inferred. |
| v22-c2-c1178-alpha1-public.jsonl | scored | 27.2871% | 100 | 91 | No score inferred. |
| v22-c2-c1178-alpha1-wpm-public.jsonl | scored | 31.0726% | 65 | 101 | No score inferred. |
| v22-c2-c720-alpha0.7-public.jsonl | scored | 24.9211% | 75 | 103 | No score inferred. |
| v22-c2-c720-alpha1-public.jsonl | scored | 27.4448% | 112 | 83 | No score inferred. |
| v22-c2-c960-alpha1-public.jsonl | scored | 26.9716% | 98 | 97 | No score inferred. |
| v22-c2-c240-alpha1-public.jsonl | unscored | 25.2366% | 93 | 71 | No score inferred. |
| v22-c2-c480-alpha1-public.jsonl | scored | 26.3407% | 103 | 78 | No score inferred. |
| v22-i22-alpha1-public.jsonl | scored | 25.3943% | 88 | 61 | No score inferred. |
| v22-r1-alpha1-public.jsonl | scored | 25.8675% | 38 | 83 | No score inferred. |
| v23-c2-c1178-alpha1-wpl-all-public.jsonl | scored | 39.9054% | 55 | 88 | No score inferred. |
| v23-c2-c1178-alpha1-wpl-public.jsonl | scored | 35.8044% | 59 | 101 | No score inferred. |
| v23-c2-c1178-alpha1-wpm-e6-public.jsonl | scored | 31.8612% | 60 | 104 | No score inferred. |
| v23-f3-seg1-alpha1-wpm-e4-public.jsonl | unscored | 34.0694% | 31 | 118 | No score inferred. |
| v23-f4-seg1-alpha1-wpm-e4-public.jsonl | unscored | 35.8044% | 39 | 111 | No score inferred. |
| v23-f5-c1646-alpha1-wpm-all-e6-public.jsonl | unscored | 58.6751% | 59 | 63 | No score inferred. |
| v23-f5-seg1-alpha1-wpl-e4-public.jsonl | scored | 66.4038% | 56 | 69 | No score inferred. |
| v23-f5-seg1-alpha1-wpm-e4-public.jsonl | scored | 56.1514% | 64 | 64 | No score inferred. |
| v23-f5-seg1-c00001646-first-alpha1-wpl-e4-742ac441-public.jsonl | scored | 100.0% | 53 | 60 | No score inferred. |
| v24-f4-c00006188-final-alpha1-wpl-e4-742ac441-public.jsonl | unscored | 45.8991% | 34 | 95 | No score inferred. |
| v24-f5-c1646-alpha1-wpl-low-lr-e6-public.jsonl | unscored | 73.1861% | 55 | 64 | No score inferred. |
| v24-soup-f4-f4s-c00006188-c00005904-final-alpha1-wpl-e4-742ac441-public.jsonl | unscored | 46.2145% | 32 | 93 | No score inferred. |

## v25.1 pairwise refresh 2026-11-14T21:30:44.479226+07:00

22 kit-valid paths; 22 distinct hashes; 231 symmetric pairs. Snapshot: `outputs/handoff/v22/C/analysis-public/public-pairwise-20261114T213044.json`. Transitions are BEST to candidate. Identity never implies score.

| File | Status | Identical to BEST | Empty | Final asks | Flags |
|---|---|---:|---:|---:|---|
| v21-r1-a070-public-01.jsonl | scored | 22.8707% | 33 | 94 | No score inferred. |
| v22-c2-c1178-alpha1-public.jsonl | scored | 27.2871% | 100 | 91 | No score inferred. |
| v22-c2-c1178-alpha1-wpm-public.jsonl | scored | 31.0726% | 65 | 101 | No score inferred. |
| v22-c2-c720-alpha0.7-public.jsonl | scored | 24.9211% | 75 | 103 | No score inferred. |
| v22-c2-c720-alpha1-public.jsonl | scored | 27.4448% | 112 | 83 | No score inferred. |
| v22-c2-c960-alpha1-public.jsonl | scored | 26.9716% | 98 | 97 | No score inferred. |
| v22-c2-c240-alpha1-public.jsonl | unscored | 25.2366% | 93 | 71 | No score inferred. |
| v22-c2-c480-alpha1-public.jsonl | scored | 26.3407% | 103 | 78 | No score inferred. |
| v22-i22-alpha1-public.jsonl | scored | 25.3943% | 88 | 61 | No score inferred. |
| v22-r1-alpha1-public.jsonl | scored | 25.8675% | 38 | 83 | No score inferred. |
| v23-c2-c1178-alpha1-wpl-all-public.jsonl | scored | 39.9054% | 55 | 88 | No score inferred. |
| v23-c2-c1178-alpha1-wpl-public.jsonl | scored | 35.8044% | 59 | 101 | No score inferred. |
| v23-c2-c1178-alpha1-wpm-e6-public.jsonl | scored | 31.8612% | 60 | 104 | No score inferred. |
| v23-f3-seg1-alpha1-wpm-e4-public.jsonl | unscored | 34.0694% | 31 | 118 | No score inferred. |
| v23-f4-seg1-alpha1-wpm-e4-public.jsonl | unscored | 35.8044% | 39 | 111 | No score inferred. |
| v23-f5-c1646-alpha1-wpm-all-e6-public.jsonl | unscored | 58.6751% | 59 | 63 | No score inferred. |
| v23-f5-seg1-alpha1-wpl-e4-public.jsonl | unscored | 66.4038% | 56 | 69 | No score inferred. |
| v23-f5-seg1-alpha1-wpm-e4-public.jsonl | scored | 56.1514% | 64 | 64 | No score inferred. |
| v23-f5-seg1-c00001646-first-alpha1-wpl-e4-742ac441-public.jsonl | scored | 100.0% | 53 | 60 | No score inferred. |
| v24-f4-c00006188-final-alpha1-wpl-e4-742ac441-public.jsonl | unscored | 45.8991% | 34 | 95 | No score inferred. |
| v24-f5-c1646-alpha1-wpl-low-lr-e6-public.jsonl | unscored | 73.1861% | 55 | 64 | No score inferred. |
| v24-soup-f4-f4s-c00006188-c00005904-final-alpha1-wpl-e4-742ac441-public.jsonl | unscored | 46.2145% | 32 | 93 | No score inferred. |

## v25.1 pairwise refresh 2026-11-14T21:32:00.871041+07:00

22 kit-valid paths; 22 distinct hashes; 231 symmetric pairs. Snapshot: `outputs/handoff/v22/C/analysis-public/public-pairwise-20261114T213200.json`. Transitions are BEST to candidate. Identity never implies score.

| File | Status | Identical to BEST | Empty | Final asks | Flags |
|---|---|---:|---:|---:|---|
| v21-r1-a070-public-01.jsonl | scored | 22.8707% | 33 | 94 | No score inferred. |
| v22-c2-c1178-alpha1-public.jsonl | scored | 27.2871% | 100 | 91 | No score inferred. |
| v22-c2-c1178-alpha1-wpm-public.jsonl | scored | 31.0726% | 65 | 101 | No score inferred. |
| v22-c2-c720-alpha0.7-public.jsonl | scored | 24.9211% | 75 | 103 | No score inferred. |
| v22-c2-c720-alpha1-public.jsonl | scored | 27.4448% | 112 | 83 | No score inferred. |
| v22-c2-c960-alpha1-public.jsonl | scored | 26.9716% | 98 | 97 | No score inferred. |
| v22-c2-c240-alpha1-public.jsonl | unscored | 25.2366% | 93 | 71 | No score inferred. |
| v22-c2-c480-alpha1-public.jsonl | scored | 26.3407% | 103 | 78 | No score inferred. |
| v22-i22-alpha1-public.jsonl | scored | 25.3943% | 88 | 61 | No score inferred. |
| v22-r1-alpha1-public.jsonl | scored | 25.8675% | 38 | 83 | No score inferred. |
| v23-c2-c1178-alpha1-wpl-all-public.jsonl | scored | 39.9054% | 55 | 88 | No score inferred. |
| v23-c2-c1178-alpha1-wpl-public.jsonl | scored | 35.8044% | 59 | 101 | No score inferred. |
| v23-c2-c1178-alpha1-wpm-e6-public.jsonl | scored | 31.8612% | 60 | 104 | No score inferred. |
| v23-f3-seg1-alpha1-wpm-e4-public.jsonl | unscored | 34.0694% | 31 | 118 | No score inferred. |
| v23-f4-seg1-alpha1-wpm-e4-public.jsonl | unscored | 35.8044% | 39 | 111 | No score inferred. |
| v23-f5-c1646-alpha1-wpm-all-e6-public.jsonl | unscored | 58.6751% | 59 | 63 | No score inferred. |
| v23-f5-seg1-alpha1-wpl-e4-public.jsonl | unscored | 66.4038% | 56 | 69 | No score inferred. |
| v23-f5-seg1-alpha1-wpm-e4-public.jsonl | scored | 56.1514% | 64 | 64 | No score inferred. |
| v23-f5-seg1-c00001646-first-alpha1-wpl-e4-742ac441-public.jsonl | scored | 100.0% | 53 | 60 | No score inferred. |
| v24-f4-c00006188-final-alpha1-wpl-e4-742ac441-public.jsonl | unscored | 45.8991% | 34 | 95 | No score inferred. |
| v24-f5-c1646-alpha1-wpl-low-lr-e6-public.jsonl | unscored | 73.1861% | 55 | 64 | No score inferred. |
| v24-soup-f4-f4s-c00006188-c00005904-final-alpha1-wpl-e4-742ac441-public.jsonl | unscored | 46.2145% | 32 | 93 | No score inferred. |

## v25.1 pairwise refresh 2026-11-14T21:43:58.734145+07:00

22 kit-valid paths; 22 distinct hashes; 231 symmetric pairs. Snapshot: `outputs/handoff/v22/C/analysis-public/public-pairwise-20261114T214358.json`. Transitions are BEST to candidate. Identity never implies score.

| File | Status | Identical to BEST | Empty | Final asks | Flags |
|---|---|---:|---:|---:|---|
| v21-r1-a070-public-01.jsonl | scored | 22.8707% | 33 | 94 | No score inferred. |
| v22-c2-c1178-alpha1-public.jsonl | scored | 27.2871% | 100 | 91 | No score inferred. |
| v22-c2-c1178-alpha1-wpm-public.jsonl | scored | 31.0726% | 65 | 101 | No score inferred. |
| v22-c2-c720-alpha0.7-public.jsonl | scored | 24.9211% | 75 | 103 | No score inferred. |
| v22-c2-c720-alpha1-public.jsonl | scored | 27.4448% | 112 | 83 | No score inferred. |
| v22-c2-c960-alpha1-public.jsonl | scored | 26.9716% | 98 | 97 | No score inferred. |
| v22-c2-c240-alpha1-public.jsonl | unscored | 25.2366% | 93 | 71 | No score inferred. |
| v22-c2-c480-alpha1-public.jsonl | scored | 26.3407% | 103 | 78 | No score inferred. |
| v22-i22-alpha1-public.jsonl | scored | 25.3943% | 88 | 61 | No score inferred. |
| v22-r1-alpha1-public.jsonl | scored | 25.8675% | 38 | 83 | No score inferred. |
| v23-c2-c1178-alpha1-wpl-all-public.jsonl | scored | 39.9054% | 55 | 88 | No score inferred. |
| v23-c2-c1178-alpha1-wpl-public.jsonl | scored | 35.8044% | 59 | 101 | No score inferred. |
| v23-c2-c1178-alpha1-wpm-e6-public.jsonl | scored | 31.8612% | 60 | 104 | No score inferred. |
| v23-f3-seg1-alpha1-wpm-e4-public.jsonl | unscored | 34.0694% | 31 | 118 | No score inferred. |
| v23-f4-seg1-alpha1-wpm-e4-public.jsonl | unscored | 35.8044% | 39 | 111 | No score inferred. |
| v23-f5-c1646-alpha1-wpm-all-e6-public.jsonl | unscored | 58.6751% | 59 | 63 | No score inferred. |
| v23-f5-seg1-alpha1-wpl-e4-public.jsonl | unscored | 66.4038% | 56 | 69 | No score inferred. |
| v23-f5-seg1-alpha1-wpm-e4-public.jsonl | scored | 56.1514% | 64 | 64 | No score inferred. |
| v23-f5-seg1-c00001646-first-alpha1-wpl-e4-742ac441-public.jsonl | scored | 100.0% | 53 | 60 | No score inferred. |
| v24-f4-c00006188-final-alpha1-wpl-e4-742ac441-public.jsonl | unscored | 45.8991% | 34 | 95 | No score inferred. |
| v24-f5-c1646-alpha1-wpl-low-lr-e6-public.jsonl | unscored | 73.1861% | 55 | 64 | No score inferred. |
| v24-soup-f4-f4s-c00006188-c00005904-final-alpha1-wpl-e4-742ac441-public.jsonl | unscored | 46.2145% | 32 | 93 | No score inferred. |

## v25.1 pairwise refresh 2026-11-14T21:54:53.896492+07:00

22 kit-valid paths; 22 distinct hashes; 231 symmetric pairs. Snapshot: `outputs/handoff/v22/C/analysis-public/public-pairwise-20261114T215453.json`. Transitions are BEST to candidate. Identity never implies score.

| File | Status | Identical to BEST | Empty | Final asks | Flags |
|---|---|---:|---:|---:|---|
| v21-r1-a070-public-01.jsonl | scored | 22.8707% | 33 | 94 | No score inferred. |
| v22-c2-c1178-alpha1-public.jsonl | scored | 27.2871% | 100 | 91 | No score inferred. |
| v22-c2-c1178-alpha1-wpm-public.jsonl | scored | 31.0726% | 65 | 101 | No score inferred. |
| v22-c2-c720-alpha0.7-public.jsonl | scored | 24.9211% | 75 | 103 | No score inferred. |
| v22-c2-c720-alpha1-public.jsonl | scored | 27.4448% | 112 | 83 | No score inferred. |
| v22-c2-c960-alpha1-public.jsonl | scored | 26.9716% | 98 | 97 | No score inferred. |
| v22-c2-c240-alpha1-public.jsonl | unscored | 25.2366% | 93 | 71 | No score inferred. |
| v22-c2-c480-alpha1-public.jsonl | scored | 26.3407% | 103 | 78 | No score inferred. |
| v22-i22-alpha1-public.jsonl | scored | 25.3943% | 88 | 61 | No score inferred. |
| v22-r1-alpha1-public.jsonl | scored | 25.8675% | 38 | 83 | No score inferred. |
| v23-c2-c1178-alpha1-wpl-all-public.jsonl | scored | 39.9054% | 55 | 88 | No score inferred. |
| v23-c2-c1178-alpha1-wpl-public.jsonl | scored | 35.8044% | 59 | 101 | No score inferred. |
| v23-c2-c1178-alpha1-wpm-e6-public.jsonl | scored | 31.8612% | 60 | 104 | No score inferred. |
| v23-f3-seg1-alpha1-wpm-e4-public.jsonl | unscored | 34.0694% | 31 | 118 | No score inferred. |
| v23-f4-seg1-alpha1-wpm-e4-public.jsonl | unscored | 35.8044% | 39 | 111 | No score inferred. |
| v23-f5-c1646-alpha1-wpm-all-e6-public.jsonl | unscored | 58.6751% | 59 | 63 | No score inferred. |
| v23-f5-seg1-alpha1-wpl-e4-public.jsonl | unscored | 66.4038% | 56 | 69 | No score inferred. |
| v23-f5-seg1-alpha1-wpm-e4-public.jsonl | scored | 56.1514% | 64 | 64 | No score inferred. |
| v23-f5-seg1-c00001646-first-alpha1-wpl-e4-742ac441-public.jsonl | scored | 100.0% | 53 | 60 | No score inferred. |
| v24-f4-c00006188-final-alpha1-wpl-e4-742ac441-public.jsonl | unscored | 45.8991% | 34 | 95 | No score inferred. |
| v24-f5-c1646-alpha1-wpl-low-lr-e6-public.jsonl | unscored | 73.1861% | 55 | 64 | No score inferred. |
| v24-soup-f4-f4s-c00006188-c00005904-final-alpha1-wpl-e4-742ac441-public.jsonl | unscored | 46.2145% | 32 | 93 | No score inferred. |

## v25.1 pairwise refresh 2026-11-14T22:03:41.441193+07:00

23 kit-valid paths; 23 distinct hashes; 253 symmetric pairs. Snapshot: `outputs/handoff/v22/C/analysis-public/public-pairwise-20261114T220341.json`. Transitions are BEST to candidate. Identity never implies score.

| File | Status | Identical to BEST | Empty | Final asks | Flags |
|---|---|---:|---:|---:|---|
| v21-r1-a070-public-01.jsonl | scored | 22.8707% | 33 | 94 | No score inferred. |
| v22-c2-c1178-alpha1-public.jsonl | scored | 27.2871% | 100 | 91 | No score inferred. |
| v22-c2-c1178-alpha1-wpm-public.jsonl | scored | 31.0726% | 65 | 101 | No score inferred. |
| v22-c2-c720-alpha0.7-public.jsonl | scored | 24.9211% | 75 | 103 | No score inferred. |
| v22-c2-c720-alpha1-public.jsonl | scored | 27.4448% | 112 | 83 | No score inferred. |
| v22-c2-c960-alpha1-public.jsonl | scored | 26.9716% | 98 | 97 | No score inferred. |
| v22-c2-c240-alpha1-public.jsonl | unscored | 25.2366% | 93 | 71 | No score inferred. |
| v22-c2-c480-alpha1-public.jsonl | scored | 26.3407% | 103 | 78 | No score inferred. |
| v22-i22-alpha1-public.jsonl | scored | 25.3943% | 88 | 61 | No score inferred. |
| v22-r1-alpha1-public.jsonl | scored | 25.8675% | 38 | 83 | No score inferred. |
| v23-c2-c1178-alpha1-wpl-all-public.jsonl | scored | 39.9054% | 55 | 88 | No score inferred. |
| v23-c2-c1178-alpha1-wpl-public.jsonl | scored | 35.8044% | 59 | 101 | No score inferred. |
| v23-c2-c1178-alpha1-wpm-e6-public.jsonl | scored | 31.8612% | 60 | 104 | No score inferred. |
| v23-f3-seg1-alpha1-wpm-e4-public.jsonl | unscored | 34.0694% | 31 | 118 | No score inferred. |
| v23-f4-seg1-alpha1-wpm-e4-public.jsonl | unscored | 35.8044% | 39 | 111 | No score inferred. |
| v23-f5-c1646-alpha1-wpm-all-e6-public.jsonl | unscored | 58.6751% | 59 | 63 | No score inferred. |
| v23-f5-seg1-alpha1-wpl-e4-public.jsonl | unscored | 66.4038% | 56 | 69 | No score inferred. |
| v23-f5-seg1-alpha1-wpm-e4-public.jsonl | scored | 56.1514% | 64 | 64 | No score inferred. |
| v23-f5-seg1-c00001646-first-alpha1-wpl-e4-742ac441-public.jsonl | scored | 100.0% | 53 | 60 | No score inferred. |
| v24-f4-c00006188-final-alpha1-wpl-e4-742ac441-public.jsonl | unscored | 45.8991% | 34 | 95 | No score inferred. |
| v24-f4syn-c00006308-final-alpha1-wpl-e4-742ac441-public.jsonl | unscored | 45.1104% | 49 | 68 | No score inferred. |
| v24-f5-c1646-alpha1-wpl-low-lr-e6-public.jsonl | unscored | 73.1861% | 55 | 64 | No score inferred. |
| v24-soup-f4-f4s-c00006188-c00005904-final-alpha1-wpl-e4-742ac441-public.jsonl | unscored | 46.2145% | 32 | 93 | No score inferred. |

## v25.1 pairwise refresh 2026-11-14T22:12:17.419390+07:00

23 kit-valid paths; 23 distinct hashes; 253 symmetric pairs. Snapshot: `outputs/handoff/v22/C/analysis-public/public-pairwise-20261114T221217.json`. Transitions are BEST to candidate. Identity never implies score.

| File | Status | Identical to BEST | Empty | Final asks | Flags |
|---|---|---:|---:|---:|---|
| v21-r1-a070-public-01.jsonl | scored | 22.8707% | 33 | 94 | No score inferred. |
| v22-c2-c1178-alpha1-public.jsonl | scored | 27.2871% | 100 | 91 | No score inferred. |
| v22-c2-c1178-alpha1-wpm-public.jsonl | scored | 31.0726% | 65 | 101 | No score inferred. |
| v22-c2-c720-alpha0.7-public.jsonl | scored | 24.9211% | 75 | 103 | No score inferred. |
| v22-c2-c720-alpha1-public.jsonl | scored | 27.4448% | 112 | 83 | No score inferred. |
| v22-c2-c960-alpha1-public.jsonl | scored | 26.9716% | 98 | 97 | No score inferred. |
| v22-c2-c240-alpha1-public.jsonl | unscored | 25.2366% | 93 | 71 | No score inferred. |
| v22-c2-c480-alpha1-public.jsonl | scored | 26.3407% | 103 | 78 | No score inferred. |
| v22-i22-alpha1-public.jsonl | scored | 25.3943% | 88 | 61 | No score inferred. |
| v22-r1-alpha1-public.jsonl | scored | 25.8675% | 38 | 83 | No score inferred. |
| v23-c2-c1178-alpha1-wpl-all-public.jsonl | scored | 39.9054% | 55 | 88 | No score inferred. |
| v23-c2-c1178-alpha1-wpl-public.jsonl | scored | 35.8044% | 59 | 101 | No score inferred. |
| v23-c2-c1178-alpha1-wpm-e6-public.jsonl | scored | 31.8612% | 60 | 104 | No score inferred. |
| v23-f3-seg1-alpha1-wpm-e4-public.jsonl | unscored | 34.0694% | 31 | 118 | No score inferred. |
| v23-f4-seg1-alpha1-wpm-e4-public.jsonl | unscored | 35.8044% | 39 | 111 | No score inferred. |
| v23-f5-c1646-alpha1-wpm-all-e6-public.jsonl | unscored | 58.6751% | 59 | 63 | No score inferred. |
| v23-f5-seg1-alpha1-wpl-e4-public.jsonl | unscored | 66.4038% | 56 | 69 | No score inferred. |
| v23-f5-seg1-alpha1-wpm-e4-public.jsonl | scored | 56.1514% | 64 | 64 | No score inferred. |
| v23-f5-seg1-c00001646-first-alpha1-wpl-e4-742ac441-public.jsonl | scored | 100.0% | 53 | 60 | No score inferred. |
| v24-f4-c00006188-final-alpha1-wpl-e4-742ac441-public.jsonl | unscored | 45.8991% | 34 | 95 | No score inferred. |
| v24-f4syn-c00006308-final-alpha1-wpl-e4-742ac441-public.jsonl | unscored | 45.1104% | 49 | 68 | No score inferred. |
| v24-f5-c1646-alpha1-wpl-low-lr-e6-public.jsonl | unscored | 73.1861% | 55 | 64 | No score inferred. |
| v24-soup-f4-f4s-c00006188-c00005904-final-alpha1-wpl-e4-742ac441-public.jsonl | unscored | 46.2145% | 32 | 93 | No score inferred. |

## v25.1 pairwise refresh 2026-11-14T22:19:53.369302+07:00

24 kit-valid paths; 24 distinct hashes; 276 symmetric pairs. Snapshot: `outputs/handoff/v22/C/analysis-public/public-pairwise-20261114T221953.json`. Transitions are BEST to candidate. Identity never implies score.

| File | Status | Identical to BEST | Empty | Final asks | Flags |
|---|---|---:|---:|---:|---|
| v21-r1-a070-public-01.jsonl | scored | 22.8707% | 33 | 94 | No score inferred. |
| v22-c2-c1178-alpha1-public.jsonl | scored | 27.2871% | 100 | 91 | No score inferred. |
| v22-c2-c1178-alpha1-wpm-public.jsonl | scored | 31.0726% | 65 | 101 | No score inferred. |
| v22-c2-c720-alpha0.7-public.jsonl | scored | 24.9211% | 75 | 103 | No score inferred. |
| v22-c2-c720-alpha1-public.jsonl | scored | 27.4448% | 112 | 83 | No score inferred. |
| v22-c2-c960-alpha1-public.jsonl | scored | 26.9716% | 98 | 97 | No score inferred. |
| v22-c2-c240-alpha1-public.jsonl | unscored | 25.2366% | 93 | 71 | No score inferred. |
| v22-c2-c480-alpha1-public.jsonl | scored | 26.3407% | 103 | 78 | No score inferred. |
| v22-i22-alpha1-public.jsonl | scored | 25.3943% | 88 | 61 | No score inferred. |
| v22-r1-alpha1-public.jsonl | scored | 25.8675% | 38 | 83 | No score inferred. |
| v23-c2-c1178-alpha1-wpl-all-public.jsonl | scored | 39.9054% | 55 | 88 | No score inferred. |
| v23-c2-c1178-alpha1-wpl-public.jsonl | scored | 35.8044% | 59 | 101 | No score inferred. |
| v23-c2-c1178-alpha1-wpm-e6-public.jsonl | scored | 31.8612% | 60 | 104 | No score inferred. |
| v23-f3-seg1-alpha1-wpm-e4-public.jsonl | unscored | 34.0694% | 31 | 118 | No score inferred. |
| v23-f4-seg1-alpha1-wpm-e4-public.jsonl | unscored | 35.8044% | 39 | 111 | No score inferred. |
| v23-f5-c1646-alpha1-wpm-all-e6-public.jsonl | unscored | 58.6751% | 59 | 63 | No score inferred. |
| v23-f5-seg1-alpha1-wpl-e4-public.jsonl | unscored | 66.4038% | 56 | 69 | No score inferred. |
| v23-f5-seg1-alpha1-wpm-e4-public.jsonl | scored | 56.1514% | 64 | 64 | No score inferred. |
| v23-f5-seg1-c00001646-first-alpha1-wpl-e4-742ac441-public.jsonl | scored | 100.0% | 53 | 60 | No score inferred. |
| v24-f4-c00006188-final-alpha1-wpl-e4-742ac441-public.jsonl | unscored | 45.8991% | 34 | 95 | No score inferred. |
| v24-f4-lr-half-c00002752-final-alpha1-wpl-e4-742ac441-public.jsonl | unscored | 46.3722% | 46 | 81 | No score inferred. |
| v24-f4syn-c00006308-final-alpha1-wpl-e4-742ac441-public.jsonl | unscored | 45.1104% | 49 | 68 | No score inferred. |
| v24-f5-c1646-alpha1-wpl-low-lr-e6-public.jsonl | unscored | 73.1861% | 55 | 64 | No score inferred. |
| v24-soup-f4-f4s-c00006188-c00005904-final-alpha1-wpl-e4-742ac441-public.jsonl | unscored | 46.2145% | 32 | 93 | No score inferred. |

## F4-lr-half full detail — 2026-11-14T22:23:27.777075+07:00

634 kit-valid rows;46 empty;81 final asks;46.3722% identical to BEST. Closest available training ancestor C2-c1178/W-PL all:61.5142%,55 empty. Immediate resumed c120 has no public file; relationship and training-plan hash are explicit in `outputs/handoff/v22/C/analysis-public/f4-lr-half-c2752-20261114.json`. All634 traces verified;24 above30s, maximum44.032267s on the source hardware. No near-duplicate or parent-empty regression flag. Complete matrix:24 files/276 pairs; no score inferred.

## v25.1 pairwise refresh 2026-11-14T22:38:57.306373+07:00

24 kit-valid paths; 24 distinct hashes; 276 symmetric pairs. Snapshot: `outputs/handoff/v22/C/analysis-public/public-pairwise-20261114T223857.json`. Transitions are BEST to candidate. Identity never implies score.

| File | Status | Identical to BEST | Empty | Final asks | Flags |
|---|---|---:|---:|---:|---|
| v21-r1-a070-public-01.jsonl | scored | 22.8707% | 33 | 94 | No score inferred. |
| v22-c2-c1178-alpha1-public.jsonl | scored | 27.2871% | 100 | 91 | No score inferred. |
| v22-c2-c1178-alpha1-wpm-public.jsonl | scored | 31.0726% | 65 | 101 | No score inferred. |
| v22-c2-c720-alpha0.7-public.jsonl | scored | 24.9211% | 75 | 103 | No score inferred. |
| v22-c2-c720-alpha1-public.jsonl | scored | 27.4448% | 112 | 83 | No score inferred. |
| v22-c2-c960-alpha1-public.jsonl | scored | 26.9716% | 98 | 97 | No score inferred. |
| v22-c2-c240-alpha1-public.jsonl | unscored | 25.2366% | 93 | 71 | No score inferred. |
| v22-c2-c480-alpha1-public.jsonl | scored | 26.3407% | 103 | 78 | No score inferred. |
| v22-i22-alpha1-public.jsonl | scored | 25.3943% | 88 | 61 | No score inferred. |
| v22-r1-alpha1-public.jsonl | scored | 25.8675% | 38 | 83 | No score inferred. |
| v23-c2-c1178-alpha1-wpl-all-public.jsonl | scored | 39.9054% | 55 | 88 | No score inferred. |
| v23-c2-c1178-alpha1-wpl-public.jsonl | scored | 35.8044% | 59 | 101 | No score inferred. |
| v23-c2-c1178-alpha1-wpm-e6-public.jsonl | scored | 31.8612% | 60 | 104 | No score inferred. |
| v23-f3-seg1-alpha1-wpm-e4-public.jsonl | unscored | 34.0694% | 31 | 118 | No score inferred. |
| v23-f4-seg1-alpha1-wpm-e4-public.jsonl | unscored | 35.8044% | 39 | 111 | No score inferred. |
| v23-f5-c1646-alpha1-wpm-all-e6-public.jsonl | unscored | 58.6751% | 59 | 63 | No score inferred. |
| v23-f5-seg1-alpha1-wpl-e4-public.jsonl | unscored | 66.4038% | 56 | 69 | No score inferred. |
| v23-f5-seg1-alpha1-wpm-e4-public.jsonl | scored | 56.1514% | 64 | 64 | No score inferred. |
| v23-f5-seg1-c00001646-first-alpha1-wpl-e4-742ac441-public.jsonl | scored | 100.0% | 53 | 60 | No score inferred. |
| v24-f4-c00006188-final-alpha1-wpl-e4-742ac441-public.jsonl | unscored | 45.8991% | 34 | 95 | No score inferred. |
| v24-f4-lr-half-c00002752-final-alpha1-wpl-e4-742ac441-public.jsonl | unscored | 46.3722% | 46 | 81 | No score inferred. |
| v24-f4syn-c00006308-final-alpha1-wpl-e4-742ac441-public.jsonl | unscored | 45.1104% | 49 | 68 | No score inferred. |
| v24-f5-c1646-alpha1-wpl-low-lr-e6-public.jsonl | unscored | 73.1861% | 55 | 64 | No score inferred. |
| v24-soup-f4-f4s-c00006188-c00005904-final-alpha1-wpl-e4-742ac441-public.jsonl | unscored | 46.2145% | 32 | 93 | No score inferred. |

## v25.1 pairwise refresh 2026-11-14T23:04:57.821808+07:00

24 kit-valid paths; 24 distinct hashes; 276 symmetric pairs. Snapshot: `outputs/handoff/v22/C/analysis-public/public-pairwise-20261114T230457.json`. Transitions are BEST to candidate. Identity never implies score.

| File | Status | Identical to BEST | Empty | Final asks | Flags |
|---|---|---:|---:|---:|---|
| v21-r1-a070-public-01.jsonl | scored | 22.8707% | 33 | 94 | No score inferred. |
| v22-c2-c1178-alpha1-public.jsonl | scored | 27.2871% | 100 | 91 | No score inferred. |
| v22-c2-c1178-alpha1-wpm-public.jsonl | scored | 31.0726% | 65 | 101 | No score inferred. |
| v22-c2-c720-alpha0.7-public.jsonl | scored | 24.9211% | 75 | 103 | No score inferred. |
| v22-c2-c720-alpha1-public.jsonl | scored | 27.4448% | 112 | 83 | No score inferred. |
| v22-c2-c960-alpha1-public.jsonl | scored | 26.9716% | 98 | 97 | No score inferred. |
| v22-c2-c240-alpha1-public.jsonl | unscored | 25.2366% | 93 | 71 | No score inferred. |
| v22-c2-c480-alpha1-public.jsonl | scored | 26.3407% | 103 | 78 | No score inferred. |
| v22-i22-alpha1-public.jsonl | scored | 25.3943% | 88 | 61 | No score inferred. |
| v22-r1-alpha1-public.jsonl | scored | 25.8675% | 38 | 83 | No score inferred. |
| v23-c2-c1178-alpha1-wpl-all-public.jsonl | scored | 39.9054% | 55 | 88 | No score inferred. |
| v23-c2-c1178-alpha1-wpl-public.jsonl | scored | 35.8044% | 59 | 101 | No score inferred. |
| v23-c2-c1178-alpha1-wpm-e6-public.jsonl | scored | 31.8612% | 60 | 104 | No score inferred. |
| v23-f3-seg1-alpha1-wpm-e4-public.jsonl | unscored | 34.0694% | 31 | 118 | No score inferred. |
| v23-f4-seg1-alpha1-wpm-e4-public.jsonl | unscored | 35.8044% | 39 | 111 | No score inferred. |
| v23-f5-c1646-alpha1-wpm-all-e6-public.jsonl | unscored | 58.6751% | 59 | 63 | No score inferred. |
| v23-f5-seg1-alpha1-wpl-e4-public.jsonl | unscored | 66.4038% | 56 | 69 | No score inferred. |
| v23-f5-seg1-alpha1-wpm-e4-public.jsonl | scored | 56.1514% | 64 | 64 | No score inferred. |
| v23-f5-seg1-c00001646-first-alpha1-wpl-e4-742ac441-public.jsonl | scored | 100.0% | 53 | 60 | No score inferred. |
| v24-f4-c00006188-final-alpha1-wpl-e4-742ac441-public.jsonl | unscored | 45.8991% | 34 | 95 | No score inferred. |
| v24-f4-lr-half-c00002752-final-alpha1-wpl-e4-742ac441-public.jsonl | unscored | 46.3722% | 46 | 81 | No score inferred. |
| v24-f4syn-c00006308-final-alpha1-wpl-e4-742ac441-public.jsonl | unscored | 45.1104% | 49 | 68 | No score inferred. |
| v24-f5-c1646-alpha1-wpl-low-lr-e6-public.jsonl | unscored | 73.1861% | 55 | 64 | No score inferred. |
| v24-soup-f4-f4s-c00006188-c00005904-final-alpha1-wpl-e4-742ac441-public.jsonl | unscored | 46.2145% | 32 | 93 | No score inferred. |

## v25.1 pairwise refresh 2026-11-14T23:32:58.224934+07:00

24 kit-valid paths; 24 distinct hashes; 276 symmetric pairs. Snapshot: `outputs/handoff/v22/C/analysis-public/public-pairwise-20261114T233258.json`. Transitions are BEST to candidate. Identity never implies score.

| File | Status | Identical to BEST | Empty | Final asks | Flags |
|---|---|---:|---:|---:|---|
| v21-r1-a070-public-01.jsonl | scored | 22.8707% | 33 | 94 | No score inferred. |
| v22-c2-c1178-alpha1-public.jsonl | scored | 27.2871% | 100 | 91 | No score inferred. |
| v22-c2-c1178-alpha1-wpm-public.jsonl | scored | 31.0726% | 65 | 101 | No score inferred. |
| v22-c2-c720-alpha0.7-public.jsonl | scored | 24.9211% | 75 | 103 | No score inferred. |
| v22-c2-c720-alpha1-public.jsonl | scored | 27.4448% | 112 | 83 | No score inferred. |
| v22-c2-c960-alpha1-public.jsonl | scored | 26.9716% | 98 | 97 | No score inferred. |
| v22-c2-c240-alpha1-public.jsonl | unscored | 25.2366% | 93 | 71 | No score inferred. |
| v22-c2-c480-alpha1-public.jsonl | scored | 26.3407% | 103 | 78 | No score inferred. |
| v22-i22-alpha1-public.jsonl | scored | 25.3943% | 88 | 61 | No score inferred. |
| v22-r1-alpha1-public.jsonl | scored | 25.8675% | 38 | 83 | No score inferred. |
| v23-c2-c1178-alpha1-wpl-all-public.jsonl | scored | 39.9054% | 55 | 88 | No score inferred. |
| v23-c2-c1178-alpha1-wpl-public.jsonl | scored | 35.8044% | 59 | 101 | No score inferred. |
| v23-c2-c1178-alpha1-wpm-e6-public.jsonl | scored | 31.8612% | 60 | 104 | No score inferred. |
| v23-f3-seg1-alpha1-wpm-e4-public.jsonl | unscored | 34.0694% | 31 | 118 | No score inferred. |
| v23-f4-seg1-alpha1-wpm-e4-public.jsonl | unscored | 35.8044% | 39 | 111 | No score inferred. |
| v23-f5-c1646-alpha1-wpm-all-e6-public.jsonl | unscored | 58.6751% | 59 | 63 | No score inferred. |
| v23-f5-seg1-alpha1-wpl-e4-public.jsonl | unscored | 66.4038% | 56 | 69 | No score inferred. |
| v23-f5-seg1-alpha1-wpm-e4-public.jsonl | scored | 56.1514% | 64 | 64 | No score inferred. |
| v23-f5-seg1-c00001646-first-alpha1-wpl-e4-742ac441-public.jsonl | scored | 100.0% | 53 | 60 | No score inferred. |
| v24-f4-c00006188-final-alpha1-wpl-e4-742ac441-public.jsonl | unscored | 45.8991% | 34 | 95 | No score inferred. |
| v24-f4-lr-half-c00002752-final-alpha1-wpl-e4-742ac441-public.jsonl | unscored | 46.3722% | 46 | 81 | No score inferred. |
| v24-f4syn-c00006308-final-alpha1-wpl-e4-742ac441-public.jsonl | unscored | 45.1104% | 49 | 68 | No score inferred. |
| v24-f5-c1646-alpha1-wpl-low-lr-e6-public.jsonl | unscored | 73.1861% | 55 | 64 | No score inferred. |
| v24-soup-f4-f4s-c00006188-c00005904-final-alpha1-wpl-e4-742ac441-public.jsonl | unscored | 46.2145% | 32 | 93 | No score inferred. |

## v25.1 pairwise refresh 2026-11-14T23:50:56.465139+07:00

24 kit-valid paths; 24 distinct hashes; 276 symmetric pairs. Snapshot: `outputs/handoff/v22/C/analysis-public/public-pairwise-20261114T235056.json`. Transitions are BEST to candidate. Identity never implies score.

| File | Status | Identical to BEST | Empty | Final asks | Flags |
|---|---|---:|---:|---:|---|
| v21-r1-a070-public-01.jsonl | scored | 22.8707% | 33 | 94 | No score inferred. |
| v22-c2-c1178-alpha1-public.jsonl | scored | 27.2871% | 100 | 91 | No score inferred. |
| v22-c2-c1178-alpha1-wpm-public.jsonl | scored | 31.0726% | 65 | 101 | No score inferred. |
| v22-c2-c720-alpha0.7-public.jsonl | scored | 24.9211% | 75 | 103 | No score inferred. |
| v22-c2-c720-alpha1-public.jsonl | scored | 27.4448% | 112 | 83 | No score inferred. |
| v22-c2-c960-alpha1-public.jsonl | scored | 26.9716% | 98 | 97 | No score inferred. |
| v22-c2-c240-alpha1-public.jsonl | unscored | 25.2366% | 93 | 71 | No score inferred. |
| v22-c2-c480-alpha1-public.jsonl | scored | 26.3407% | 103 | 78 | No score inferred. |
| v22-i22-alpha1-public.jsonl | scored | 25.3943% | 88 | 61 | No score inferred. |
| v22-r1-alpha1-public.jsonl | scored | 25.8675% | 38 | 83 | No score inferred. |
| v23-c2-c1178-alpha1-wpl-all-public.jsonl | scored | 39.9054% | 55 | 88 | No score inferred. |
| v23-c2-c1178-alpha1-wpl-public.jsonl | scored | 35.8044% | 59 | 101 | No score inferred. |
| v23-c2-c1178-alpha1-wpm-e6-public.jsonl | scored | 31.8612% | 60 | 104 | No score inferred. |
| v23-f3-seg1-alpha1-wpm-e4-public.jsonl | unscored | 34.0694% | 31 | 118 | No score inferred. |
| v23-f4-seg1-alpha1-wpm-e4-public.jsonl | unscored | 35.8044% | 39 | 111 | No score inferred. |
| v23-f5-c1646-alpha1-wpm-all-e6-public.jsonl | unscored | 58.6751% | 59 | 63 | No score inferred. |
| v23-f5-seg1-alpha1-wpl-e4-public.jsonl | unscored | 66.4038% | 56 | 69 | No score inferred. |
| v23-f5-seg1-alpha1-wpm-e4-public.jsonl | scored | 56.1514% | 64 | 64 | No score inferred. |
| v23-f5-seg1-c00001646-first-alpha1-wpl-e4-742ac441-public.jsonl | scored | 100.0% | 53 | 60 | No score inferred. |
| v24-f4-c00006188-final-alpha1-wpl-e4-742ac441-public.jsonl | unscored | 45.8991% | 34 | 95 | No score inferred. |
| v24-f4-lr-half-c00002752-final-alpha1-wpl-e4-742ac441-public.jsonl | unscored | 46.3722% | 46 | 81 | No score inferred. |
| v24-f4syn-c00006308-final-alpha1-wpl-e4-742ac441-public.jsonl | unscored | 45.1104% | 49 | 68 | No score inferred. |
| v24-f5-c1646-alpha1-wpl-low-lr-e6-public.jsonl | unscored | 73.1861% | 55 | 64 | No score inferred. |
| v24-soup-f4-f4s-c00006188-c00005904-final-alpha1-wpl-e4-742ac441-public.jsonl | unscored | 46.2145% | 32 | 93 | No score inferred. |

## v25.1 pairwise refresh 2026-11-15T00:06:17.772064+07:00

24 kit-valid paths; 24 distinct hashes; 276 symmetric pairs. Snapshot: `outputs/handoff/v22/C/analysis-public/public-pairwise-20261115T000617.json`. Transitions are BEST to candidate. Identity never implies score.

| File | Status | Identical to BEST | Empty | Final asks | Flags |
|---|---|---:|---:|---:|---|
| v21-r1-a070-public-01.jsonl | scored | 22.8707% | 33 | 94 | No score inferred. |
| v22-c2-c1178-alpha1-public.jsonl | scored | 27.2871% | 100 | 91 | No score inferred. |
| v22-c2-c1178-alpha1-wpm-public.jsonl | scored | 31.0726% | 65 | 101 | No score inferred. |
| v22-c2-c720-alpha0.7-public.jsonl | scored | 24.9211% | 75 | 103 | No score inferred. |
| v22-c2-c720-alpha1-public.jsonl | scored | 27.4448% | 112 | 83 | No score inferred. |
| v22-c2-c960-alpha1-public.jsonl | scored | 26.9716% | 98 | 97 | No score inferred. |
| v22-c2-c240-alpha1-public.jsonl | unscored | 25.2366% | 93 | 71 | No score inferred. |
| v22-c2-c480-alpha1-public.jsonl | scored | 26.3407% | 103 | 78 | No score inferred. |
| v22-i22-alpha1-public.jsonl | scored | 25.3943% | 88 | 61 | No score inferred. |
| v22-r1-alpha1-public.jsonl | scored | 25.8675% | 38 | 83 | No score inferred. |
| v23-c2-c1178-alpha1-wpl-all-public.jsonl | scored | 39.9054% | 55 | 88 | No score inferred. |
| v23-c2-c1178-alpha1-wpl-public.jsonl | scored | 35.8044% | 59 | 101 | No score inferred. |
| v23-c2-c1178-alpha1-wpm-e6-public.jsonl | scored | 31.8612% | 60 | 104 | No score inferred. |
| v23-f3-seg1-alpha1-wpm-e4-public.jsonl | unscored | 34.0694% | 31 | 118 | No score inferred. |
| v23-f4-seg1-alpha1-wpm-e4-public.jsonl | unscored | 35.8044% | 39 | 111 | No score inferred. |
| v23-f5-c1646-alpha1-wpm-all-e6-public.jsonl | unscored | 58.6751% | 59 | 63 | No score inferred. |
| v23-f5-seg1-alpha1-wpl-e4-public.jsonl | unscored | 66.4038% | 56 | 69 | No score inferred. |
| v23-f5-seg1-alpha1-wpm-e4-public.jsonl | scored | 56.1514% | 64 | 64 | No score inferred. |
| v23-f5-seg1-c00001646-first-alpha1-wpl-e4-742ac441-public.jsonl | scored | 100.0% | 53 | 60 | No score inferred. |
| v24-f4-c00006188-final-alpha1-wpl-e4-742ac441-public.jsonl | scored | 45.8991% | 34 | 95 | No score inferred. |
| v24-f4-lr-half-c00002752-final-alpha1-wpl-e4-742ac441-public.jsonl | unscored | 46.3722% | 46 | 81 | No score inferred. |
| v24-f4syn-c00006308-final-alpha1-wpl-e4-742ac441-public.jsonl | scored | 45.1104% | 49 | 68 | No score inferred. |
| v24-f5-c1646-alpha1-wpl-low-lr-e6-public.jsonl | unscored | 73.1861% | 55 | 64 | No score inferred. |
| v24-soup-f4-f4s-c00006188-c00005904-final-alpha1-wpl-e4-742ac441-public.jsonl | unscored | 46.2145% | 32 | 93 | No score inferred. |

## v25.1 pairwise refresh 2026-11-15T00:11:51.954102+07:00

24 kit-valid paths; 24 distinct hashes; 276 symmetric pairs. Snapshot: `outputs/handoff/v22/C/analysis-public/public-pairwise-20261115T001151.json`. Transitions are BEST to candidate. Identity never implies score.

| File | Status | Identical to BEST | Empty | Final asks | Flags |
|---|---|---:|---:|---:|---|
| v21-r1-a070-public-01.jsonl | scored | 24.1325% | 33 | 94 | No score inferred. |
| v22-c2-c1178-alpha1-public.jsonl | scored | 29.3375% | 100 | 91 | No score inferred. |
| v22-c2-c1178-alpha1-wpm-public.jsonl | scored | 34.0694% | 65 | 101 | No score inferred. |
| v22-c2-c720-alpha0.7-public.jsonl | scored | 25.5521% | 75 | 103 | No score inferred. |
| v22-c2-c720-alpha1-public.jsonl | scored | 28.3912% | 112 | 83 | No score inferred. |
| v22-c2-c960-alpha1-public.jsonl | scored | 29.1798% | 98 | 97 | No score inferred. |
| v22-c2-c240-alpha1-public.jsonl | unscored | 24.7634% | 93 | 71 | No score inferred. |
| v22-c2-c480-alpha1-public.jsonl | scored | 26.0252% | 103 | 78 | No score inferred. |
| v22-i22-alpha1-public.jsonl | scored | 24.6057% | 88 | 61 | No score inferred. |
| v22-r1-alpha1-public.jsonl | scored | 26.0252% | 38 | 83 | No score inferred. |
| v23-c2-c1178-alpha1-wpl-all-public.jsonl | scored | 49.3691% | 55 | 88 | No score inferred. |
| v23-c2-c1178-alpha1-wpl-public.jsonl | scored | 40.3785% | 59 | 101 | No score inferred. |
| v23-c2-c1178-alpha1-wpm-e6-public.jsonl | scored | 36.2776% | 60 | 104 | No score inferred. |
| v23-f3-seg1-alpha1-wpm-e4-public.jsonl | unscored | 41.0095% | 31 | 118 | No score inferred. |
| v23-f4-seg1-alpha1-wpm-e4-public.jsonl | unscored | 42.5868% | 39 | 111 | No score inferred. |
| v23-f5-c1646-alpha1-wpm-all-e6-public.jsonl | unscored | 36.9085% | 59 | 63 | No score inferred. |
| v23-f5-seg1-alpha1-wpl-e4-public.jsonl | unscored | 40.694% | 56 | 69 | No score inferred. |
| v23-f5-seg1-alpha1-wpm-e4-public.jsonl | scored | 36.5931% | 64 | 64 | No score inferred. |
| v23-f5-seg1-c00001646-first-alpha1-wpl-e4-742ac441-public.jsonl | scored | 45.8991% | 53 | 60 | No score inferred. |
| v24-f4-c00006188-final-alpha1-wpl-e4-742ac441-public.jsonl | scored | 100.0% | 34 | 95 | No score inferred. |
| v24-f4-lr-half-c00002752-final-alpha1-wpl-e4-742ac441-public.jsonl | unscored | 58.2019% | 46 | 81 | No score inferred. |
| v24-f4syn-c00006308-final-alpha1-wpl-e4-742ac441-public.jsonl | scored | 55.9937% | 49 | 68 | No score inferred. |
| v24-f5-c1646-alpha1-wpl-low-lr-e6-public.jsonl | unscored | 41.4826% | 55 | 64 | No score inferred. |
| v24-soup-f4-f4s-c00006188-c00005904-final-alpha1-wpl-e4-742ac441-public.jsonl | unscored | 71.6088% | 32 | 93 | No score inferred. |

## v25.1 pairwise refresh 2026-11-15T00:16:00.703194+07:00

25 kit-valid paths; 25 distinct hashes; 300 symmetric pairs. Snapshot: `outputs/handoff/v22/C/analysis-public/public-pairwise-20261115T001600.json`. Transitions are BEST to candidate. Identity never implies score.

| File | Status | Identical to BEST | Empty | Final asks | Flags |
|---|---|---:|---:|---:|---|
| v21-r1-a070-public-01.jsonl | scored | 24.1325% | 33 | 94 | No score inferred. |
| v22-c2-c1178-alpha1-public.jsonl | scored | 29.3375% | 100 | 91 | No score inferred. |
| v22-c2-c1178-alpha1-wpm-public.jsonl | scored | 34.0694% | 65 | 101 | No score inferred. |
| v22-c2-c720-alpha0.7-public.jsonl | scored | 25.5521% | 75 | 103 | No score inferred. |
| v22-c2-c720-alpha1-public.jsonl | scored | 28.3912% | 112 | 83 | No score inferred. |
| v22-c2-c960-alpha1-public.jsonl | scored | 29.1798% | 98 | 97 | No score inferred. |
| v22-c2-c240-alpha1-public.jsonl | unscored | 24.7634% | 93 | 71 | No score inferred. |
| v22-c2-c480-alpha1-public.jsonl | scored | 26.0252% | 103 | 78 | No score inferred. |
| v22-i22-alpha1-public.jsonl | scored | 24.6057% | 88 | 61 | No score inferred. |
| v22-r1-alpha1-public.jsonl | scored | 26.0252% | 38 | 83 | No score inferred. |
| v23-c2-c1178-alpha1-wpl-all-public.jsonl | scored | 49.3691% | 55 | 88 | No score inferred. |
| v23-c2-c1178-alpha1-wpl-public.jsonl | scored | 40.3785% | 59 | 101 | No score inferred. |
| v23-c2-c1178-alpha1-wpm-e6-public.jsonl | scored | 36.2776% | 60 | 104 | No score inferred. |
| v23-f3-seg1-alpha1-wpm-e4-public.jsonl | unscored | 41.0095% | 31 | 118 | No score inferred. |
| v23-f4-seg1-alpha1-wpm-e4-public.jsonl | unscored | 42.5868% | 39 | 111 | No score inferred. |
| v23-f5-c1646-alpha1-wpm-all-e6-public.jsonl | unscored | 36.9085% | 59 | 63 | No score inferred. |
| v23-f5-seg1-alpha1-wpl-e4-public.jsonl | unscored | 40.694% | 56 | 69 | No score inferred. |
| v23-f5-seg1-alpha1-wpm-e4-public.jsonl | scored | 36.5931% | 64 | 64 | No score inferred. |
| v23-f5-seg1-c00001646-first-alpha1-wpl-e4-742ac441-public.jsonl | scored | 45.8991% | 53 | 60 | No score inferred. |
| v24-f4-c00006188-final-alpha1-wpl-e4-742ac441-public.jsonl | scored | 100.0% | 34 | 95 | No score inferred. |
| v24-f4-lr-half-c00002752-final-alpha1-wpl-e4-742ac441-public.jsonl | unscored | 58.2019% | 46 | 81 | No score inferred. |
| v24-f4syn-c00006308-final-alpha1-wpl-e4-742ac441-public.jsonl | scored | 55.9937% | 49 | 68 | No score inferred. |
| v24-f5-c00004554-final-alpha1-wpl-e4-742ac441-public.jsonl | unscored | 49.2114% | 32 | 92 | No score inferred. |
| v24-f5-c1646-alpha1-wpl-low-lr-e6-public.jsonl | unscored | 41.4826% | 55 | 64 | No score inferred. |
| v24-soup-f4-f4s-c00006188-c00005904-final-alpha1-wpl-e4-742ac441-public.jsonl | unscored | 71.6088% | 32 | 93 | No score inferred. |

## BEST reference and new F5 file verified 2026-11-15T00:17:30.031630+07:00

Current reference: F4-final, SHA256 `739e6c3e5a6429e3451946691cee584a87aa0c8857b3c406b1b45983bcf9a3fb`, explicit user score54.46 from A. F4 and F4syn are scored;16 scored and9 unscored hashes. All625 matrix cells,75 transition groups and25 duplicate sets independently pass. F5-final:49.2114% identical to BEST,44.0063% to its earlier scored checkpoint;32 empty,92 final asks,21 traces over30 seconds. No duplicate or empty-count regression flag. Prior named BEST comparisons: `outputs/handoff/v22/C/analysis-public/public-pairwise-20261115T000617.json`. Verification: `outputs/handoff/v22/C/analysis-public/v251-best-refresh-verification-20261115T001730.json`. No score inferred.

## v25.1 pairwise refresh 2026-11-15T00:20:58.874858+07:00

25 kit-valid paths; 25 distinct hashes; 300 symmetric pairs. Snapshot: `outputs/handoff/v22/C/analysis-public/public-pairwise-20261115T002058.json`. Transitions are BEST to candidate. Identity never implies score.

| File | Status | Identical to BEST | Empty | Final asks | Flags |
|---|---|---:|---:|---:|---|
| v21-r1-a070-public-01.jsonl | scored | 24.1325% | 33 | 94 | No score inferred. |
| v22-c2-c1178-alpha1-public.jsonl | scored | 29.3375% | 100 | 91 | No score inferred. |
| v22-c2-c1178-alpha1-wpm-public.jsonl | scored | 34.0694% | 65 | 101 | No score inferred. |
| v22-c2-c720-alpha0.7-public.jsonl | scored | 25.5521% | 75 | 103 | No score inferred. |
| v22-c2-c720-alpha1-public.jsonl | scored | 28.3912% | 112 | 83 | No score inferred. |
| v22-c2-c960-alpha1-public.jsonl | scored | 29.1798% | 98 | 97 | No score inferred. |
| v22-c2-c240-alpha1-public.jsonl | unscored | 24.7634% | 93 | 71 | No score inferred. |
| v22-c2-c480-alpha1-public.jsonl | scored | 26.0252% | 103 | 78 | No score inferred. |
| v22-i22-alpha1-public.jsonl | scored | 24.6057% | 88 | 61 | No score inferred. |
| v22-r1-alpha1-public.jsonl | scored | 26.0252% | 38 | 83 | No score inferred. |
| v23-c2-c1178-alpha1-wpl-all-public.jsonl | scored | 49.3691% | 55 | 88 | No score inferred. |
| v23-c2-c1178-alpha1-wpl-public.jsonl | scored | 40.3785% | 59 | 101 | No score inferred. |
| v23-c2-c1178-alpha1-wpm-e6-public.jsonl | scored | 36.2776% | 60 | 104 | No score inferred. |
| v23-f3-seg1-alpha1-wpm-e4-public.jsonl | unscored | 41.0095% | 31 | 118 | No score inferred. |
| v23-f4-seg1-alpha1-wpm-e4-public.jsonl | unscored | 42.5868% | 39 | 111 | No score inferred. |
| v23-f5-c1646-alpha1-wpm-all-e6-public.jsonl | unscored | 36.9085% | 59 | 63 | No score inferred. |
| v23-f5-seg1-alpha1-wpl-e4-public.jsonl | unscored | 40.694% | 56 | 69 | No score inferred. |
| v23-f5-seg1-alpha1-wpm-e4-public.jsonl | scored | 36.5931% | 64 | 64 | No score inferred. |
| v23-f5-seg1-c00001646-first-alpha1-wpl-e4-742ac441-public.jsonl | scored | 45.8991% | 53 | 60 | No score inferred. |
| v24-f4-c00006188-final-alpha1-wpl-e4-742ac441-public.jsonl | scored | 100.0% | 34 | 95 | No score inferred. |
| v24-f4-lr-half-c00002752-final-alpha1-wpl-e4-742ac441-public.jsonl | unscored | 58.2019% | 46 | 81 | No score inferred. |
| v24-f4syn-c00006308-final-alpha1-wpl-e4-742ac441-public.jsonl | scored | 55.9937% | 49 | 68 | No score inferred. |
| v24-f5-c00004554-final-alpha1-wpl-e4-742ac441-public.jsonl | scored | 49.2114% | 32 | 92 | No score inferred. |
| v24-f5-c1646-alpha1-wpl-low-lr-e6-public.jsonl | unscored | 41.4826% | 55 | 64 | No score inferred. |
| v24-soup-f4-f4s-c00006188-c00005904-final-alpha1-wpl-e4-742ac441-public.jsonl | unscored | 71.6088% | 32 | 93 | No score inferred. |
