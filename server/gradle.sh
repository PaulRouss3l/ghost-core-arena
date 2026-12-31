#!/usr/bin/env bash
# Runs Gradle for the server with its own JDK 25, both kept in ../.cache (nothing is installed on the system).
#   server/gradle.sh test          tests
#   server/gradle.sh run           local server on http://127.0.0.1:8080, data in server/data
#   server/gradle.sh installDist   what the VPS gets, in server/build/install/arena-server
# The first run downloads the JDK and Gradle and checks their hashes.
set -euo pipefail
cd "$(dirname "$0")"
CACHE="$(cd .. && pwd)/.cache"
JDK_URL='https://github.com/adoptium/temurin25-binaries/releases/download/jdk-25.0.5.1%2B2/OpenJDK25U-jdk_x64_linux_hotspot_25.0.5.1_2.tar.gz'
JDK_SHA256=760f91b22c3efc9bd1b64ff950598231be82928cc807e30691a0e7a2995a62c0
GRADLE_VERSION=9.9.4
GRADLE_SHA256=b2e9488498a2495d12f499d55c9a16fc48b1961ef051d384e13276e333de9f9b

fetch() { # url sha256 file
    mkdir -p "$CACHE/dl"
    curl -fsSL -o "$CACHE/dl/$3" "$1"
    echo "$2  $CACHE/dl/$3" | sha256sum -c --quiet
}
if [[ ! -x "$CACHE/jdk25/bin/java" ]]; then
    fetch "$JDK_URL" "$JDK_SHA256" jdk.tgz
    mkdir -p "$CACHE/jdk25"
    tar xzf "$CACHE/dl/jdk.tgz" -C "$CACHE/jdk25" --strip-components=1
    rm "$CACHE/dl/jdk.tgz"
fi
if [[ ! -x "$CACHE/gradle/gradle-$GRADLE_VERSION/bin/gradle" ]]; then
    fetch "https://services.gradle.org/distributions/gradle-$GRADLE_VERSION-bin.zip" "$GRADLE_SHA256" gradle.zip
    unzip -q "$CACHE/dl/gradle.zip" -d "$CACHE/gradle"
    rm "$CACHE/dl/gradle.zip"
fi
export JAVA_HOME="$CACHE/jdk25" GRADLE_USER_HOME="$CACHE/gradle-home"
exec "$CACHE/gradle/gradle-$GRADLE_VERSION/bin/gradle" "$@"
