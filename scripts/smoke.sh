#!/bin/sh
# Starts a built image and checks that it serves FluxTube.
#   scripts/smoke.sh <image>
set -eu
id="$(docker run -d --rm -p 127.0.0.1::8080 "$1")"
trap 'docker stop "$id" >/dev/null' EXIT
base="http://$(docker port "$id" 8080/tcp | head -n 1)"
curl -fsS --retry 10 --retry-delay 1 --retry-all-errors "$base/" -o /tmp/fluxtube-page.html
grep -q '<title>FluxTube</title>' /tmp/fluxtube-page.html
script="$(sed -n 's/.*<script type="module"[^>]* src="\([^"]*\)".*/\1/p' /tmp/fluxtube-page.html | head -n 1)"
curl -fsS "$base$script" -o /dev/null
curl -fsS "$base/watch?v=x" | grep -q '<title>FluxTube</title>'
curl -fsS "$base/TYPETYPE_LICENSE.txt" | grep -q 'MIT License'
curl -fsS "$base/api/version/web"
