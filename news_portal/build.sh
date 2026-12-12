#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
export DEBUG=false
if [[ -z "${RENDER_EXTERNAL_HOSTNAME:-}" && -z "${ALLOWED_HOSTS:-}" ]]; then
  echo 'Set RENDER_EXTERNAL_HOSTNAME or ALLOWED_HOSTS for the deployment.' >&2
  exit 1
fi
python -m pip install -r requirement.txt
python -m pip check
python manage.py check --deploy --fail-level ERROR
python manage.py collectstatic --noinput
# Only the PostgreSQL configuration can reach this step.
python manage.py migrate --noinput
