#!/bin/sh
# Builds FluxTube from a checkout made by scripts/fetch.sh.
#   scripts/build.sh <checkout> <output dir>
set -eu
here="$(cd "$(dirname "$0")/.." && pwd)"
work="$1"
out="$2"
field() { sed -n "s/^ *\"$1\": *\"\([^\"]*\)\".*/\1/p" "$here/upstream.json"; }
tag="$(field tag)"
commit="$(field commit)"

bun "$here/scripts/rebrand.mjs" "$work"
(cd "$work" && bun install --frozen-lockfile && bun run build)

rm -rf "$out"
cp -r "$work/apps/web/dist" "$out"
# TypeType's MIT license asks for its notice to travel with every copy.
cp "$work/LICENSE" "$out/TYPETYPE_LICENSE.txt"

# The Christmas game is a separate download that upstream's own image adds the same way.
url="$(sed -n 's/^ARG XMAS_URL=//p' "$work/Dockerfile")"
sum="$(sed -n 's/^ARG XMAS_SHA256=//p' "$work/Dockerfile")"
if [ -n "$url" ] && [ -n "$sum" ]; then
  bun -e 'const r = await fetch(process.argv[1]); if (!r.ok) throw new Error(`${r.status} ${r.url}`); await Bun.write(process.argv[2], r);' "$url" "$work/xmas.tar.gz"
  echo "$sum  $work/xmas.tar.gz" | sha256sum -c -
  mkdir -p "$out/xmas/play"
  tar -xzf "$work/xmas.tar.gz" -C "$out/xmas/play"
fi

printf '{"service":"web","version":"%s","revision":"%s","shortRevision":"%s","buildTime":"%s"}\n' \
  "${tag#v}" "$commit" "$(printf %s "$commit" | cut -c1-12)" "$(date -u +%Y-%m-%dT%H:%M:%SZ)" > "$out/version-web.json"
# The game comes with its own compressed files.
find "$out" -path "$out/xmas/play" -prune -o -type f \( -name '*.css' -o -name '*.html' -o -name '*.js' -o -name '*.json' -o -name '*.svg' \) -exec gzip -9 -k '{}' +
