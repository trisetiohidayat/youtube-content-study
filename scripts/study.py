"""Bounded YouTube evidence for agents. Stdlib only."""

import argparse
import hashlib
import html
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
from urllib.parse import urlsplit, parse_qs

HERE = Path(__file__).resolve().parent
BASE = Path(os.environ.get("YT_STUDY_DIR") or "~/youtube").expanduser().resolve()


def video_id(url):
    parsed = urlsplit(url)
    host = parsed.hostname or ""
    bits = parsed.path.strip("/").split("/")
    if host in ("youtu.be", "www.youtu.be"):
        key = bits[0]
    elif host in (
        "youtube.com",
        "www.youtube.com",
        "m.youtube.com",
        "music.youtube.com",
        "www.youtube-nocookie.com",
    ):
        key = (
            parse_qs(parsed.query).get("v", [""])[0]
            if bits == ["watch"]
            else bits[1]
            if len(bits) == 2 and bits[0] in ("live", "shorts", "embed")
            else ""
        )
    else:
        key = ""
    if parsed.scheme not in ("https", "http") or not re.fullmatch(
        r"[\w-]{11}", key, re.ASCII
    ):
        raise ValueError("Expected one YouTube video URL")
    return key


def seconds(value):
    if not re.fullmatch(r"\d+(?::\d{1,2}){0,2}(?:\.\d+)?", value):
        raise ValueError("Use seconds, MM:SS or HH:MM:SS")
    total = 0
    for piece in value.split(":"):
        total = total * 60 + float(piece)
    return total


def stamp(t):
    m, s = divmod(int(t), 60)
    return f"{m:02}:{s:02}"


def cues(vtt):
    previous = []
    for block in re.split(r"\n\n+", vtt):
        match = re.search(r"(?m)^([\d:.]+) --> ([\d:.]+).*\n", block)
        if not match:
            continue
        lines = [
            html.unescape(re.sub("<[^>]*>", "", line)).strip()
            for line in block[match.end() :].splitlines()
        ]
        lines = [x for x in lines if x]
        if not lines:
            continue
        overlap = min(len(previous), len(lines))
        while overlap and previous[-overlap:] != lines[:overlap]:
            overlap -= 1
        previous = lines
        if lines[overlap:]:
            yield seconds(match[1]), seconds(match[2]), " ".join(lines[overlap:])


def write_cache(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, mode="w", delete=False) as f:
        json.dump(data, f, ensure_ascii=False)
    os.replace(f.name, path)


def source(key, url, args):
    folder = next(
        (p.parent for p in BASE.glob("*/.id") if p.read_text().strip() == key), None
    )
    peek = BASE / ".peek" / (key + ".json")
    info = folder / "raw" / (key + ".info.json") if folder else None
    if args.mode == "light" and (args.refresh or not info or not info.exists()):
        if args.refresh or not peek.exists():
            title = subprocess.check_output(
                ["bash", HERE / "peek.sh", url], text=True
            ).strip()
            write_cache(peek, title)
        print(json.loads(peek.read_text()))
        return
    if (
        args.refresh
        or not info
        or not info.exists()
        or not (folder / "sumber.md").exists()
    ):
        result = subprocess.check_output(
            ["bash", HERE / "extract.sh", url, BASE],
            text=True,
            env=dict(os.environ, YT_REFRESH=str(int(args.refresh))),
        )
        folder = Path(result.strip()).parent
        info = folder / "raw" / (key + ".info.json")
    if args.mode == "light":
        meta = json.loads(info.read_text())
        print(str(meta.get("title"))[:200], "—", str(meta.get("uploader"))[:100])
        return
    raw = folder / "raw"
    track = raw / "track.txt"
    if track.exists():
        name = track.read_text().strip()
        vtt = raw / name if name and Path(name).name == name else None
    else:
        vtt = next(
            iter(
                sorted(raw.glob(key + ".*.vtt"), key=lambda p: "-orig." not in p.name)
            ),
            None,
        )
    index = raw / "study-v2.json"
    signature = [
        [p.name, p.stat().st_mtime_ns, p.stat().st_size] for p in (info, vtt) if p
    ]
    if index.exists() and not args.refresh:
        data = json.loads(index.read_text())
        if data["signature"] == signature:
            return folder, data
    meta = json.loads(info.read_text())
    rows = list(cues(vtt.read_text(errors="replace"))) if vtt else []
    lang = vtt.name[len(key) + 1 : -4] if vtt else ""
    kind = (
        "manual"
        if lang in (meta.get("subtitles") or {})
        else ("auto" if lang in (meta.get("automatic_captions") or {}) else "unknown")
    )
    data = dict(
        signature=signature,
        title=meta.get("title"),
        channel=meta.get("uploader"),
        duration=meta.get("duration") or (rows[-1][1] if rows else 0),
        chapters=[(c["start_time"], c["title"]) for c in meta.get("chapters") or []],
        caption=f"{kind} {lang}" if rows else "no usable captions",
        rows=rows,
    )
    write_cache(index, data)
    return folder, data


def groups(data):
    chapters = iter(data["chapters"])
    chapter = next(chapters, None)
    title, block = "", []
    for row in data["rows"]:
        while chapter and row[0] >= chapter[0]:
            if block:
                yield title, block
            title, block = chapter[1], []
            chapter = next(chapters, None)
        block.append(row)
    if block:
        yield title, block


def samples(data):
    blocks = list(groups(data))
    if len(blocks) == 1:
        rows = data["rows"]
        step = max(1, (len(rows) + 5) // 6)
        blocks = [(blocks[0][0], rows[i : i + step]) for i in range(0, len(rows), step)]
    if len(blocks) > 8:
        blocks = [blocks[round(i * (len(blocks) - 1) / 7)] for i in range(8)]
    for n, (title, rows) in enumerate(blocks):
        i = (
            0
            if not n
            else max(0, len(rows) - 6)
            if n == len(blocks) - 1
            else len(rows) // 2
        )
        yield (
            f"[{stamp(rows[i][0])}] {title[:70]} | "
            + " ".join(x[2] for x in rows[i : i + 8])[:300]
        )


def parts(data, budget):
    # UTF-8 bytes upper-bound byte-level BPE token count, even offline.
    buf = ""
    for title, rows in groups(data):
        header = f"\n[{stamp(rows[0][0])}] {title[:80]}\n"
        if buf and len((buf + header + " ".join(r[2] for r in rows)).encode()) > budget:
            yield buf
            buf = ""
        buf += header
        for start, _, text in rows:
            for word in text.split():
                while word:
                    size = budget - len(buf.encode()) - 1
                    piece = word.encode()[: max(0, size)].decode(errors="ignore")
                    if len(piece) < len(word) and len(word.encode()) < budget - 32:
                        piece = ""
                    if piece:
                        buf += " " + piece
                        word = word[len(piece) :]
                    if word:
                        yield buf
                        buf = f"[{stamp(start)}] "
    if buf:
        yield buf


def focus(data, args):
    rows = data["rows"]
    if args.query:
        hits = [
            i for i, r in enumerate(rows) if args.query.casefold() in r[2].casefold()
        ]
        selected = sorted(
            {j for i in hits[:6] for j in range(max(0, i - 1), min(i + 2, len(rows)))}
        )
        print(f"{len(hits)} matches, first 6 with context")
        return [rows[j] for j in selected]
    start = seconds(args.at)
    end = seconds(args.end) if args.end else start + 30
    if end <= start or start >= data["duration"]:
        raise ValueError("Invalid time range")
    return [r for r in rows if r[0] < end and r[1] > start]


def main():
    p = argparse.ArgumentParser()
    p.add_argument("mode", choices=["light", "summary", "full", "deep", "focus"])
    p.add_argument("url")
    p.add_argument("--refresh", action="store_true")
    p.add_argument("--part", type=int, default=1)
    p.add_argument("--budget", type=int, default=6000)
    p.add_argument("--at")
    p.add_argument("--end")
    p.add_argument("--query")
    p.add_argument("--frames", type=int)
    p.add_argument("--local", type=Path)
    a = p.parse_args()
    if a.mode == "focus" and bool(a.at) == bool(a.query):
        p.error("focus requires --at or --query")
    if a.end and not a.at or a.mode != "focus" and (a.at or a.query):
        p.error("Use focus --at START [--end END] or focus --query WORD")
    if not 512 <= a.budget <= 32000 or a.part < 1:
        p.error("budget 512..32000, part >= 1")
    if a.local and not a.frames:
        p.error("--local requires --frames")
    if a.frames is not None and (
        not 1 <= a.frames <= 24 or a.mode != "deep" and not a.at
    ):
        p.error("Use 1..24 frames with deep or focus --at")
    key = video_id(a.url)
    url = "https://www.youtube.com/watch?v=" + key
    result = source(key, url, a)
    if not result:
        return
    folder, data = result
    print(str(data["title"])[:200], "—", str(data["channel"])[:100])
    print(folder, "|", stamp(data["duration"]), "|", data["caption"])
    if a.frames:
        from visuals import render

        start = seconds(a.at) if a.at else 0
        end = seconds(a.end) if a.end else start + 30 if a.at else data["duration"]
        print(
            render(
                folder,
                url,
                a.local,
                start,
                min(end, data["duration"]),
                a.frames,
                a.refresh,
                a.mode == "focus",
            )
        )
        return
    if a.mode == "deep" and a.part == 1 and data["rows"]:
        # Point the agent at possible silent demos, including intro and outro.
        gaps = []
        cursor = 0
        for start, end, _ in [*data["rows"], (data["duration"], data["duration"], "")]:
            if start - cursor >= 8:
                gaps.append((start - cursor, cursor, start))
            cursor = max(cursor, end)
        if gaps:
            print(
                "Caption gaps (largest 5):",
                *[
                    f"{stamp(x)}–{stamp(y)}"
                    for _, x, y in sorted(gaps, reverse=True)[:5]
                ],
            )
    if not data["rows"]:
        print("Check description or visuals. No transcript evidence.")
    elif a.mode == "summary":
        print("SAMPLE", *samples(data), sep="\n")
    else:
        if a.mode == "focus":
            data["rows"] = focus(data, a)
            if not data["rows"]:
                print("No matching cues")
                return
            data["chapters"] = [(r[0], "") for r in data["rows"]]
        chunks = list(parts(data, a.budget))
        if a.part > len(chunks):
            p.error(f"Only {len(chunks)} parts")
        digest = hashlib.sha256("".join(chunks).encode()).hexdigest()[:12]
        print(f"{digest} part {a.part}/{len(chunks)}", chunks[a.part - 1])


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, subprocess.CalledProcessError) as exc:
        raise SystemExit(str(exc))
