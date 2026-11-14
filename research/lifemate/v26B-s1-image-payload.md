# S1 image payload correction

The corrected S1 source passed full P50/P30/notebook qualification on 15 November
at 05:48 VN. Its first final-image CPU smoke stopped before model loading because
the image lacked the Dockerfile already pinned by the sealed release manifest.
The original Dockerfile copied the runtime requirements, package, entrypoints,
training dossier and qualification receipts, but omitted its own file.

A complete image audit found exactly this one omission among 1,613 source pins.
The image's release manifest was unchanged. The failed image, stopped container,
logs and receipts were preserved; the temporary Docker VM settings were restored.

The correction adds one layer containing the exact, already-qualified Dockerfile
bytes. It keeps the original image layers as its prefix and preserves every image
environment setting, entrypoint, command, working directory and label. The sealed
source manifest, inference code, model weights and GPU qualification are unchanged.
No GPU run, inference edit or qualification exception was introduced.

The repaired image independently passed all 1,613 source hashes and all 16 model
file hashes with networking disabled. Its release SHA256 is unchanged. The final
image runtime check also passed: PyTorch 2.11.0 with CUDA 13.0 and compiled sm_120,
plus JupyterLab and both entrypoints. This does not measure RTX 5090 execution.

The only continuation resumes the unchanged runtime, three-sample CPU smoke,
VM restoration, archive export/reload and handoff operations. The earlier
full-634 review, seal and build are retained rather than repeated. CPU smoke,
verified tar and independent C GO were still pending when this note was written.

Evidence is in the corrected S1 release's `image-payload-repair/` directory:
the build recipe and exact copied file, original-image receipt, failed CPU smoke,
complete payload validation and continuation receipt. The frozen Dockerfile is
kept as qualified; reproducing the corrected image also requires this recorded
one-file packaging layer. Future release preparation must copy its own pinned
Dockerfile before source freeze.
