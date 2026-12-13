#!/usr/bin/env python3
"""Find and download free (CC0 / public-domain) sound recordings from Wikimedia Commons.

No account or API key. Only files whose licence is CC0 or public domain are listed or downloaded, so they are
safe for monetised videos without attribution (a CREDITS.md is still written so you know where each came from).

  python scripts/fetch_free_sfx.py search "howling wind" "restaurant ambience" "rain"
  python scripts/fetch_free_sfx.py get projects/my_story/sfx "File:Howling wind.ogg" "File:Rain (1).ogg"

Files are converted to 48 kHz WAV (ffmpeg) next to CREDITS.md in the target folder.
Other free sources you can drop in by hand: freesound.org (filter licence = CC0), BBC Sound Effects (personal/educational use only - not for monetised Shorts),
Pixabay sound effects, your own phone recordings. Use them in shots.yaml with {file: sfx/name.wav, ...}
or as an ambience bed layer.
"""
import json
import re
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

API = "https://commons.wikimedia.org/w/api.php?"
UA = {"User-Agent": "retro-shorts-kit/1.0 (https://commons.wikimedia.org/wiki/Commons:API; free sound fetch) python-urllib/3"}
FREE = ("cc0", "public domain", "pd")


def _get(params):
    url = API + urllib.parse.urlencode(params)
    for k in range(6):
        try:
            return json.load(urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30))
        except urllib.error.HTTPError as e:
            if e.code != 429:
                raise
            time.sleep(min(60, int(e.headers.get("Retry-After") or 10 * (k + 1))))
    raise SystemExit("Commons keeps rate-limiting (429); wait a minute and retry.")


def _info(page):
    ii = page["imageinfo"][0]
    m = ii.get("extmetadata", {})
    val = lambda k: re.sub("<[^>]+>", "", m.get(k, {}).get("value", "")).strip()  # noqa: E731
    return {"title": page["title"], "url": ii["url"], "page": ii.get("descriptionurl", ""),
            "license": val("LicenseShortName"), "author": val("Artist")[:120],
            "duration": float(ii.get("duration") or 0), "kb": ii.get("size", 0) // 1024}


def search(queries, min_dur=3.0):
    for q in queries:
        r = _get(dict(action="query", generator="search", gsrsearch=q + " filetype:audio", gsrnamespace=6,
                      gsrlimit=30, prop="imageinfo", iiprop="url|extmetadata|size", format="json"))
        print("##", q)
        for p in (r.get("query", {}).get("pages", {}) or {}).values():
            i = _info(p)
            if any(f in i["license"].lower() for f in FREE) and i["duration"] >= min_dur:
                print(f"  {i['license']:14s} {i['duration']:7.1f}s {i['kb']:7d} KB  {i['title']}")
        time.sleep(3)


def get(dest, titles):
    dest = Path(dest)
    dest.mkdir(parents=True, exist_ok=True)
    credits = dest / "CREDITS.md"
    lines = credits.read_text().splitlines() if credits.exists() else ["# Sound credits (all CC0 / public domain)", ""]
    for t in titles:
        r = _get(dict(action="query", titles=t, prop="imageinfo", iiprop="url|extmetadata|size", format="json"))
        p = next(iter(r["query"]["pages"].values()))
        if "imageinfo" not in p:
            print("not found:", t)
            continue
        i = _info(p)
        if not any(f in i["license"].lower() for f in FREE):
            print(f"skipped (licence {i['license']!r} is not CC0/PD): {t}")
            continue
        stem = re.sub(r"[^a-z0-9]+", "_", Path(t.split(":", 1)[1]).stem.lower()).strip("_")[:40]
        raw = dest / ("_dl_" + stem)
        req = urllib.request.Request(i["url"], headers=UA)
        raw.write_bytes(urllib.request.urlopen(req, timeout=120).read())
        out = dest / f"{stem}.wav"
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(raw), "-ar", "48000", str(out)], check=True)
        raw.unlink()
        lines.append(f"- `{out.name}`: {i['title']} | {i['license']} | {i['author'] or 'unknown'} | {i['page']}")
        print(f"ok {out}  ({i['license']}, {i['duration']:.1f}s)")
        time.sleep(2)
    credits.write_text("\n".join(dict.fromkeys(lines)) + "\n")


if __name__ == "__main__":
    if len(sys.argv) < 3 or sys.argv[1] not in ("search", "get"):
        print(__doc__)
        sys.exit(1)
    search(sys.argv[2:]) if sys.argv[1] == "search" else get(sys.argv[2], sys.argv[3:])
