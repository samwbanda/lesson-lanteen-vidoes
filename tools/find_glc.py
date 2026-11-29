"""Searches YouTube for Guyana Learning Channel videos that match each lesson
and writes build/glc_candidates.json (titles and ids only; nothing is
downloaded). A person still checks each match before it goes in the app."""
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "build"
OUT.mkdir(exist_ok=True)


def search(q, n=15):
    r = subprocess.run(["yt-dlp", "--flat-playlist", "-J", f"ytsearch{n}:{q}"],
                       capture_output=True, text=True)
    if r.returncode:
        print("search failed:", q, r.stderr[-300:], flush=True)
        return []
    return json.loads(r.stdout).get("entries") or []


def main():
    lessons = json.loads((ROOT / "lessons.json").read_text())
    extra = json.loads((ROOT / "tools" / "glc_queries.json").read_text())
    if extra:
        lessons = {k: v for k, v in lessons.items() if k in extra}
    result = {}
    channels = {}
    for lid, title in lessons.items():
        subject = lid.split("-")[0]
        hits = []
        queries = [f"Guyana Learning Channel {title}"] + [
            f"Guyana Learning Channel {q}" for q in extra.get(lid, [])]
        for q in queries:
            for e in search(q):
                ch = (e.get("channel") or e.get("uploader") or "")
                channels[ch] = channels.get(ch, 0) + 1
                if "learning channel" in ch.lower() or "ministry of education" in ch.lower():
                    item = {"id": e["id"], "title": e.get("title"),
                            "channel": ch, "duration": e.get("duration"),
                            "channel_id": e.get("channel_id")}
                    if item not in hits:
                        hits.append(item)
        print(lid, title, "->", len(hits), flush=True)
        for h in hits[:12]:
            print("    ", h["id"], h["duration"], h["channel"], "|", h["title"], flush=True)
        result[lid] = {"title": title, "hits": hits}
    (OUT / "glc_candidates.json").write_text(json.dumps(
        {"channels": sorted(channels.items(), key=lambda x: -x[1])[:40],
         "lessons": result}, indent=1))


if __name__ == "__main__":
    main()
