#!/bin/sh
set -eu
exec python /code/package/scripts/v22_release_entrypoint.py "$@"
