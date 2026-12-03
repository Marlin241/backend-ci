"""Heure courante. Toutes les dates sont stockées en UTC, sans fuseau."""
from datetime import UTC, datetime


def maintenant() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None)
