#!/usr/bin/env bash
# Resolve title and channel without downloading a watch page or writing files.
set -euo pipefail
url="${1:?usage: peek.sh <youtube-url>}"
if curl -fsS --max-time 10 -G 'https://www.youtube.com/oembed' \
    --data-urlencode "url=$url" --data-urlencode format=json |
    python3 -c 'import json,sys
try:
    d=json.load(sys.stdin)
    print(d["title"][:200], "—", d["author_name"][:100])
except (ValueError, KeyError, TypeError):
    sys.exit(1)'; then
  exit 0
fi
. "$(dirname "$0")/lib.sh"
yt-dlp --ignore-config --no-playlist --no-warnings --skip-download \
  --print '%(title).200s — %(uploader).100s' -- "$url"
