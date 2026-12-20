#!/usr/bin/env python3
"""Weekly helper. Claude runs this for you on your computer.

  python3 tools/prep.py photos FOLDER   copy photos and videos from inbox/FOLDER, with hidden location removed
                                        (videos need ffmpeg)
  python3 tools/prep.py slots           list next week's posting times
  python3 tools/prep.py check           check every waiting post
  python3 tools/prep.py approve [IDS]   approve all waiting posts, or only these
"""
import datetime as dt
import glob
import json
import os
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "poster"))
import post as poster  # noqa: E402

IMAGE_EXT = (".jpg", ".jpeg", ".png", ".heic", ".webp")
VIDEO_EXT = (".mp4", ".mov", ".m4v")


def photos(folder):
    try:
        from PIL import Image, ImageOps
    except ImportError:
        sys.exit("Needs one package first:  python3 -m pip install pillow pillow-heif")
    try:
        import pillow_heif
        pillow_heif.register_heif_opener()  # iPhone HEIC photos
    except ImportError:
        pass
    src = os.path.join(ROOT, "inbox", folder)
    out = os.path.join(ROOT, "queue", "photos", folder)
    names = sorted(f for f in os.listdir(src) if f.lower().endswith(IMAGE_EXT + VIDEO_EXT))
    if not names:
        sys.exit(f"No photos or videos in inbox/{folder}")
    os.makedirs(out, exist_ok=True)
    paths, skipped = [], []
    for i, name in enumerate(names[:20], 1):
        if name.lower().endswith(VIDEO_EXT):
            dest = clean_video(os.path.join(src, name), os.path.join(out, f"{i:02d}.mp4"))
            if dest:
                paths.append(f"queue/photos/{folder}/{i:02d}.mp4")
            else:
                skipped.append(name)
            continue
        with Image.open(os.path.join(src, name)) as im:
            im = ImageOps.exif_transpose(im).convert("RGB")
            im.thumbnail((1440, 1440))
            clean = Image.new("RGB", im.size)  # new picture, so no GPS or camera data is kept
            clean.paste(im)
            clean.save(os.path.join(out, f"{i:02d}.jpg"), quality=88)
        paths.append(f"queue/photos/{folder}/{i:02d}.jpg")
    print(json.dumps(paths, indent=2))
    if skipped:
        print(f"NOT USED: {', '.join(skipped)}. Videos need ffmpeg (to remove the hidden location), "
              "or one was too big or could not be read.", file=sys.stderr)


def clean_video(src, dest):
    """Copies a video without its hidden data (GPS location, camera, dates). Needs ffmpeg.
    Returns dest, or None if it could not be done safely."""
    ffmpeg = shutil.which("ffmpeg") or next(iter(sorted(glob.glob(os.path.join(  # installed by winget
        os.environ.get("LOCALAPPDATA", ""), "Microsoft", "WinGet", "Packages", "Gyan.FFmpeg*", "*", "bin",
        "ffmpeg.exe")))), None)
    if not ffmpeg:
        return None
    r = subprocess.run([ffmpeg, "-v", "error", "-y", "-i", src, "-map", "0:v:0", "-map", "0:a?",
                        "-map_metadata", "-1", "-map_metadata:s", "-1", "-map_chapters", "-1",
                        "-c", "copy", "-movflags", "+faststart", dest], capture_output=True)
    if r.returncode != 0 or not os.path.exists(dest):
        return None
    if os.path.getsize(dest) > poster.VIDEO_MAX:
        os.remove(dest)
        return None
    return dest


def slots():
    cfg, today = poster.load(poster.CONFIG), poster.now().date()
    monday = today + dt.timedelta(days=7 - today.weekday())
    for i in range(7):
        day = monday + dt.timedelta(days=i)
        for t in cfg["slots"]:
            print(f"{day}-{t.replace(':', '')}   {day} {t}   {day:%a}")


def waiting(q):
    return [p for p in q["posts"] if p.get("status") == "queued"]


def check():
    q, cfg, bad = poster.load(poster.QUEUE), poster.load(poster.CONFIG), 0
    ids = [p["id"] for p in q["posts"]]
    if len(ids) != len(set(ids)):
        print("BAD  two posts have the same id")
        bad += 1
    for p in waiting(q):
        pr = poster.problems(p, cfg)
        bad += bool(pr)
        print(f"{'BAD ' if pr else 'OK  '} {p['id']}  {'approved' if p.get('approved') is True else 'not approved'}  {'; '.join(pr)}")
    print(f"{len(waiting(q))} waiting, {bad} with problems")
    sys.exit(1 if bad else 0)


def approve(ids):
    q, cfg, n = poster.load(poster.QUEUE), poster.load(poster.CONFIG), 0
    for p in waiting(q):
        if ids and p["id"] not in ids:
            continue
        pr = poster.problems(p, cfg)
        if pr:
            print(f"not approved: {p['id']}: {'; '.join(pr)}")
            continue
        p["approved"] = True
        n += 1
    poster.save_queue(q)
    print(f"approved {n}")


if __name__ == "__main__":
    cmd, args = (sys.argv[1] if len(sys.argv) > 1 else ""), sys.argv[2:]
    if cmd == "photos" and args:
        photos(args[0])
    elif cmd in ("slots", "check"):
        {"slots": slots, "check": check}[cmd]()
    elif cmd == "approve":
        approve(args)
    else:
        sys.exit(__doc__)
