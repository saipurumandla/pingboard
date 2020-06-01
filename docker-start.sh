#!/bin/sh
set -e
flask db upgrade
exec gunicorn -w 2 -b 0.0.0.0:8000 wsgi:app
