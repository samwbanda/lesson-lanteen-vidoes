"""Fetches the title, length, description and English subtitles of every
online video the app links to, so each one can be checked for topic and
level without watching it. Nothing is downloaded except text.

Reads data/online_videos.json (a copy of the app's list).
Writes build/check/<youtubeId>.txt, one file per video.
"""
import json
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "build" / "check"


def vtt_to_text(vtt: str) -> str:
    lines, last = [], ""
    for line in vtt.splitlines():
        line = line.strip()
        if not line or "-->" in line or line.startswith(("WEBVTT", "Kind:", "Language:")):
            continue
        line = re.sub(r"<[^>]+>", "", line)
        if line and line != last:
            lines.append(line)
            last = line
    return " ".join(lines)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    data = json.loads((ROOT / "data" / "online_videos.json").read_text())
    ids = sorted({v["youtubeId"] for vids in data["lessons"].values() for v in vids})
    for vid in ids:
        tmp = OUT / "tmp"
        tmp.mkdir(exist_ok=True)
        r = subprocess.run(
            [
                "yt-dlp", "--skip-download", "--write-info-json",
                "--write-subs", "--write-auto-subs", "--sub-langs", "en.*,en",
                "--sub-format", "vtt", "-o", str(tmp / "%(id)s.%(ext)s"),
                f"https://www.youtube.com/watch?v={vid}",
            ],
            capture_output=True, text=True,
        )
        info = {}
        info_file = tmp / f"{vid}.info.json"
        if info_file.exists():
            info = json.loads(info_file.read_text())
        subs = sorted(tmp.glob(f"{vid}*.vtt"))
        text = vtt_to_text(subs[0].read_text()) if subs else ""
        report = [
            f"id: {vid}",
            f"title: {info.get('title', '?')}",
            f"duration: {info.get('duration', '?')} seconds",
            f"chapters: {[c.get('title') for c in info.get('chapters') or []]}",
            f"description: {(info.get('description') or '')[:1500]}",
            f"subtitles: {subs[0].name if subs else 'none'}",
            f"errors: {r.stderr[-500:] if r.returncode else ''}",
            "",
            text[:20000],
        ]
        (OUT / f"{vid}.txt").write_text("\n".join(report))
        for f in tmp.iterdir():
            f.unlink()
        print(vid, info.get("title", "?"), "subs" if subs else "no subs")
        if r.returncode:
            print("   error:", r.stderr.strip().splitlines()[-1][:300] if r.stderr.strip() else r.returncode)
        # Print a short summary so it can be read from the job log.
        print("   duration:", info.get("duration"), "| chapters:",
              [c.get("title") for c in info.get("chapters") or []][:12])
        print("   description:", " ".join((info.get("description") or "").split())[:400])
        print("   said:", text[:1800])
    (OUT / "tmp").rmdir()


if __name__ == "__main__":
    main()
