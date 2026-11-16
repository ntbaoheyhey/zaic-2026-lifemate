#!/bin/sh
set -eu
cd /code
LIFEMATE_JUPYTER_PASSWORD_HASH="$(python -c 'from jupyter_server.auth import passwd; print(passwd("zac2026"))')"
exec jupyter lab --port 9777 --ip 0.0.0.0 --IdentityProvider.token=zac2026 --PasswordIdentityProvider.hashed_password="$LIFEMATE_JUPYTER_PASSWORD_HASH" --allow-root --no-browser --ServerApp.root_dir=/code
