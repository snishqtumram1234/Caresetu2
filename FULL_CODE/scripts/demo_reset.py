"""Put the web app back to a clean start before a demo or a rehearsal. Nothing is deleted.

Moves the saved approvals and the reviewers' Hindi into outputs/demo_backup/<time>/, so every plan starts
locked again and every machine Hindi line is shown for review again. Kept as they are: the reviewer list
(outputs/accounts.json), the append-only log (outputs/approvals_log.jsonl) and the translator's cache
(outputs/mt_cache.json, so the demo stays fast). Stop the web app first and start it again afterwards.

    python FULL_CODE/scripts/demo_reset.py
"""

from __future__ import annotations

import shutil
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from caresetu import config  # noqa: E402

MOVED = ("approvals.json", "hindi_memory.json")


def main() -> int:
    out = config.OUTPUTS_DIR
    found = [out / name for name in MOVED if (out / name).exists()]
    if not found:
        print("Already clean: no saved approvals and no reviewer Hindi.")
    else:
        dest = out / "demo_backup" / datetime.now().strftime("%Y%m%d-%H%M%S")
        dest.mkdir(parents=True)
        for f in found:
            shutil.move(str(f), str(dest / f.name))
            print(f"moved {f.name} -> {dest}")
    people = out / "accounts.json"
    print(
        "Staff accounts:", "present" if people.exists() else "NONE (on this computer, /setup makes the admin)"
    )
    print("Now start the web app again.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
