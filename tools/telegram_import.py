#!/usr/bin/env python3
"""Bring listings you sent to your Telegram bot into inbox/ on this computer.

The Telegram collector saves them in your PRIVATE follow-up bot repository
(telegram-inbox/). This copies each new one to inbox/tg-<name>/, with the text
you sent as details.txt, then files it under telegram-inbox/imported/ there so
it is not imported twice. inbox/ is never uploaded.

  python3 tools/telegram_import.py PATH_TO_PRIVATE_REPO

After this, follow the weekly routine as usual: prep.py photos, write the
posts, check, and nothing goes out until the person approves in chat.
"""
import os
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
INBOX = os.path.join(ROOT, "inbox")
MEDIA_EXT = (".jpg", ".jpeg", ".png", ".webp", ".heic", ".mp4", ".mov", ".m4v")
HEADER = ("# Sent from Telegram. Check every fact before using it:\n"
          "# price, tenure, size and dates only as written here.\n")


def git(repo, *args):
    subprocess.run(["git", "-C", repo, *args], check=True)


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    repo = os.path.abspath(sys.argv[1])
    store = os.path.join(repo, "telegram-inbox")
    git(repo, "pull", "-q")
    if not os.path.isdir(store):
        print("Nothing from Telegram yet.")
        return

    new = sorted(d for d in os.listdir(store)
                 if os.path.isdir(os.path.join(store, d)) and d != "imported")
    if not new:
        print("Nothing new from Telegram.")
        return

    os.makedirs(os.path.join(store, "imported"), exist_ok=True)
    for name in new:
        src, dest = os.path.join(store, name), os.path.join(INBOX, f"tg-{name}")
        os.makedirs(dest, exist_ok=True)
        files = sorted(f for f in os.listdir(src) if f.lower().endswith(MEDIA_EXT))
        for f in files:
            shutil.copy2(os.path.join(src, f), os.path.join(dest, f))
        note = os.path.join(src, "message.txt")
        has_note = os.path.exists(note)
        details = os.path.join(dest, "details.txt")
        if not os.path.exists(details):
            text = open(note, encoding="utf-8").read() if has_note else \
                "(no details were sent with this listing: ask the person)\n"
            with open(details, "w", encoding="utf-8") as f:
                f.write(HEADER + text)
        git(repo, "mv", os.path.join("telegram-inbox", name), os.path.join("telegram-inbox", "imported", name))
        print(f"inbox/tg-{name}: {len(files)} file(s)" + ("" if has_note else ", NO DETAILS"))

    git(repo, "commit", "-q", "-m", "Imported Telegram listings to the computer")
    git(repo, "push", "-q")


if __name__ == "__main__":
    main()
