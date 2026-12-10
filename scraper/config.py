"""Konfigurasi global untuk scraper SIPERINDU."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

# --- Site ---------------------------------------------------------------
BASE_URL = "https://siperindu.online"

# Target utama: Kalimantan Selatan
KALSEL_KODE = "63"
KALSEL_NAMA = "KALIMANTAN SELATAN"

# --- Politeness ---------------------------------------------------------
# Jeda acak antar-request (detik) agar tidak membebani server.
DEFAULT_DELAY_RANGE = (1.0, 2.5)
DEFAULT_RETRIES = 3
RETRY_BACKOFF = 2.0  # detik, dikali percobaan ke-n
REQUEST_TIMEOUT = 40  # detik
USER_AGENT = "SiperinduResearchBot/0.1 (+local academic research; polite)"


@dataclass(frozen=True)
class Wilayah:
    kode: str
    nama: str


# Data folder default
PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"
RAW_DIR = DATA_DIR / "raw"
PARSED_DIR = DATA_DIR / "parsed"


def ensure_dirs() -> None:
    for d in (DATA_DIR, RAW_DIR, PARSED_DIR):
        d.mkdir(parents=True, exist_ok=True)
