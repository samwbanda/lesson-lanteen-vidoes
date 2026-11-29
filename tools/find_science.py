"""Searches YouTube for science videos from a few trusted children's
channels (Crash Course Kids, MIT+K12, SciShow Kids) for each Science lesson,
and writes build/science_candidates.json (titles and ids only; nothing is
downloaded). A person still checks each match before it goes in the app.
These play online only, inside the app's YouTube player."""
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "build"
OUT.mkdir(exist_ok=True)

CHANNELS = {
    "crash course kids": "Crash Course Kids",
    "mitk12videos": "MIT+K12",
    "mit k12": "MIT+K12",
    "scishow kids": "SciShow Kids",
}

LESSONS = {
    "science-1-1": ["respiratory system", "lungs"],
    "science-1-2": ["how we breathe", "breathing lungs"],
    "science-1-3": ["healthy lungs", "lungs smoking"],
    "science-1-4": ["heart", "circulatory system"],
    "science-1-5": ["blood circulation", "circulatory system blood"],
    "science-1-6": ["healthy heart exercise", "heart exercise"],
    "science-1-7": ["food groups", "nutrition"],
    "science-1-8": ["nutrients", "why we need food"],
    "science-1-9": ["balanced diet", "healthy eating"],
    "science-1-10": ["germs", "how germs spread", "colds and flu"],
    "science-1-11": ["clean water", "germs water"],
    "science-1-12": ["food safety", "washing hands germs", "food mould"],
}


def search(q, n=12):
    r = subprocess.run(["yt-dlp", "--flat-playlist", "-J", f"ytsearch{n}:{q}"],
                       capture_output=True, text=True)
    if r.returncode:
        print("search failed:", q, r.stderr[-300:], flush=True)
        return []
    return json.loads(r.stdout).get("entries") or []


def main():
    result = {}
    for lid, topics in LESSONS.items():
        hits = []
        for topic in topics:
            for prefix in ("Crash Course Kids", "MIT K12", "SciShow Kids"):
                for e in search(f"{prefix} {topic}"):
                    ch = (e.get("channel") or e.get("uploader") or "").lower()
                    name = next((v for k, v in CHANNELS.items() if k in ch), None)
                    if not name:
                        continue
                    item = {"id": e["id"], "title": e.get("title"),
                            "channel": name, "duration": e.get("duration")}
                    if all(h["id"] != item["id"] for h in hits):
                        hits.append(item)
        print(lid, "->", len(hits), flush=True)
        for h in hits[:15]:
            print("    ", h["id"], h["duration"], h["channel"], "|", h["title"], flush=True)
        result[lid] = hits
    (OUT / "science_candidates.json").write_text(json.dumps(result, indent=1))


if __name__ == "__main__":
    main()
