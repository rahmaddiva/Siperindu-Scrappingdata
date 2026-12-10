"""Entry point: ``python -m scraper``.

Subcommands:
  demo     -> pipeline contoh Kalimantan Selatan (kabupaten + capaian + TFR)
  matrix   -> crawler matriks lengkap (semua indikator × tahun), resumable
"""

from __future__ import annotations

import sys


def main() -> int:
    args = sys.argv[1:]
    cmd = args[0] if args else "demo"
    if cmd in ("demo", "kalsel"):
        from scrape_demo_kalsel import main as demo_main

        return demo_main()
    if cmd == "matrix":
        from crawl_matrix_kalsel import main as matrix_main

        # teruskan argumen sisa ke parser matrix
        sys.argv = [sys.argv[0]] + args[1:]
        return matrix_main()
    print("Penggunaan: python -m scraper [demo|matrix] [opsi...]")
    print("  demo    -> pipeline contoh Kalimantan Selatan")
    print("  matrix  -> crawler matriks lengkap (lihat --help)")
    return 1


if __name__ == "__main__":
    sys.exit(main())
