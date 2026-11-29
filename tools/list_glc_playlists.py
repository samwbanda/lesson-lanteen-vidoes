"""Lists the Guyana Learning Channel's playlists and the videos in each
(titles, ids and lengths only; nothing is downloaded). Writes
build/glc_playlists.json and prints a summary."""
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "build"
OUT.mkdir(exist_ok=True)


def flat(url):
    r = subprocess.run(["yt-dlp", "--flat-playlist", "-J", url],
                       capture_output=True, text=True)
    if r.returncode:
        print("failed:", url, r.stderr[-300:], flush=True)
        return {}
    return json.loads(r.stdout)


def main():
    # Find the channel from one of its known videos.
    v = subprocess.run(["yt-dlp", "-J", "--skip-download",
                        "https://www.youtube.com/watch?v=OuUENT55MtQ"],
                       capture_output=True, text=True)
    info = json.loads(v.stdout) if v.returncode == 0 else {}
    cid = info.get("channel_id")
    print("channel:", info.get("channel"), cid, flush=True)
    urls = [f"https://www.youtube.com/channel/{cid}/playlists"] if cid else []
    urls.append("https://www.youtube.com/@guyanalearningchannel/playlists")
    lists = []
    for u in urls:
        d = flat(u)
        lists = d.get("entries") or []
        if lists:
            break
    print("playlists:", len(lists), flush=True)
    out = []
    for p in lists:
        d = flat(f"https://www.youtube.com/playlist?list={p['id']}")
        vids = [{"id": e["id"], "title": e.get("title"),
                 "duration": e.get("duration")}
                for e in (d.get("entries") or []) if e.get("id")]
        print(f"{p['id']} | {len(vids):4d} | {p.get('title')}", flush=True)
        out.append({"id": p["id"], "title": p.get("title"), "videos": vids})
    (OUT / "glc_playlists.json").write_text(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
