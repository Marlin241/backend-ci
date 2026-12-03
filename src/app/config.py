"""Configuration lue dans les variables d'environnement."""
import os

from sqlalchemy.engine import URL


def url_base_de_donnees() -> str | URL:
    """DATABASE_URL si définie, sinon DB_HOST et compagnie, sinon SQLite local."""
    if url := os.getenv("DATABASE_URL"):
        return url
    if hote := os.getenv("DB_HOST"):
        return URL.create(
            "postgresql+psycopg",
            username=os.getenv("DB_USER", "biblioticket"),
            password=os.environ["POSTGRES_PASSWORD"],
            host=hote,
            port=int(os.getenv("DB_PORT", "5432")),
            database=os.getenv("DB_NAME", "biblioticket"),
        )
    return "sqlite:///./biblioticket.db"


VERSION = os.getenv("APP_VERSION", "dev")
