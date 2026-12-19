"""Controlled CLI utilities for UrbaSight backend administration."""

import argparse
import getpass
import os
import sys

from pydantic import BaseModel, EmailStr, ValidationError, field_validator
from sqlalchemy.exc import SQLAlchemyError

from app.core.database import SessionLocal
from app.core.security import hash_password
from app.models.user import UserRole
from app.repositories import user_repository
from app.schemas.auth import _validate_password_strength


def _format_validation_errors(exc: ValidationError) -> str:
    """Return safe validation messages without echoing secret input values."""
    messages = []
    for err in exc.errors():
        loc = ".".join(str(part) for part in err.get("loc", ()))
        msg = err.get("msg", "Invalid value.")
        messages.append(f"{loc}: {msg}" if loc else msg)
    return "; ".join(messages)


class _AdminBootstrapInput(BaseModel):
    full_name: str
    email: EmailStr
    password: str

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        return str(value).strip().lower()

    @field_validator("password")
    @classmethod
    def validate_password(cls, value: str) -> str:
        return _validate_password_strength(value)


class _AdminPasswordResetInput(BaseModel):
    email: EmailStr
    password: str

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        return str(value).strip().lower()

    @field_validator("password")
    @classmethod
    def validate_password(cls, value: str) -> str:
        return _validate_password_strength(value)


def bootstrap_admin(full_name: str, email: str, password: str) -> int:
    """Create the initial Administrator account in PostgreSQL."""
    if SessionLocal is None:
        print("Error: DATABASE_URL is not configured.", file=sys.stderr)
        return 1

    try:
        validated = _AdminBootstrapInput(
            full_name=full_name.strip(),
            email=email,
            password=password,
        )
    except ValidationError as exc:
        print(f"Validation error: {_format_validation_errors(exc)}", file=sys.stderr)
        return 1

    db = SessionLocal()
    try:
        existing = user_repository.get_by_email(db, validated.email)
        if existing is not None:
            print(
                f"Account already exists for {validated.email} (role={existing.role}).",
                file=sys.stderr,
            )
            return 1

        user = user_repository.create_user(
            db,
            full_name=validated.full_name,
            email=validated.email,
            hashed_password=hash_password(validated.password),
            role=UserRole.ADMIN,
            is_active=True,
            is_verified=True,
        )
        print(f"Administrator account created: id={user.id}, email={user.email}")
        return 0
    except SQLAlchemyError:
        db.rollback()
        print("Database error while creating Administrator account.", file=sys.stderr)
        return 1
    finally:
        db.close()


def reset_admin_password(email: str, new_password: str, confirm_password: str) -> int:
    """Update the password hash of an existing Administrator account safely."""
    if SessionLocal is None:
        print("Error: DATABASE_URL is not configured.", file=sys.stderr)
        return 1

    if new_password != confirm_password:
        print("Validation error: Passwords do not match.", file=sys.stderr)
        return 1

    try:
        validated = _AdminPasswordResetInput(email=email, password=new_password)
    except ValidationError as exc:
        print(f"Validation error: {_format_validation_errors(exc)}", file=sys.stderr)
        return 1

    db = SessionLocal()
    try:
        user = user_repository.get_by_email(db, validated.email)
        if user is None:
            print(
                f"Error: No account found for {validated.email}.",
                file=sys.stderr,
            )
            return 1

        if user.role != UserRole.ADMIN.value:
            print(
                f"Error: Account {validated.email} is not an Administrator (role={user.role}).",
                file=sys.stderr,
            )
            return 1

        updated = user_repository.update_password(
            db,
            user,
            hashed_password=hash_password(validated.password),
        )
        print(
            f"Administrator password updated safely: id={updated.id}, email={updated.email}, "
            f"role={updated.role}, is_active={updated.is_active}"
        )
        return 0
    except SQLAlchemyError:
        db.rollback()
        print("Database error while updating Administrator password.", file=sys.stderr)
        return 1
    finally:
        db.close()


def main() -> int:
    parser = argparse.ArgumentParser(description="UrbaSight administrative CLI")
    subparsers = parser.add_subparsers(dest="command", required=True)

    admin_parser = subparsers.add_parser(
        "bootstrap-admin",
        help="Create an initial Administrator account",
    )
    admin_parser.add_argument("--email", required=True, help="Administrator email")
    admin_parser.add_argument(
        "--full-name",
        default="System Administrator",
        help="Administrator full name",
    )

    reset_parser = subparsers.add_parser(
        "reset-admin-password",
        help="Securely reset an existing Administrator password via hidden prompt",
    )
    reset_parser.add_argument("--email", required=True, help="Existing Administrator email")

    seed_parser = subparsers.add_parser(
        "seed-demo",
        help="Idempotently seed synthetic SIH demonstration scenarios (non-production only)",
    )
    seed_parser.add_argument(
        "--confirm-demo",
        action="store_true",
        required=True,
        help="Explicitly confirm seeding synthetic SIH-DEMO-* records",
    )

    clean_parser = subparsers.add_parser(
        "clean-demo",
        help="Safely delete ONLY synthetic SIH-DEMO-* records and demo files",
    )
    clean_parser.add_argument(
        "--confirm-demo",
        action="store_true",
        required=True,
        help="Explicitly confirm cleanup of synthetic SIH-DEMO-* records",
    )

    args = parser.parse_args()
    if args.command == "bootstrap-admin":
        password = os.environ.get("ADMIN_BOOTSTRAP_PASSWORD")
        if not password:
            password = getpass.getpass("Enter Administrator password: ")
        return bootstrap_admin(
            full_name=args.full_name,
            email=args.email,
            password=password,
        )

    if args.command == "reset-admin-password":
        new_password = getpass.getpass("Enter new Administrator password: ")
        confirm_password = getpass.getpass("Confirm new Administrator password: ")
        return reset_admin_password(
            email=args.email,
            new_password=new_password,
            confirm_password=confirm_password,
        )

    if args.command in ("seed-demo", "clean-demo"):
        if SessionLocal is None:
            print("Error: DATABASE_URL is not configured.", file=sys.stderr)
            return 1
        from app.demo_seed import clean_demo_dataset, seed_demo_dataset

        db = SessionLocal()
        try:
            result = (
                seed_demo_dataset(db)
                if args.command == "seed-demo"
                else clean_demo_dataset(db)
            )
            print(result)
            return 0
        except Exception as exc:
            db.rollback()
            print(f"Error: {exc}", file=sys.stderr)
            return 1
        finally:
            db.close()

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
