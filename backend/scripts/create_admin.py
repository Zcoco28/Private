import argparse
import getpass
import sys
from pathlib import Path

backend_directory = Path(__file__).resolve().parents[1]
if str(backend_directory) not in sys.path:
    sys.path.insert(0, str(backend_directory))

from app.core.database import SessionLocal
from app.features.auth.service import create_user, get_user_by_username


def main() -> int:
    parser = argparse.ArgumentParser(description="Create an administrator account")
    parser.add_argument("--username", required=True)
    args = parser.parse_args()

    password = getpass.getpass("Password: ")
    if not password:
        print("Password cannot be empty.", file=sys.stderr)
        return 1

    with SessionLocal() as session:
        if get_user_by_username(session, args.username) is not None:
            print("Username already exists.", file=sys.stderr)
            return 1
        create_user(session, username=args.username, password=password, role="admin")

    print(f"Administrator '{args.username}' created.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
