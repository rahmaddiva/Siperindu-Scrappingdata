"""Demo pipeline scraping SIPERINDU untuk wilayah KALIMANTAN SELATAN (kode 63).

Menjalankan alur end-to-end dengan Scrapling:

1. Ambil daftar kabupaten/kota Kalsel           (/pilar/get_daerah.php)
2. Ambil capaian indikator Provinsi Kalsel      (/pilar/wpi_wil.php)
3. Ambil contoh peta capaian per indikator/tahun (/dashboard/ambil_kalsel.php)

Semua raw disimpan di ``data/raw/`` lalu versi ter-parse di ``data/parsed/``
(CSV + JSON). Jalankan dari root proyek:

    .venv/Scripts/python.exe scrape_demo_kalsel.py
"""

from __future__ import annotations

import logging
import sys
from pathlib import Path

from scraper import config
from scraper.client import PoliteClient
from scraper.parsers import (
    parse_daerah_options,
    parse_indikator_options,
    parse_table_kab,
    parse_tahun_options,
    parse_wpi_wil,
)
from scraper.utils import save_csv, save_json, save_raw

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger("demo")


def main() -> int:
    config.ensure_dirs()
    client = PoliteClient()
    kode = config.KALSEL_KODE

    # 1) Daftar kabupaten/kota Kalsel -------------------------------------
    log.info("Mengambil daftar kabupaten/kota Kalsel (kode %s)...", kode)
    resp = client.post("/pilar/get_daerah.php", data={"id": kode, "data": "kabupaten"})
    raw_html = resp.html_content
    save_raw(raw_html, config.RAW_DIR / "kalsel_kabupaten.html")
    kab = parse_daerah_options(raw_html)
    save_json(kab, config.PARSED_DIR / "kalsel_kabupaten.json")
    save_csv(kab, config.PARSED_DIR / "kalsel_kabupaten.csv", fieldnames=["kode", "nama"])
    log.info("  -> %d kabupaten/kota Kalsel tersimpan.", len(kab))

    # 2) Capaian indikator Provinsi Kalsel --------------------------------
    log.info("Mengambil capaian indikator Provinsi Kalsel (wpi_wil)...")
    resp = client.post("/pilar/wpi_wil.php", data={"provinsi": kode})
    raw_html = resp.html_content
    save_raw(raw_html, config.RAW_DIR / "kalsel_capaian_indikator.html")
    data = parse_wpi_wil(raw_html)
    save_json(data, config.PARSED_DIR / "kalsel_capaian_indikator.json")
    save_csv(
        data["indikator"],
        config.PARSED_DIR / "kalsel_capaian_indikator.csv",
        fieldnames=["pilar", "no", "indikator", "capaian", "tahun", "sumber", "status"],
    )
    save_csv(
        data["pilar"],
        config.PARSED_DIR / "kalsel_pilar_ringkas.csv",
        fieldnames=["pilar", "jumlah_indikator", "skor_pilar"],
    )
    log.info("  -> %s", data["judul"])
    log.info("  -> %d pilar, %d baris indikator tersimpan.", len(data["pilar"]), len(data["indikator"]))

    # 3) Contoh peta capaian per indikator/tahun (raw; nilai ada di SVG) ---
    log.info("Mengambil contoh peta capaian: indikator TFR (9) tahun 2025...")
    resp = client.post(
        "/dashboard/ambil_kalsel.php",
        data={"indikator": "9", "tahun": "2025", "provinsi": kode},
    )
    save_raw(resp.html_content, config.RAW_DIR / "kalsel_peta_tfr_2025.html")
    log.info("  -> raw peta tersimpan (warna/legenda per kabupaten ada di SVG).")

    # 4) Nilai per kabupaten/kota (contoh: TFR tahun 2025) -----------------
    #    /dashboard/table_kab.php = tabel HTML nilai indikator per kab/kota.
    log.info("Mengambil tabel nilai per kab/kota: TFR (9) tahun 2025...")
    resp = client.post(
        "/dashboard/table_kab.php",
        data={"indikator": "9", "tahun": "2025", "provinsi": kode},
    )
    save_raw(resp.html_content, config.RAW_DIR / "kalsel_table_kab_tfr_2025.html")
    tbl = parse_table_kab(resp.html_content, tahun="2025")
    save_json(tbl, config.PARSED_DIR / "kalsel_tfr_2025_per_kabupaten.json")
    save_csv(
        tbl["rows"],
        config.PARSED_DIR / "kalsel_tfr_2025_per_kabupaten.csv",
        fieldnames=["no", "wilayah", "nilai", "tahun", "sumber"],
    )
    log.info("  -> %s | %d kab/kota", tbl["judul"], len(tbl["rows"]))

    # 5) Katalog indikator (aktif) & tahun tersedia -----------------------
    log.info("Menyusun katalog indikator & tahun...")
    resp = client.get("/dashboard/")
    save_raw(resp.html_content, config.RAW_DIR / "dashboard_index.html")
    indikator = parse_indikator_options(resp.html_content)
    resp2 = client.post("/dashboard/ambil_nasional.php", data={"indikator": "9", "tahun": "2025"})
    tahun = parse_tahun_options(resp2.html_content)
    save_json(indikator, config.PARSED_DIR / "katalog_indikator.json")
    save_csv(indikator, config.PARSED_DIR / "katalog_indikator.csv", fieldnames=["kode", "nama"])
    save_json(tahun, config.PARSED_DIR / "katalog_tahun.json")
    log.info("  -> %d indikator aktif, %d tahun tersedia", len(indikator), len(tahun))

    print("\n=== Selesai. Hasil di folder data/parsed/ dan data/raw/ ===")
    return 0


if __name__ == "__main__":
    sys.exit(main())
