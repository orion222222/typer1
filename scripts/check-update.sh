#!/bin/sh
# Points upstream.json at the newest stable TypeType release, if there is a newer one.
# Prints the new tag, or nothing when FluxTube is already up to date.
set -eu
cd "$(dirname "$0")/.."
field() { sed -n "s/^ *\"$1\": *\"\([^\"]*\)\".*/\1/p" upstream.json; }
repo="$(field repo)"
current="$(field tag)"

tags="$(git ls-remote --tags "$repo" 'v*')"
latest="$(printf '%s\n' "$tags" | sed -nE 's#.*refs/tags/(v[0-9]+\.[0-9]+\.[0-9]+)$#\1#p' | sort -V | tail -n 1)"
[ -n "$latest" ] || { echo "no release tags found at $repo" >&2; exit 1; }
[ "$(printf '%s\n%s\n' "$current" "$latest" | sort -V | tail -n 1)" != "$current" ] || exit 0

# An annotated tag lists its commit on a second line that ends in ^{}.
commit="$(printf '%s\n' "$tags" | awk -v ref="refs/tags/$latest" '$2 == ref { c = $1 } $2 == ref "^{}" { p = $1 } END { print p ? p : c }')"
printf '{\n  "repo": "%s",\n  "tag": "%s",\n  "commit": "%s"\n}\n' "$repo" "$latest" "$commit" > upstream.json
echo "$latest"
