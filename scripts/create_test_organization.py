from sqlalchemy import select

from app.db.session import SessionLocal
from app.models.organization import Organization
from app.models.user import User


def create_test_organization():
    db = SessionLocal()

    try:
        # Register both models with SQLAlchemy
        organization_slug = "rbac-test-org"

        existing = db.scalar(
            select(Organization).where(Organization.slug == organization_slug)
        )

        if existing:
            print("Organization already exists!")
            print("ID:", existing.id)
            print("Slug:", existing.slug)
            return

        organization = Organization(
            name="RBAC Test Organization",
            slug=organization_slug,
        )

        db.add(organization)
        db.commit()
        db.refresh(organization)

        print("Organization created successfully!")
        print("ID:", organization.id)
        print("Name:", organization.name)
        print("Slug:", organization.slug)

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()


if __name__ == "__main__":
    create_test_organization()
