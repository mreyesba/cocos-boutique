"""Create a login, or reset an existing one's password. There's no sign-up page:
accounts are made here, by whoever runs the backend.

    uv run python src/create_user.py <username> "<display name>"

Asks for the password without echoing it.
"""
import getpass
import sys

from sqlalchemy import select

import models
from database import Base, SessionLocal, engine
from security import hash_password

MIN_PASSWORD = 10


def main() -> None:
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    username = sys.argv[1].strip().lower()
    display_name = sys.argv[2].strip() if len(sys.argv) > 2 else username

    password = getpass.getpass(f"Password for {username}: ")
    if len(password) < MIN_PASSWORD:
        sys.exit(f"Use at least {MIN_PASSWORD} characters.")
    if getpass.getpass("Again: ") != password:
        sys.exit("The passwords don't match.")

    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        user = db.scalar(select(models.User).where(models.User.username == username))
        if user is None:
            db.add(models.User(username=username, display_name=display_name, password=hash_password(password)))
            print(f"Created {username}.")
        else:
            user.password = hash_password(password)
            if len(sys.argv) > 2:
                user.display_name = display_name
            print(f"Updated the password for {username}.")
        db.commit()


if __name__ == "__main__":
    main()
