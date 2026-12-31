#!/usr/bin/env bash
# Tests of the shared rules (src/com/ghostcorearena/rules). Needs JDK 17, not the game.
#   ./test.sh         unit tests
#   ./test.sh --sim   also plays many bot Runs and prints what the Shop's numbers give
# The first run downloads JUnit into .cache/ (build.sh wipes build/) and checks its hash.
set -euo pipefail
cd "$(dirname "$0")"
JUNIT_VERSION=1.11.4
JUNIT_SHA256=b016ef6b1c3454d6d7c2c88ce081dabf289699686af6622d6e4e2e1b54b4a2fc
JUNIT=".cache/junit-platform-console-standalone-$JUNIT_VERSION.jar"
OUT=.cache/test-classes

if [[ ! -f "$JUNIT" ]]; then
    mkdir -p .cache
    curl -fsSL -o "$JUNIT.tmp" "https://repo1.maven.org/maven2/org/junit/platform/junit-platform-console-standalone/$JUNIT_VERSION/junit-platform-console-standalone-$JUNIT_VERSION.jar"
    echo "$JUNIT_SHA256  $JUNIT.tmp" | sha256sum -c --quiet
    mv "$JUNIT.tmp" "$JUNIT"
fi
# The server compiles the rules too, and the game's script loader blocks parts of java.* (ADR 0002).
if grep -rnE '^import ' src/com/ghostcorearena/rules | grep -vE 'import java\.util\.[A-Z][A-Za-z]+;|import java\.io\.Serializable;' \
    || grep -rn 'com\.fs\.' src/com/ghostcorearena/rules; then
    echo "TEST FAILED: the rules may only use java.util and Serializable" >&2
    exit 1
fi
rm -rf "$OUT"
mkdir -p "$OUT"
javac --release 17 -encoding UTF-8 -Xlint:all,-processing,-classfile -cp "$JUNIT" -d "$OUT" $(find src/com/ghostcorearena/rules test -name '*.java')
java -jar "$JUNIT" execute --class-path "$OUT:test/data" --scan-class-path --disable-banner --details=summary --fail-if-no-tests
if [[ "${1:-}" == "--sim" ]]; then java -cp "$OUT:test/data" com.ghostcorearena.rules.RunSimulation; fi
