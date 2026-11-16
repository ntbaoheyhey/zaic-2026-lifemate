#!/bin/bash
set -u
mkdir -p /result
python /code/package/scripts/v22_release_entrypoint.py "$@" 2>&1 | tee -a /result/predict.log
status=${PIPESTATUS[0]}
echo "{\"entrypoint_exit\": $status}" | tee -a /result/predict.log
if [ "$#" -eq 0 ]; then
  python /code/package/scripts/ensure_submission.py --data "${LIFEMATE_DATA_ROOT:-/data}" --output /result/submission.jsonl 2>&1 | tee -a /result/predict.log
  exit ${PIPESTATUS[0]}
fi
exit $status
