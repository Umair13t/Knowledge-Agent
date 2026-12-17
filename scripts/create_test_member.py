from getpass import getpass

from sqlalchemy import select

from app.db.session import SessionLocal
from app.core.security import hash_password
from app.models.user import User
from app.models.organization import Organization


def create_test_member():
    db = SessionLocal()

    try:
        admin_email = input("Enter admin email: ").strip()

        admin = db.scalar(select(User).where(User.email == admin_email))

        if not admin:
            print("Admin user not found.")
            return

        email = "rbac.test.member@example.com"

        existing_user = db.scalar(
            select(User).where(
                User.organization_id == admin.organization_id,
                User.email == email,
            )
        )

        if existing_user:
            print("Test member already exists:", existing_user.id)
            return

        password = getpass("Enter test member password: ")

        member = User(
            organization_id=admin.organization_id,
            name="RBAC Test Member",
            email=email,
            password_hash=hash_password(password),
            role="member",
        )

        db.add(member)
        db.commit()
        db.refresh(member)

        print("Test member created successfully!")
        print("User ID:", member.id)
        print("Organization ID:", member.organization_id)
        print("Role:", member.role)
        print("Email:", member.email)

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()


if __name__ == "__main__":
    create_test_member()
