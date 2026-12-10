"""CLI crawler matriks lengkap KALIMANTAN SELATAN.

Contoh:
    # lihat dulu skala (jumlah indikator x tahun, tanpa menarik data)
    .venv/Scripts/python.exe crawl_matrix_kalsel.py --dry-run

    # jalankan crawl penuh (resumable; aman dihentikan lalu dilanjutkan)
    .venv/Scripts/python.exe crawl_matrix_kalsel.py

    # hanya beberapa indikator (kode dipisah koma)
    .venv/Scripts/python.exe crawl_matrix_kalsel.py --only 9,29,44

    # atur jeda (detik) & batasi jumlah tugas (untuk uji cepat)
    .venv/Scripts/python.exe crawl_matrix_kalsel.py --delay 0.7-1.5 --max-jobs 30
"""

from __future__ import annotations

import argparse
import logging
import sys

from scraper import config
from scraper.matrix import run_matrix


def _parse_delay(s: str) -> tuple[float, float]:
    if "-" in s:
        lo, hi = s.split("-", 1)
        return (float(lo), float(hi))
    v = float(s)
    return (v, v)


def main() -> int:
    ap = argparse.ArgumentParser(description="Crawler matriks SIPERINDU (Kalsel).")
    ap.add_argument("--provinsi", default=config.KALSEL_KODE, help="kode provinsi (default 63)")
    ap.add_argument("--only", default=None, help="kode indikator dipisah koma, mis. 9,29,44")
    ap.add_argument("--delay", default="0.7-1.5", help="rentang jeda detik antar-request (default 0.7-1.5)")
    ap.add_argument("--max-jobs", type=int, default=None, help="batasi jumlah tugas (uji cepat)")
    ap.add_argument("--dry-run", action="store_true", help="hitung skala tanpa menarik data")
    ap.add_argument("--save-raw", action="store_true", help="simpan HTML mentah tiap request")
    ap.add_argument("--gapfill", action="store_true",
                    help="sapu indikator tanpa baris di semua tahun global (lengkapi data terlewat)")
    ap.add_argument("--out-prefix", default="kalsel_matrix")
    args = ap.parse_args()

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        datefmt="%H:%M:%S",
    )
    only = [s.strip() for s in args.only.split(",")] if args.only else None
    summary = run_matrix(
        provinsi=args.provinsi,
        out_prefix=args.out_prefix,
        delay_range=_parse_delay(args.delay),
        only=only,
        dry_run=args.dry_run,
        max_jobs=args.max_jobs,
        save_raw=args.save_raw,
        gapfill=args.gapfill,
    )
    if args.dry_run:
        print(f"DRY-RUN: {summary['indicators']} indikator, "
              f"{summary['jobs']} tugas (indikator×tahun), "
              f"{summary['years_total']} tahun total.")
    else:
        print(f"SELESAI: {summary['observasi']} observasi, {summary['wilayah']} wilayah, "
              f"{summary['kolom_wide']} kolom, errors={len(summary['errors'])}, "
              f"{summary['elapsed_sec']}s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
