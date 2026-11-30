"""Reset the three local Faculty/HOD/Principal demo logins.

Run inside the backend container:
    python -m app.reset_demo_portal_users

This is a local-development recovery utility. Do not use these demo accounts
or passwords in a production deployment.
"""
from sqlalchemy import select

from .database import Base, engine, SessionLocal
from .models import Institution, Role, User
from .security import hash_password
from .seed import seed_database

DEMO_USERS = {
    "faculty": {
        "full_name": "Ms. Priya Nair",
        "email": "faculty@kmct.local",
        "role": "FACULTY",
        "password": "Faculty123!",
    },
    "hod": {
        "full_name": "Dr. Anitha Rao",
        "email": "hod@kmct.local",
        "role": "HOD",
        "password": "HOD123!",
    },
    "principal": {
        "full_name": "Dr. Suresh Menon",
        "email": "principal@kmct.local",
        "role": "PRINCIPAL",
        "password": "Principal123!",
    },
}


def main():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        # Ensure the pilot institution, roles, employees, classes and related
        # demo records exist before repairing the login accounts.
        seed_database(db)
        institution = db.scalar(select(Institution).where(Institution.code == "NCP"))
        if institution is None:
            raise RuntimeError("Pilot institution NCP was not created")

        for username, data in DEMO_USERS.items():
            user = db.scalar(select(User).where(User.username == username))
            role = db.scalar(select(Role).where(Role.key == data["role"]))
            if role is None:
                raise RuntimeError(f"Required role {data['role']} is missing")
            if user is None:
                user = User(
                    username=username,
                    full_name=data["full_name"],
                    email=data["email"],
                    password_hash=hash_password(data["password"]),
                    institution_id=institution.id,
                    role_id=role.id,
                    is_active=True,
                )
                db.add(user)
            else:
                # Repair role assignment, active status and password even if
                # an earlier seed created these usernames with stale values.
                user.full_name = data["full_name"]
                user.email = data["email"]
                user.password_hash = hash_password(data["password"])
                user.institution_id = institution.id
                user.role_id = role.id
                user.is_active = True
        db.commit()
        print("Faculty, HOD and Principal demo accounts have been reset.")
        print("faculty / Faculty123!")
        print("hod / HOD123!")
        print("principal / Principal123!")
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


if __name__ == "__main__":
    main()
