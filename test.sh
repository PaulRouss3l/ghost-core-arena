#!/usr/bin/env bash
# Tests of the shared rules (src/com/ghostcorearena/rules). Needs JDK 17, not the game.
#   ./test.sh         unit tests
#   ./test.sh --sim   also plays many bot Runs and prints what the Shop's numbers give
#   ./test.sh --hulls also looks for hulls that are too good for their price
#   ./test.sh --online  only the network code, against a real local server; needs the game and a built jar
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
if [[ "${1:-}" == "--online" ]]; then
    GAME="${STARSECTOR_DIR:-/home/ubik/Downloads/starsector}"
    WORK="$(mktemp -d)"
    SERVER_PID=""
    trap '[[ -z "$SERVER_PID" ]] || kill "$SERVER_PID"; rm -rf "$WORK"' EXIT
    server/gradle.sh -q installDist
    PORT=18080
    JAVA_HOME="$PWD/.cache/jdk25" GCA_DATA="$WORK/data" GCA_PORT=$PORT GCA_MIN_VERSION=0.1.0 \
        server/build/install/arena-server/bin/arena-server > "$WORK/server.log" 2>&1 &
    SERVER_PID=$!
    curl -fsS --retry 30 --retry-delay 1 --retry-all-errors -o /dev/null "http://127.0.0.1:$PORT/health" 2>/dev/null \
        || { cat "$WORK/server.log" >&2; exit 1; }
    # Another server on this port would answer too.
    kill -0 "$SERVER_PID" || { cat "$WORK/server.log" >&2; exit 1; }
    CP="$JUNIT:$GAME/json.jar"
    javac --release 17 -encoding UTF-8 -Xlint:all,-processing,-classfile -cp "$CP" -d "$WORK/classes" \
        $(find src/com/ghostcorearena/{rules,net} test/online -name '*.java') test/com/ghostcorearena/rules/Vanilla.java
    "$GAME/jre_linux/bin/java" "-Dgca.server=http://127.0.0.1:$PORT" "-Dgca.game=$GAME" -cp "$CP:$WORK/classes:test/data" \
        org.junit.platform.console.ConsoleLauncher execute --scan-class-path "$WORK/classes" --disable-banner \
        --details=summary --fail-if-no-tests
    exit
fi
rm -rf "$OUT"
mkdir -p "$OUT"
javac --release 17 -encoding UTF-8 -Xlint:all,-processing,-classfile -cp "$JUNIT" -d "$OUT" $(find src/com/ghostcorearena/rules test/com -name '*.java')
java -jar "$JUNIT" execute --class-path "$OUT:test/data" --scan-class-path --disable-banner --details=summary --fail-if-no-tests
if [[ "${1:-}" == "--sim" ]]; then java -cp "$OUT:test/data" com.ghostcorearena.rules.RunSimulation; fi
if [[ "${1:-}" == "--hulls" ]]; then java -cp "$OUT:test/data" com.ghostcorearena.rules.HullSimulation; fi
