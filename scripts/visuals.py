"""Sample one representative change per time bin. No audio processing."""

import hashlib
import json
from pathlib import Path
import re
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent


def choose(video, offset, length, count):
    # Score low-res frames, then seek only to the chosen timestamps.
    rate = min(12, max(2, count / length * 2))
    vf = f"fps={rate},scale=160:-2,select='gte(scene,0)',metadata=print:file=-"
    command = [
        "ffmpeg",
        "-v",
        "error",
        "-ss",
        str(offset),
        "-i",
        str(video),
        "-t",
        str(length),
        "-an",
        "-vf",
        vf,
        "-f",
        "null",
        "-",
    ]
    log = subprocess.check_output(command, text=True)
    picks = {}
    for t, score in re.findall(r"pts_time:([\d.]+)\s+lavfi.scene_score=([\d.]+)", log):
        t = float(t)
        if t >= length:
            continue
        position = t * count / length
        bin_id = int(position)
        rank = (
            float(score) if float(score) >= 0.08 else 0,
            -abs(position - bin_id - 0.5),
        )
        if bin_id not in picks or rank > picks[bin_id][0]:
            picks[bin_id] = rank, t
    return [item[1] for item in picks.values()]


def render(folder, url, local, start, end, count, refresh, targeted):
    if end <= start:
        raise ValueError("Invalid visual range")
    source = [str(local.resolve()), local.stat().st_mtime_ns] if local else url
    key = hashlib.sha256(json.dumps([source, start, end, count]).encode()).hexdigest()[
        :16
    ]
    dest = folder / "frames" / key
    dest.mkdir(parents=True, exist_ok=True)
    manifest = dest / "selected.txt"
    if (
        not refresh
        and manifest.exists()
        and all((dest / n).is_file() for n in manifest.read_text().splitlines())
    ):
        return dest
    with tempfile.TemporaryDirectory() as tmp:
        video, offset = local, start
        if not video:
            cmd = [
                "bash",
                "-c",
                '. "$1"; shift; yt-dlp "$@"',
                "bash",
                HERE / "lib.sh",
                "--ignore-config",
                "--no-playlist",
                "--no-warnings",
                "--quiet",
                "-f",
                "bv[height<=480]/bv[height<=720]",
                "-o",
                tmp + "/video.%(ext)s",
            ]
            if targeted:
                cmd += ["--download-sections", f"*{start}-{end}"]
            subprocess.run(cmd + ["--", url], check=True)
            video = next(Path(tmp).glob("video.*"), None)
            if not video:
                raise ValueError("No video stream")
            offset = 0
        times = choose(video, offset, end - start, count)
        if not times:
            raise ValueError("No usable frames")
        names = []
        for t in times:
            name = f"t_{start + t:010.3f}s.jpg"
            subprocess.run(
                [
                    "ffmpeg",
                    "-v",
                    "error",
                    "-y",
                    "-ss",
                    str(offset + t),
                    "-i",
                    str(video),
                    "-an",
                    "-frames:v",
                    "1",
                    "-vf",
                    "scale=640:-2",
                    "-q:v",
                    "3",
                    tmp + "/" + name,
                ],
                check=True,
            )
            if (Path(tmp) / name).exists():
                names.append(name)
        if not names:
            raise ValueError("Frame extraction failed")
        for name in names:
            (dest / name).write_bytes((Path(tmp) / name).read_bytes())
        manifest.write_text("\n".join(names) + "\n")
    return dest
