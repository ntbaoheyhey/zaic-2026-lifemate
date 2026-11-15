# S1 CPU smoke: diagnosed VM memory failure

The second CPU smoke attempt completed on 15 November 2026 at 06:26 VN.
It ran the exact repaired S1 image on the original first three public inputs,
without networking, under amd64 emulation and the 7,200-second CPU-only watchdog.
The production 30-second hard and 27-second internal deadlines remain unchanged.

Two samples completed without errors. The middle sample's worker exited after
664.233 seconds; no sample reached the CPU watchdog. The three elapsed times
were 569.451, 664.233 and 541.913 seconds. These are CPU smoke observations and
do not measure GPU production latency or a score.

The live container cgroup recorded one OOM kill and a 28,983,955,456-byte memory
peak with the Docker VM configured for 28 GiB RAM and 4 GiB swap. Its terminal
state reported OOMKilled=true despite an outer exit code of zero. The existing
smoke gates correctly rejected the run, so export remained blocked.

The continuation restored the original VM settings and stopped. All outputs,
logs, the terminal inspect record and restoration receipt were retained under
`outputs/release/v24-solution1-c21-013/cpu-smoke-memory-retry/attempt2/` with a
file-hash preservation manifest. The stopped container was renamed with the
`-oom28g` suffix. The shared results log contains one failed measurement.

The diagnosed third CPU attempt started at 06:34 VN with 32 GiB RAM and 8 GiB
swap. Live VM memory and swap were verified before loading the models. It reuses
the same image, original three inputs, watchdog and validation gates; it makes
no inference, weight or GPU qualification changes. Its continuation restores
the original settings even on failure, then permits export/load/checksums and
the C handoff only if the smoke passes. At this record's time the attempt is
running: no verified tar, B11/B12 DONE, or independent C GO is claimed.

The third attempt passed at 07:05 VN: all three original inputs completed
without execution errors or timeouts, and the kit checked three lines with
zero schema errors. Elapsed times were 579.963, 691.132 and 545.726 seconds.
The original VM settings were restored at 07:05:43 and independently checked
against both the settings file and live Docker memory. One PASS measurement
and its exact smoke/restoration receipt hashes were recorded on the shared bus.
The previous failed evidence remains unchanged. The existing continuation has
advanced to export; archive integrity, same-image reload, checksums and the
independent C tar verdict remain separate gates.
