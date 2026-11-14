# Lane D K-P1 measurement

The paired untouched Qwen3-4B-Instruct-2507 pilot fails the preregistered gate. On 152 fixed train-development sources with gold text, tool cards score 23.1595 versus 24.0132 without cards, a loss of 0.8537 points. The required gain was at least 3.0 points with at most five additional empty predictions.

| Condition | Score | Empty | Timeouts at 50 seconds | T4 samples over 30 seconds |
|---|---:|---:|---:|---:|
| Organiser descriptions | 24.0132 | 37 | 3 | 16 |
| Pilot cards | 23.1595 | 37 | 5 | 16 |

Both panels contain all 152 sources, zero execution errors, and verified input, base-model and card pins. Scoring replayed actual calls locally in ToolEnv. Labels and final states stayed on the Mac. The run consumed 0.7838 account GPU hours within its 1.5-hour cap.

K0, K-P2, K1 training and the cards Sunday wave are closed without launches. KB remains independently authorized by the user's from-base request. R sampling continues without cards. This measurement evaluates the preregistered pilot card subset, not the frozen full-card artifact; it does not establish a public score or predict KB quality.

Evidence: outputs/kaggle/v25d-kp1-01/score/report.json, details.json and error-types.json, with the immutable collection receipt in the sibling collected directory.
