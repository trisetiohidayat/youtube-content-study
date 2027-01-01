#!/usr/bin/env bash
# Di-source oleh extract.sh dan frames.sh. Mengisi ID, DUR, dan DIR untuk satu video.
#
# DIR = <base>/<tanggal-upload>-<slug-judul>  → satu folder per link, dipakai ulang saat dijalankan lagi.
# base = argumen ke-2, lalu $YT_STUDY_DIR, lalu ~/youtube.
#
# ponytail: kunci folder = tanggal upload (bukan tanggal belajar), supaya link yang sama selalu masuk folder yang sama.
# Batas: kalau kreator mengganti judul video, menjalankan ulang membuat folder baru.

# Non-login agent shells may omit pyenv shims.
if ! command -v yt-dlp >/dev/null && [[ -x "${PYENV_ROOT:-$HOME/.pyenv}/shims/yt-dlp" ]]; then
  yt-dlp() { PYENV_DIR="$HOME" "${PYENV_ROOT:-$HOME/.pyenv}/shims/yt-dlp" "$@"; }
fi

resolve_study_dir() { # <url> [base]
  local url="$1" base="${2:-${YT_STUDY_DIR:-$HOME/youtube}}" udate title slug day
  if [[ -n "${3:-}" ]]; then
    IFS=$'\t' read -r ID udate DUR title < <(python3 - "$3" <<'PYINFO'
import json, sys
d = json.load(open(sys.argv[1]))
print(*(str(d.get(k) or "NA").replace("\n", " ") for k in ("id","upload_date","duration","title")), sep="\t")
PYINFO
)
  else
  IFS=$'\t' read -r ID udate DUR title \
    <<<"$(yt-dlp --ignore-config --no-playlist --no-warnings --print $'%(id)s\t%(upload_date)s\t%(duration)s\t%(title)s' -- "$url" | head -1)"
  fi
  : "${ID:?yt-dlp tidak mengembalikan id video untuk $url}"

  if [[ $udate =~ ^[0-9]{8}$ ]]; then day="${udate:0:4}-${udate:4:2}-${udate:6:2}"; else day="$(date +%F)"; fi
  # 70 karakter: judul CJK memakai 3 byte/karakter dan nama folder maksimal 255 byte
  slug="$(python3 -c 'import re,sys; s=re.sub(r"\W+","-",sys.argv[1].lower()).strip("-")[:70].strip("-"); print(s or "untitled")' "$title")"

  DIR="$base/$day-$slug"
  # tanggal dan judul sama tetapi videonya beda: pisahkan dengan akhiran id
  if [ -s "$DIR/.id" ] && [ "$(cat "$DIR/.id")" != "$ID" ]; then DIR="$DIR-$ID"; fi
  mkdir -p "$DIR/raw"
  echo "$ID" > "$DIR/.id"
}
