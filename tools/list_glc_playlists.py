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
    # Playlists the channel tab doesn't show, found by search.
    seen = {p["id"] for p in out}
    for q in ["NGSA Booster Guyana Learning Channel",
              "Guyana Learning Channel Mathematics Grade 4",
              "Guyana Learning Channel Mathematics Grade 5",
              "Guyana Learning Channel Science Grade 4",
              "Guyana Learning Channel English Language Grade 4"]:
        url = ("https://www.youtube.com/results?search_query="
               + q.replace(" ", "+") + "&sp=EgIQAw%253D%253D")
        for p in (flat(url).get("entries") or []):
            pid = p.get("id") or ""
            if pid in seen or not pid.startswith("PL"):
                continue
            d = flat(f"https://www.youtube.com/playlist?list={pid}")
            owner = d.get("channel") or d.get("uploader") or ""
            if "learning channel" not in owner.lower():
                continue
            seen.add(pid)
            vids = [{"id": e["id"], "title": e.get("title"),
                     "duration": e.get("duration")}
                    for e in (d.get("entries") or []) if e.get("id")]
            print(f"{pid} | {len(vids):4d} | {d.get('title')} (search)", flush=True)
            out.append({"id": pid, "title": d.get("title"), "videos": vids})
    (OUT / "glc_playlists.json").write_text(json.dumps(out, indent=1))

    # Every upload, so lessons can be grouped by subject and grade.
    up = flat("https://www.youtube.com/@guyanalearningchannel/videos")
    ups = [{"id": e["id"], "title": e.get("title"), "duration": e.get("duration")}
           for e in (up.get("entries") or []) if e.get("id")]
    print("uploads:", len(ups), flush=True)
    (OUT / "glc_uploads.json").write_text(json.dumps(ups, indent=1))


if __name__ == "__main__":
    main()
