from sqlalchemy.orm import Session

from .auth import hash_password
from .models import Organization, User


def create_org_with_admin(db: Session, org_name: str, name: str, email: str, password: str) -> User:
    org = Organization(name=org_name)
    db.add(org)
    db.flush()
    user = User(org_id=org.id, email=email.lower(), name=name, password_hash=hash_password(password), role="admin", hotel_ids=[])
    db.add(user)
    db.flush()
    return user
