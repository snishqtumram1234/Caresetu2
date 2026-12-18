"""Add, count or remove reviewer PINs for the web app (PIN only: no names; PINs are stored hashed).

    python FULL_CODE/scripts/add_reviewer.py --add        (asks for the new PIN twice)
    python FULL_CODE/scripts/add_reviewer.py --list       (how many PINs, and their random ids)
    python FULL_CODE/scripts/add_reviewer.py --remove     (asks for the PIN to remove)

The list is kept in outputs/reviewers.json (git-ignored). Restarting the app is not needed.
"""

from __future__ import annotations

import argparse
import getpass
import sys

import _bootstrap  # noqa: F401

sys.path.insert(0, str(_bootstrap.FULL_CODE))
from app import reviewers  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--add", action="store_true", help="add a reviewer PIN")
    g.add_argument("--list", action="store_true", help="how many reviewer PINs there are")
    g.add_argument("--remove", action="store_true", help="remove a reviewer PIN")
    args = ap.parse_args()
    reviewers.forget_names()
    if args.list:
        ids = sorted(reviewers.load())
        print(f"{len(ids)} reviewer PIN(s): {', '.join(ids)}" if ids else "no reviewer PINs: demo mode")
        return 0
    if args.remove:
        ok = reviewers.remove(getpass.getpass("PIN to remove (not shown): "))
        print("removed" if ok else "no such PIN")
        return 0 if ok else 1
    pin = getpass.getpass("New PIN (4 to 8 digits, not shown): ")
    if getpass.getpass("Same PIN again: ") != pin:
        print("The two PINs differ; nothing saved.")
        return 1
    try:
        rid = reviewers.add(pin)
    except ValueError as e:
        print(f"Not saved: {e}.")
        return 1
    print(f"Saved as {rid} in {reviewers.REVIEWERS_PATH}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
