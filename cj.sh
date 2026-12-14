#!/bin/sh
# Keep profile paths relative to the caller, even outside the checkout.
set -eu
root=$(CDPATH= cd -P "$(dirname -- "$0")" && pwd)
exec python3 -I "$root/cj/cli.py" "$@"
