"""Staff accounts from the command line (the admin page /admin does the same in the browser).

    python FULL_CODE/scripts/add_account.py --add       (asks username, role, password twice, PIN twice)
    python FULL_CODE/scripts/add_account.py --list      (usernames and roles; never a password or PIN)
    python FULL_CODE/scripts/add_account.py --export    (the CARESETU_ACCOUNTS value for Render: hashes only)

Accounts are kept in outputs/accounts.json (git-ignored). For Render: --add here, then --export, and paste
the value into Render -> your service -> Environment as CARESETU_ACCOUNTS.
"""

from __future__ import annotations

import argparse
import getpass
import sys

import _bootstrap  # noqa: F401

sys.path.insert(0, str(_bootstrap.FULL_CODE))
from app import accounts  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--add", action="store_true", help="add an account")
    g.add_argument("--list", action="store_true", help="list usernames and roles")
    g.add_argument("--export", action="store_true", help="print the CARESETU_ACCOUNTS value (hashes only)")
    args = ap.parse_args()
    if args.list:
        data = accounts.load()
        for rec in sorted(data.values(), key=lambda r: (r["role"], r["username"])):
            print(f"{rec['username']:24s} {rec['role']}")
        print(
            f"{len(data)} account(s)"
            if data
            else "no accounts: /setup makes the first admin on this computer"
        )
        return 0
    if args.export:
        print(accounts.export() if accounts.load() else "no accounts to export")
        return 0
    username = input("Username: ").strip()
    role = input(f"Role ({' / '.join(accounts.ROLES)}): ").strip().lower()
    pw = getpass.getpass("Password (at least 8 characters, not shown): ")
    if getpass.getpass("Same password again: ") != pw:
        print("The two passwords differ; nothing saved.")
        return 1
    pin = getpass.getpass("Approval PIN (4 to 8 digits, not shown): ")
    if getpass.getpass("Same PIN again: ") != pin:
        print("The two PINs differ; nothing saved.")
        return 1
    try:
        uid = accounts.add(username, pw, role, pin)
    except ValueError as e:
        print(f"Not saved: {e}")
        return 1
    print(f"Saved {username} ({role}) as {uid} in {accounts.ACCOUNTS_PATH}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
