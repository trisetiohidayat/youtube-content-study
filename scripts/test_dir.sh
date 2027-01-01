#!/usr/bin/env bash
# Tes offline untuk penamaan folder di lib.sh (yt-dlp di-stub). Jalankan: bash scripts/test_dir.sh
set -euo pipefail
. "$(dirname "$0")/lib.sh"
BASE="$(mktemp -d)"; trap 'rm -rf "$BASE"' EXIT

yt-dlp() { printf '%s\n' "$STUB"; }
resolve() { printf -v STUB '%s\t%s\t100\t%s' "$1" "$2" "$3"; resolve_study_dir "u" "$BASE"; }
eq() { [ "$1" = "$2" ] || { echo "GAGAL: dapat '$1', harusnya '$2'"; exit 1; }; }

T='Your Old Prompts: Making Claude Worse?! | Lance Martin'
S=your-old-prompts-making-claude-worse-lance-martin

resolve vidA 20261106 "$T"
eq "$(basename "$DIR")" "2026-11-06-$S"           # tanggal-judul, tanda baca diratakan
eq "$(cat "$DIR/.id")" vidA; [ -d "$DIR/raw" ]
first="$DIR"
resolve vidA 20261106 "$T"
eq "$DIR" "$first"                                # dijalankan ulang = folder sama
resolve vidB 20261106 "$T"
eq "$(basename "$DIR")" "2026-11-06-$S-vidB"      # video lain, tanggal dan judul sama = folder terpisah
resolve vidC NA x
eq "$(basename "$DIR")" "$(date +%F)-x"           # tanpa tanggal upload → hari ini
resolve vidD 20260101 "$(printf 'a%.0s' $(seq 200))"
b="$(basename "$DIR")"; eq "${#b}" 81             # 10 tanggal + 1 strip + batas slug 70
resolve vidE 20260101 '!!!'
eq "$(basename "$DIR")" 2026-01-01-untitled       # judul habis setelah dibersihkan
echo "OK: 6 kasus"
