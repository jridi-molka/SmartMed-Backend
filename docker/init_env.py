"""Génère uniquement le .env Docker, sans écraser un fichier existant."""
import os
import secrets
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def generate(root: Path) -> None:
    content = (root / ".env.example").read_text(encoding="utf-8")
    for key in ("POSTGRES_PASSWORD", "APP_DB_PASSWORD", "SECRET_KEY"):
        content = content.replace(f"{key}=\n", f"{key}={secrets.token_hex(32)}\n")
    fd = os.open(root / ".env", os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as target:
        target.write(content)


if __name__ == "__main__":
    try:
        generate(ROOT)
    except FileExistsError:
        raise SystemExit("Le fichier .env existe déjà. Aucune modification.")
    print("Configuration Docker créée. Ne pas partager le fichier .env.")
