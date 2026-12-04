import os

from sqlalchemy import select

from app.db.database import Base, SessionLocal, engine
from app.db.models import UserRow
from app.security import hash_password
import app.db.models

DEMO_USERS = (
    ("admin", "DEMO_ADMIN_PASSWORD", "admin"),
    ("viewer", "DEMO_VIEWER_PASSWORD", "viewer"),
)


def main() -> None:
    configured_users = []
    for username, password_variable, role in DEMO_USERS:
        password = os.getenv(password_variable)
        if password is None or len(password) < 12:
            raise ValueError(f"Set {password_variable} to a password at least 12 characters long.")
        configured_users.append((username, password, role))

    Base.metadata.create_all(bind=engine)
    inserted = 0
    skipped = 0
    with SessionLocal() as session:
        for username, password, role in configured_users:
            existing = session.scalar(
                select(UserRow).where(UserRow.username == username)
            )
            if existing is not None:
                skipped += 1
                continue
            session.add(
                UserRow(
                    username=username,
                    hashed_password=hash_password(password),
                    role=role,
                    is_active=True,
                )
            )
            inserted += 1
        session.commit()
    print(f"Inserted: {inserted}; skipped: {skipped}")


if __name__ == "__main__":
    main()