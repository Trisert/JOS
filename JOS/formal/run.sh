#!/bin/sh
# Run the TLA+ suite for the OBSW mode machine.
#
#   ./run.sh                 # pinned everystate 0.4.13 from package-lock.json
#   ./run.sh --format human  # one line per check, for a terminal
#   EVERYSTATE_BIN="node /path/to/everystate.mjs" ./run.sh   # local checkout
#
# The first run installs everystate@0.4.13 via `npm ci`, which verifies the
# lockfile integrity hash before running. Exit status: 0 every check ended as
# expected, 1 one did not, 2 the suite could not be run. "As expected"
# includes the four checks that are expected to find a counterexample: see
# suite.json and README.md.
set -eu

DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
cd "$DIR"

if [ -n "${EVERYSTATE_BIN:-}" ]; then
    # shellcheck disable=SC2086
    exec $EVERYSTATE_BIN test suite.json "$@"
fi

if [ ! -x node_modules/.bin/everystate ]; then
    npm ci --ignore-scripts --no-audit --no-fund --silent
fi

exec node_modules/.bin/everystate test suite.json "$@"
