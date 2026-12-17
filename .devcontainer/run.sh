#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."

node native/build.mjs --check
node studio/build.mjs
exec python3 -m http.server 8010 --bind 127.0.0.1 --directory target
