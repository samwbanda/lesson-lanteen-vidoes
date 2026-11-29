"""Finds each Khan Academy video listed in videos.json, downloads it, makes a
small phone-friendly copy, and writes build/manifest.json for the app.

Runs on GitHub Actions (it needs the open internet and a headless browser).
Khan Academy videos are CC BY-NC-SA: we keep the credit with every video and
only use them in a free, ad-free app.
"""
import json
import os
import re
import subprocess
import sys
import urllib.request
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "build"
OUT.mkdir(exist_ok=True)
UA = "lesson-lantern-video-fetch"
VERSION = 2


def find_video_info(page, url):
    """Opens the video page and collects any JSON that mentions the video."""
    found = {}

    def on_response(resp):
        if found.get("mp4"):
            return
        try:
            if "json" not in (resp.headers.get("content-type") or ""):
                return
            text = resp.text()
        except Exception:
            return
        for key in ("mp4Low", "mp4-low", "mp4"):
            m = re.search(r'"%s"\s*:\s*"(https:[^"]+?\.mp4)"' % re.escape(key), text)
            if m and not found.get("mp4"):
                found["mp4"] = m.group(1).replace("\\u002F", "/")
        m = re.search(r'"youtubeId"\s*:\s*"([\w-]{11})"', text)
        if m:
            found.setdefault("youtubeId", m.group(1))
        m = re.search(r'"duration"\s*:\s*(\d+)', text)
        if m:
            found.setdefault("duration", int(m.group(1)))

    page.on("response", on_response)
    page.goto(url, wait_until="networkidle", timeout=90000)
    page.wait_for_timeout(3000)
    page.remove_listener("response", on_response)
    if not found.get("youtubeId"):
        m = re.search(r'youtube(?:-nocookie)?\.com/embed/([\w-]{11})', page.content())
        if m:
            found["youtubeId"] = m.group(1)
    return found


def candidates(info):
    # Full-quality copy first: the "-low" copies have very poor sound.
    yid = info.get("youtubeId")
    if yid:
        yield f"https://cdn.kastatic.org/ka-youtube-converted/{yid}.mp4/{yid}.mp4"
    if info.get("mp4"):
        yield info["mp4"]
    if yid:
        yield f"https://cdn.kastatic.org/ka-youtube-converted/{yid}.mp4-low/{yid}-low.mp4"


def download(url, dest):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=300) as r, open(dest, "wb") as f:
        while chunk := r.read(1 << 16):
            f.write(chunk)


def main():
    cfg = json.loads((ROOT / "videos.json").read_text())
    only = set(sys.argv[1:])
    manifest, failed = {}, []
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(user_agent=None)
        for lesson_id, v in cfg["videos"].items():
            if only and lesson_id not in only:
                continue
            print(f"== {lesson_id}: {v['title']}", flush=True)
            info = find_video_info(page, v["url"])
            print("   found:", info, flush=True)
            raw = OUT / f"{lesson_id}.raw.mp4"
            ok = False
            for c in candidates(info):
                try:
                    download(c, raw)
                    ok = raw.stat().st_size > 100_000
                    print("   downloaded", c, raw.stat().st_size, flush=True)
                    if ok:
                        break
                except Exception as e:
                    print("   failed", c, e, flush=True)
            if not ok:
                failed.append(lesson_id)
                continue
            # The version number is in the file name so phones fetch new copies.
            small = OUT / f"{lesson_id}-v{VERSION}.mp4"
            # 480p video (sharp writing), clear speech: still small for phones.
            subprocess.run([
                "ffmpeg", "-y", "-loglevel", "error", "-i", str(raw),
                "-vf", "scale=-2:'min(480,ih)'", "-c:v", "libx264",
                "-preset", "slow", "-crf", "28",
                "-af", "loudnorm=I=-16:TP=-1.5:LRA=11",
                "-c:a", "aac", "-b:a", "80k", "-ac", "1", "-ar", "44100",
                "-movflags", "+faststart", str(small)], check=True)
            raw.unlink()
            manifest[lesson_id] = {
                "file": small.name,
                "bytes": small.stat().st_size,
                "title": v["title"],
                "credit": f"Video: \"{v['title']}\" by Khan Academy, "
                          "CC BY-NC-SA 3.0. khanacademy.org",
            }
            print("   saved", small.name, small.stat().st_size, flush=True)
        browser.close()
    (OUT / "manifest.json").write_text(json.dumps(
        {"baseUrl": f"https://github.com/{os.environ.get('GITHUB_REPOSITORY', 'samwbanda/lesson-lanteen-vidoes')}/releases/download/{cfg['release']}/",
         "videos": manifest}, indent=1) + "\n")
    print("FAILED:", failed)
    if failed and not manifest:
        sys.exit(1)


if __name__ == "__main__":
    main()
