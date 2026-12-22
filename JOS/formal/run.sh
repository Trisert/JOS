#!/bin/sh
# Run the TLA+ suite for the OBSW mode machine.
#
#   ./run.sh                 # pinned everystate 0.4.13 through npx
#   ./run.sh --format human  # one line per check, for a terminal
#   EVERYSTATE_BIN="node /path/to/everystate.mjs" ./run.sh   # local checkout
#
# Exit status: 0 every check ended as expected, 1 one did not, 2 the suite
# could not be run. "As expected" includes the four checks that are expected
# to find a counterexample: see suite.json and README.md.
set -eu

EVERYSTATE_VERSION=0.4.13
DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
cd "$DIR"

if [ -n "${EVERYSTATE_BIN:-}" ]; then
    # shellcheck disable=SC2086
    exec $EVERYSTATE_BIN test suite.json "$@"
fi

exec npx --yes "everystate@${EVERYSTATE_VERSION}" test suite.json "$@"
