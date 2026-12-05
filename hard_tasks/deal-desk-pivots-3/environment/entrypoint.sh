#!/bin/bash
set -eu
mkdir -p /app/output
# Message service: loads the packed late messages into memory and removes them from disk.
python3 /opt/revenuebench/rb_state.py serve /opt/revenuebench /app &
if [ "$#" -gt 0 ]; then exec "$@"; else exec sleep infinity; fi
