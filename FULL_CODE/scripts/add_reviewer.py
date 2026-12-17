"""Add, list or remove the reviewers who may approve plans in the web app (PINs are stored hashed).

    python FULL_CODE/scripts/add_reviewer.py --name "Dr. A. Sharma"      (asks for the PIN twice)
    python FULL_CODE/scripts/add_reviewer.py --list
    python FULL_CODE/scripts/add_reviewer.py --remove "Dr. A. Sharma"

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
    g.add_argument("--name", help="add this reviewer (or change their PIN)")
    g.add_argument("--list", action="store_true", help="list the reviewers (names only)")
    g.add_argument("--remove", metavar="NAME", help="remove this reviewer")
    args = ap.parse_args()
    if args.list:
        names = [r["name"] for r in reviewers.load().values()]
        print(
            "\n".join(names) if names else "no reviewer list: the app runs in demo mode (names not checked)"
        )
        return 0
    if args.remove:
        ok = reviewers.remove(args.remove)
        print("removed" if ok else "no such reviewer")
        return 0 if ok else 1
    pin = getpass.getpass("PIN (4 to 8 digits, not shown): ")
    if getpass.getpass("Same PIN again: ") != pin:
        print("The two PINs differ; nothing saved.")
        return 1
    try:
        reviewers.add(args.name, pin)
    except ValueError as e:
        print(f"Not saved: {e}.")
        return 1
    print(f"Saved {args.name!r} in {reviewers.REVIEWERS_PATH}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
