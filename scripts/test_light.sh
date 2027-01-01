#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
export PATH="$tmp:$PATH" PYTHONDONTWRITEBYTECODE=1
printf '%s\n' '#!/bin/sh' 'echo fallback' > "$tmp/yt-dlp"
printf '%s\n' '#!/bin/sh' "echo '{\"title\":\"Test\",\"author_name\":\"Channel\"}'" > "$tmp/curl"
chmod +x "$tmp/yt-dlp" "$tmp/curl"
[[ "$(bash peek.sh u)" == 'Test — Channel' ]]
echo 'exit 1' > "$tmp/curl"
[[ "$(bash peek.sh u)" == fallback ]]
python3 - <<'PY'
from brief import preview
prefix = '# title\n## Description\n' + 'a'*9000 + '\n## Transcript / Narration\n'
s = preview(prefix + 'start' + 'b'*50000 + 'middle' + 'c'*50000 + 'end')
assert len(s) < 3400 and all(x in s for x in ('start','middle','end','Sampel'))
assert preview(prefix + 'short').endswith('short')
PY
echo 'OK: peek, fallback, long and short previews'
