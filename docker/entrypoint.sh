#!/bin/sh
# Only for development: the production image starts Gunicorn directly.
set -e

pip install --editable .[dev]

echo "Applying database migrations..."
manage migrate --noinput

exec "$@"
