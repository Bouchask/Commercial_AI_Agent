"""Prepare a local development environment without default login credentials."""
import argparse
from getpass import getpass
import os
from pathlib import Path
import secrets

from pydantic import EmailStr, TypeAdapter
from werkzeug.security import generate_password_hash


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--email", type=TypeAdapter(EmailStr).validate_python)
    parser.add_argument("--role", choices=["SALES", "ADMIN", "AGENT"], default="SALES")
    args = parser.parse_args()
    backend = Path(__file__).resolve().parents[1]
    if Path.cwd().resolve() != backend.parent:
        parser.error("Lancer depuis la racine du dépôt.")
    path = backend / ".env"
    if not path.exists():
        template = (backend / ".env.example").read_text(encoding="utf-8")
        with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w") as env:
            env.write(template.replace("JWT_SECRET=\n", f"JWT_SECRET={secrets.token_hex(48)}\n"))
        print("backend/.env créé.")
    if not args.email:
        return

    from backend.config.settings import settings
    if settings.APP_ENV != "development" or not settings.DATABASE_URL.startswith("sqlite:///"):
        parser.error("Création de compte réservée au développement local SQLite.")
    from backend.database.connection import engine, SessionLocal
    from backend.database.catalogue import seed_catalogue
    from backend.models import Base, User

    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        if db.query(User).filter_by(email=args.email).first():
            parser.error("Ce compte existe déjà. Aucun changement.")
        password = getpass("Mot de passe local (12 à 256 caractères) : ")
        if not 12 <= len(password) <= 256 or password != getpass("Confirmer : "):
            parser.error("Longueur incorrecte ou confirmation différente.")
        seed_catalogue(db)
        db.add(User(email=args.email, role=args.role, is_active=True,
                    hashed_password=generate_password_hash(password)))
        db.commit()
        print(f"Compte local créé ({args.role}).")


if __name__ == "__main__":
    main()
