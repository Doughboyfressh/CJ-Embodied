#!/bin/sh
# Keep every journal relative to the caller, including paths with spaces.
set -eu
project=$(CDPATH= cd -P "$(dirname -- "$0")" && pwd)
exec python3 -I "$project/cj/host/cli.py" "$@"
