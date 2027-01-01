# youtube-content-study

Codex / Claude Code skill — study a YouTube video from its link. Extracts **title, description, channel/upload metadata, chapters, tags, full transcript/narration, and timestamped visual keyframes** into one context pack for comprehensive AI understanding (audio narration + visual scenes correlated by timestamp).

## Install

Copy into your Codex / Claude Code skills dir:

```bash
git clone https://github.com/trisetiohidayat/youtube-content-study.git ~/.claude/skills/youtube-content-study
```

## Requirements

- Bash, Python 3, curl for quick identification
- `yt-dlp` for extraction and fallback
- `ffmpeg` for frames only

## Usage

Run from the skill folder. Each command can start independently.

```bash
python3 scripts/study.py light "$URL"
python3 scripts/study.py summary "$URL"
python3 scripts/study.py focus "$URL" --at 05:08 --end 05:40
python3 scripts/study.py focus "$URL" --query "browser"
python3 scripts/study.py full "$URL" --part 1
python3 scripts/study.py deep "$URL" --part 1
python3 scripts/study.py deep "$URL" --frames 4
python3 scripts/study.py focus "$URL" --at 05:08 --frames 3 --local video.mp4
```

- Light caches title and channel. Other modes reuse metadata and a timed VTT index by video ID. Use `--refresh` for stale data. No expiry.
- Summary samples up to eight chapters or evenly distributed cue groups. Focus selects overlapping captions or the first six literal hits and neighbors.
- Full and deep share numbered parts. Read through N/N. `--budget` limits each transcript payload to 6000 UTF-8 bytes by default (512–32000). This is a conservative bound for byte-level tokenizers, excluding headers. Deep also flags caption gaps of at least eight seconds.
- Frames are a separate visual pass. FFmpeg scores low-resolution scene changes and picks one per interval, up to 24. Read only files in selected.txt. Times are approximate. A local clip must use the same timeline as the URL. Remote focus requests a video-only section. Full-video sampling may download the entire low-resolution video stream.
- Cache stores evidence, not model responses. Reuse prior analysis when part IDs match. Legacy extract.sh, brief.py and frames.sh remain available.

```bash
bash scripts/test_dir.sh
bash scripts/test_light.sh
python3 scripts/test_study.py
```

## Output

Ekstraksi penuh menghasilkan satu folder `<tanggal-upload>-<judul>` di bawah `$YT_STUDY_DIR` (default `~/youtube`):

- `sumber.md`: metadata, chapters, deskripsi, dan transkrip
- `transcript.md`: transkrip bersih saja
- `penafsiran.md`: hasil bacaan AI, untuk studi atau arsip
- `frames/`: keyframe, kalau `frames.sh` dijalankan
- `raw/`: `info.json` dan `.vtt` mentah

Tes offline: `bash scripts/test_dir.sh` dan `bash scripts/test_light.sh`.

See `SKILL.md` for the full workflow.
