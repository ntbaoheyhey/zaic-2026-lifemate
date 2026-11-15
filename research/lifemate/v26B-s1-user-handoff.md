# S1 independent GO and user handoff

C issued GO for the exact corrected S1 archive on Sunday 15 November 2026 at
07:36 VN. B rehashed the archive at 07:38 and delivered it in the current chat
before the 09:00 deadline, including its path, size, MD5 and parity evidence.
B12 is complete; the user's Sunday portal test outcome remains pending.

- Archive: `outputs/release/v24-solution1-c21-013/zac2026_lifemate_v24_s1.tar.gz`.
- Bytes: 15,754,351,656; size: 14.672383346 GiB.
- MD5: `d9be8e28d740fe2d6fcf4d453f9353b1`.
- SHA256: `f361d255cace1e2d87a03b041c6eafd4045d06c3e922248e1f7cb79a0400097f`.
- Source: `2eba07d51ea6ad5e8528e99ea52b01b37bf7e0ba`.
- C review: `outputs/handoff/v22/C/v26B-s1-tar-final-review.json`, SHA256
  `33c941182eb56dfd61f36f73a2dc85c749a15bdf6bb9c3eb720cf3ce91dddfb8`.

P50 matches 634/634 research predictions. P30 has 595 identical outputs and 39
independently verified deadline prefixes, with no unexplained differences.
Notebook predictions match 317/317; the exact-image offline CPU smoke passes
3/3. No RTX 5090 timing or separately scored production P30 accuracy is claimed.

The user was advised to use Sunday's one Docker test for the safety package and
an organiser-machine execution check; Monday has one test for the final image.
The user uploads and submits. Any reported organiser failure takes priority.

Sealed bytes and B11 evidence remain unchanged. `S1-DELIVERY.md` is an addendum
to the preserved pre-GO `SUBMIT.md`; `s1-user-handoff.json` and `v24B-B12.done`
record delivery. B20 preparation continues from S1. D's actual controller freeze
and default config are still pending; no final source or GPU proof is claimed.
