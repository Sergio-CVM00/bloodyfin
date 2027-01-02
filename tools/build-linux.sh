#!/bin/bash
# Builds the Linux x86_64 binary: Blood makes the objects here, gcc links them on HOST.
# usage: tools/build-linux.sh HOST OUTPUT
set -euo pipefail
host=${1:?usage: build-linux.sh HOST OUTPUT} out=${2:?usage: build-linux.sh HOST OUTPUT}
cd "$(dirname "$0")/.."
work=$(mktemp -d); trap 'rm -rf "$work"' EXIT
mkdir "$work/objects"
# tools/link/clang stands in for the linker and only collects the objects, so this "build" always ends in an error.
COLLECT=$work/objects PATH="$PWD/tools/link:$PATH" blood build --release --target x86_64-unknown-linux-gnu -o "$work/unused" >"$work/log" 2>&1 || true
[ -n "$(ls "$work/objects")" ] || { cat "$work/log" >&2; exit 1; }
remote=$(ssh "$host" mktemp -d)
scp -q "$work"/objects/* "$host:$remote/"
ssh "$host" "cd $remote && gcc -O2 -pie -s -o bloodyfin *.o -lpthread -lm -ldl"
scp -q "$host:$remote/bloodyfin" "$out"
ssh "$host" "rm -r $remote"
