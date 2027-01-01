#!/usr/bin/env bash
# Extract YouTube content (metadata + transcript) to a single markdown file.
# Usage: extract.sh <youtube-url> [basedir]
# ponytail: yt-dlp does all heavy lifting; this just orchestrates + formats.
set -euo pipefail

URL="${1:?usage: extract.sh <youtube-url> [basedir]}"
. "$(dirname "$0")/lib.sh"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
# Save metadata and derive the archive name from the same response.
yt-dlp --ignore-config --no-playlist --no-warnings --skip-download --write-info-json \
  -o "$TMP/video.%(ext)s" -- "$URL" >/dev/null
INFO="$TMP/video.info.json"
resolve_study_dir "$URL" "${2:-}" "$INFO"
WORK="$DIR/raw"
OUT="$DIR/sumber.md"

# Select one VTT track. Prefer manual captions, then original ASR.
TRACK="$(python3 - "$INFO" <<'EOF'
import json, sys
d = json.load(open(sys.argv[1]))
lang = (d.get("language") or "").split("-")[0]
prefs = [l for l in dict.fromkeys((lang, "en", "id")) if l]
subs, auto = d.get("subtitles") or {}, d.get("automatic_captions") or {}
# manual first (incl. regional like en-US), then auto: <lang>-orig = original ASR, not a translation
cands = [(subs, k) for p in prefs for k in subs if k == p or k.startswith(p + "-")]
cands += [(auto, k) for p in prefs for k in (p + "-orig", p)]
cands += [(auto, k) for k in auto if k.endswith("-orig")]
for caps, k in cands:
    for f in caps.get(k, []):
        if f.get("ext") == "vtt":
            print(k, f["url"], sep="\t"); sys.exit()
EOF
)"
VTT=""
if [[ -n "$TRACK" ]]; then
  IFS=$'\t' read -r code cap_url <<< "$TRACK"
  VTT="$WORK/$ID.$code.vtt"
  if [[ "${YT_REFRESH:-0}" == 1 ]] || ! [[ -s "$VTT" ]] || ! grep -q -- '-->' "$VTT"; then
    VTT="$TMP/$ID.$code.vtt"
    yt-dlp --ignore-config --no-warnings --skip-download --load-info-json "$INFO" \
      --write-subs --write-auto-subs --sub-langs "$code" --force-overwrites \
      --sub-format vtt -o "$TMP/%(id)s.%(ext)s" >/dev/null 2>"$WORK/subs.log" || true
    if ! grep -q -- '-->' "$VTT" 2>/dev/null; then
      if curl -fsS --max-time 20 -A "Mozilla/5.0" -o "$VTT.tmp" -- "$cap_url" &&
          grep -q -- '-->' "$VTT.tmp"; then
        mv "$VTT.tmp" "$VTT"
      else
        echo "ERROR: caption retrieval failed, see $WORK/subs.log" >&2
        exit 1
      fi
    fi
    mv "$VTT" "$WORK/"
    VTT="$WORK/$ID.$code.vtt"
  fi
fi

mv "$INFO" "$WORK/$ID.info.json"
INFO="$WORK/$ID.info.json"
printf '%s\n' "${VTT##*/}" > "$WORK/track.txt"
python3 "$(dirname "$0")/format.py" "$INFO" "$VTT" "$DIR/transcript.md" > "$OUT"
echo "$OUT"
