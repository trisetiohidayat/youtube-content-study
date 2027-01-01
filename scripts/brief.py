"""Bounded preview of a study sheet. Never treat excerpts as full coverage."""
from pathlib import Path
import sys

def preview(sheet):
    head, _, body = sheet.partition("\n## Transcript / Narration\n")
    meta, _, description = head.partition("\n## Description\n")
    fields, _, chapters = meta.partition("\n## Chapters\n")
    result = ["\n".join(fields.splitlines()[:8])[:600], chapters.strip()[:700],
              description.strip()[:450]]
    body = body.strip()
    if len(body) <= 1500:
        result.append(body)
    else:
        result.append("Sampel awal / tengah / akhir")
        for start in (0, (len(body)-500)//2, len(body)-500):
            result.append(body[start:start+500])
    return "\n".join(result)

if __name__ == "__main__":
    print(preview(Path(sys.argv[1]).read_text(encoding="utf-8")))
