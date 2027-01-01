#!/bin/sh
# Checks out the TypeType commit named in upstream.json. Git, because GitHub answers 403 to archive
# downloads from shared build machines.
#   scripts/fetch.sh <checkout>
set -eu
here="$(cd "$(dirname "$0")/.." && pwd)"
field() { sed -n "s/^ *\"$1\": *\"\([^\"]*\)\".*/\1/p" "$here/upstream.json"; }
git init -q "$1"
git -C "$1" fetch -q --depth 1 "$(field repo)" "$(field commit)"
git -C "$1" checkout -q FETCH_HEAD
