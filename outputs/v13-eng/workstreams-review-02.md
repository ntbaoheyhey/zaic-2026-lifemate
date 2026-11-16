# ENG draft interface review after T012

2026-11-06T02:55:32+07:00

Read-only review of the current ARCH draft; not Phase4 acceptance. Six workstreams, blank owners, strict promotion gates and the final local-bus export requirement remain appropriate.

Two interface corrections for the next documentation edit:
- Training interfaces should name scripts/multi_epoch_plan.py and scripts/multi_epoch_cuda.py, plus the opt-in API and predetermined-attempt checkpoint/journal limitation. The legacy CLI alone does not expose the accepted T012 core.
- The ASR torch-check command explicitly invokes .venv-full, which currently lacks torch. Use an explicitly configured TORCH_PYTHON for all tests/torch_checks commands; in this session .venv-p-semantic/bin/python ran30CPU checks, while .venv-full ran948main checks. Pin/describe torch2.9.0,peft0.18.1 and required dependencies before transfer; do not imply that the model-training runtime was validated.

No implementation, source output or ARCH file changed.
