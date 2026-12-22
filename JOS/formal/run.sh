#!/bin/sh
# Run the TLA+ suite for the OBSW mode machine.
#
#   ./run.sh                 # everystate 0.4.13 via npm ci (Node >=20)
#   ./run.sh --format human  # one line per check, for a terminal
#   EVERYSTATE_BIN="node /path/to/everystate.mjs" ./run.sh   # local checkout
#
# Every run reinstalls everystate@0.4.13 with `npm ci`, which verifies the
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

npm ci --ignore-scripts --no-audit --no-fund --silent
exec node_modules/.bin/everystate test suite.json "$@"
