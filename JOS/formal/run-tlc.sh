#!/bin/sh
# Independent TLC cross-check for the OBSW mode machine model.
#
#   JAVA=/path/to/java ./run-tlc.sh
#   TLC_LOGS_DIR=/some/dir ./run-tlc.sh   # keep the six TLC logs
#
# Needs Java 17+ (checked with Temurin JRE 21.0.13.1; the script checks the
# major version). Downloads the pinned tla2tools.jar (TLA+ tools v1.8.0
# release asset) into a cache and verifies its SHA-256 before running. The
# expected exit codes match suite.json: 0 = property holds, 12 = invariant
# violation, 13 = liveness violation.
# Exit status: 0 every check ended as expected, 1 one did not, 2 setup error.
set -eu

TLA2TOOLS_VERSION=v1.8.0
TLA2TOOLS_URL="https://github.com/tlaplus/tlaplus/releases/download/${TLA2TOOLS_VERSION}/tla2tools.jar"
TLA2TOOLS_SHA256=b6cd3c359d6b9f5ee8af6699fb8e0e87606cbbff644954fbe79fd8f4b68da6f7
CACHE_DIR="${XDG_CACHE_HOME:-$HOME/.cache}/jos-formal"
JAR="$CACHE_DIR/tla2tools-${TLA2TOOLS_VERSION}.jar"

DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
cd "$DIR"

JAVA_BIN="${JAVA:-java}"
if ! command -v "$JAVA_BIN" >/dev/null 2>&1; then
    echo "run-tlc.sh: Java not found (set JAVA=/path/to/java; needs Java 17+)" >&2
    exit 2
fi
java_version=$("$JAVA_BIN" -version 2>&1 | sed -n 's/.*version "\([^"]*\)".*/\1/p' | head -n 1 || true)
java_major=${java_version%%.*}
if [ "$java_major" = "1" ]; then
    java_major=$(printf '%s' "$java_version" | cut -d. -f2)
fi
case "$java_major" in
    ''|*[!0-9]*)
        echo "run-tlc.sh: cannot determine Java version from '$JAVA_BIN -version'" >&2
        exit 2
        ;;
esac
if [ "$java_major" -lt 17 ]; then
    echo "run-tlc.sh: Java 17+ required (found $java_version)" >&2
    exit 2
fi

if [ ! -f "$JAR" ]; then
    mkdir -p "$CACHE_DIR"
    tmp="$JAR.tmp.$$"
    trap 'rm -f "$tmp"' EXIT HUP INT TERM
    if ! curl -fsSL -o "$tmp" "$TLA2TOOLS_URL"; then
        echo "run-tlc.sh: download failed: $TLA2TOOLS_URL" >&2
        exit 2
    fi
    mv "$tmp" "$JAR"
    trap - EXIT HUP INT TERM
fi

if command -v sha256sum >/dev/null 2>&1; then
    actual=$(sha256sum "$JAR" | awk '{print $1}')
elif command -v shasum >/dev/null 2>&1; then
    actual=$(shasum -a 256 "$JAR" | awk '{print $1}')
else
    echo "run-tlc.sh: sha256sum/shasum not found" >&2
    exit 2
fi
if [ "$actual" != "$TLA2TOOLS_SHA256" ]; then
    echo "run-tlc.sh: SHA-256 mismatch for $JAR" >&2
    echo "  expected $TLA2TOOLS_SHA256" >&2
    echo "  actual   $actual" >&2
    exit 2
fi

LOG_DIR="${TLC_LOGS_DIR:-}"
if [ -n "$LOG_DIR" ]; then
    mkdir -p "$LOG_DIR"
fi
WORK_LOG=$(mktemp "${TMPDIR:-/tmp}/tlc-result.XXXXXX")
trap 'rm -f "$WORK_LOG"' EXIT HUP INT TERM
failed=0

run_check() {
    name=$1
    expected=$2
    log="$WORK_LOG"
    if [ -n "$LOG_DIR" ]; then
        log="$LOG_DIR/${name}.log"
    fi
    set +e
    "$JAVA_BIN" -XX:+UseParallelGC -cp "$JAR" tlc2.TLC -deadlock \
        -config "OBSWStateMachine.${name}.cfg" OBSWStateMachine.tla \
        >"$log" 2>&1
    rc=$?
    set -e
    if [ "$rc" -eq "$expected" ]; then
        detail=$(grep -E 'states generated, [0-9]+ distinct states found|Error: (Invariant|Temporal property)' "$log" | tail -1)
        echo "PASS  ${name}  exit=${rc}  expected=${expected}  ${detail}"
    else
        failed=1
        echo "FAIL  ${name}  exit=${rc}  expected=${expected}  log=${log}"
        tail -20 "$log" >&2
    fi
}

run_check safety 0
run_check live 0
run_check ready_to_active 12
run_check exit_old 12
run_check task_complete 13
run_check unknown_soc 13

if [ "$failed" -ne 0 ]; then
    exit 1
fi
echo "TLC: 6 checks, 6 as expected"
