# Siperindu Scraper — Kalimantan Selatan

Toolkit scraping data **SIPERINDU** (https://siperindu.online) berbasis
[**Scrapling**](https://github.com/D4Vinci/Scrapling), difokuskan untuk wilayah
**Kalimantan Selatan** (kode provinsi `63`), termasuk seluruh kabupaten/kota.

> Dokumentasi teknis lengkap (peta situs, endpoint, jebakan, resep) ada di
> **[`AGENTS.md`](AGENTS.md)**. Baca itu dulu sebelum menambah scraper.

## Fitur

- HTTP fetcher cepat + sopan (`PoliteClient`: rate-limit & retry) — data situs ini
  disajikan sebagai HTML via AJAX, jadi **tidak butuh browser** untuk mayoritas data.
- Parser siap pakai: capaian indikator per pilar, daftar kabupaten/kota, tabel HTML.
- Output **CSV + JSON** di `data/`.
- Contoh end-to-end Kalsel sudah terbukti jalan.

## Prasyarat

- Python **3.10+** (proyek memakai venv Python 3.13).
- Git (opsional, untuk clone Scrapling dari source).

## Instalasi

```bash
# 1) Buat & aktifkan virtualenv
python3 -m venv .venv
source .venv/Scripts/activate      # Windows Git-Bash
# .venv\Scripts\activate.bat       # Windows CMD
# source .venv/bin/activate        # Linux/macOS

# 2) Install dependency Python
pip install -r requirements.txt

# 3) (Opsional) Install browser untuk fetcher stealth / render JS
scrapling install
```

> Browser **hanya** diperlukan untuk halaman yang benar-benar menggambar data lewat
> JS (peta/piramida interaktif). Data tabel/capaian utama cukup HTTP biasa.

## Menjalankan demo

```bash
python scrape_demo_kalsel.py
# atau
python -m scraper demo
```

Hasil demo tersimpan di:

```
data/parsed/kalsel_kabupaten.csv|.json
data/parsed/kalsel_capaian_indikator.csv|.json
data/parsed/kalsel_pilar_ringkas.csv
data/parsed/kalsel_tfr_2025_per_kabupaten.csv|.json
data/raw/   (HTML mentah untuk audit)
```

## Crawler matriks lengkap (semua indikator × tahun)

`crawl_matrix_kalsel.py` mengumpulkan **seluruh indikator aktif × semua tahun
yang tersedia × semua kab/kota Kalsel** dari `dashboard/table_kab.php`.

```bash
# 1) lihat skala dulu (tanpa menarik data)
python crawl_matrix_kalsel.py --dry-run

# 2) jalankan crawl penuh (RESUMABLE — aman dihentikan lalu dijalankan ulang)
python crawl_matrix_kalsel.py

# opsi lain
python crawl_matrix_kalsel.py --only 9,29,44        # sebagian indikator
python crawl_matrix_kalsel.py --delay 0.6-1.2        # atur jeda (detik)
python crawl_matrix_kalsel.py --max-jobs 30          # uji cepat
python crawl_matrix_kalsel.py --save-raw             # simpan HTML mentah
```

Output di `data/parsed/`:

| Berkas | Isi |
|---|---|
| `kalsel_matrix_long.csv/.json` | satu baris per observasi: `indikator_kode, indikator, tahun, no, wilayah, nilai, nilai_num, sumber` |
| `kalsel_matrix_wide.csv` | pivot: baris = wilayah, kolom = `"<kode> <nama> [tahun]"` |
| `kalsel_matrix_summary.json` | ringkasan cakupan, jumlah baris, error, per-indikator |

Progres disimpan ke `_kalsel_matrix_checkpoint.json` + `_kalsel_matrix_results.jsonl`,
jadi crawl panjang bisa dilanjutkan tanpa mengulang. Skala tipikal: **57 indikator →
±416 tugas (indikator×tahun) → ±5.400 observasi (13 wilayah)**.

## Analisis & visualisasi

Setelah matriks tersedia, jalankan:

```bash
python analyze_kalsel.py
```

Menghasilkan di `data/analysis/`:

| Berkas | Isi |
|---|---|
| `kalsel_analysis_report.md` | laporan lengkap (peringkat pilar, sub-pilar, sorotan, tren, catatan) |
| `composite_index_pilar.csv` | **indeks komposit berbobot pilar BKKBN** (metode utama) |
| `pillar_scores.csv` | skor tiap sub-pilar (5 pilar) per wilayah |
| `indicator_pilar_map.csv` | audit pemetaan indikator → pilar (+ arah, status komposit) |
| `composite_index.csv` | indeks komposit sama-bobot (pembanding) |
| `latest_value.csv` / `latest_year.csv` | nilai & tahun terbaru per wilayah × indikator |
| `normalized_scores.csv` | skor ternormalisasi min–max (arah diseragamkan) |
| `indicator_rankings.csv` | peringkat wilayah tiap indikator |
| `trends_mean.csv` | tren rata-rata antar-wilayah per indikator per tahun |
| `descriptive_stats.csv`, `correlation_latest.csv`, `analysis_summary.json` | statistik & korelasi |
| `charts/01..07_*.png` | 7 grafik: komposit, heatmap, nilai terbaru, tren, korelasi, peringkat pilar, skor sub-pilar |

**Metodologi:** nilai terbaru per indikator; normalisasi min–max antar 13 wilayah; indikator
"lower-is-better" dibalik. **Indeks utama = berbobot pilar BKKBN**: tiap indikator dipetakan ke
salah satu dari 5 pilar (Kuantitas, Kualitas, Keluarga, Persebaran, Adminduk) → skor sub-pilar =
rata-rata indikator pada pilar → indeks = rata-rata berbobot antar pilar. Indeks turunan lintas-pilar
(IPM/IPG/IDG/IPBK) dikeluarkan agar tidak double-count. Pemetaan & bobot dapat diubah di
`scraper/analysis.py` (`PILAR_MAP`, `PILAR_WEIGHTS`, `COMPOSITE_CODES`, `INDICATOR_META`).


## Struktur

```
scraper/
  config.py     # BASE_URL, KALSEL_KODE=63, delay/retry, path
  client.py     # PoliteClient (Fetcher + throttle + retry)
  parsers.py    # parse_wpi_wil, parse_table_kab, parse_daerah_options, ...
  matrix.py     # crawler matriks penuh (resumable)
  analysis.py   # analisis: indeks komposit, peringkat, tren, korelasi
  charts.py     # grafik matplotlib
  utils.py      # save_csv / save_json / save_raw
  __main__.py   # `python -m scraper [demo|matrix]`
scrape_demo_kalsel.py     # demo pipeline
crawl_matrix_kalsel.py    # CLI crawler matriks
analyze_kalsel.py         # CLI analisis & visualisasi
AGENTS.md
requirements.txt
```

## Dashboard UI

```bash
python build_dashboard.py   # generate data/dashboard/index.html dari data/parsed + data/analysis
```

Buka `data/dashboard/index.html` di browser (satu file mandiri, data tertanam —
tidak perlu server). Isi: KPI cakupan, peringkat komposit berbobot pilar, detail
wilayah (radar 5 pilar + nilai terbaru), explorer indikator per tahun + tren,
peta choropleth 13 kab/kota (geometri SVG asli SIPERINDU, klik = detail wilayah),
tabel 3.093 observasi matriks (filter + ekspor CSV), capaian provinsi.
Regenerate setiap habis crawl (`crawl_matrix_kalsel.py`) / analisis (`analyze_kalsel.py`).

## Integrasi MCP (Scrapling MCP server)

Scrapling menyediakan MCP server agar agen AI (Claude/Cursor/Pi, dll.) bisa
melakukan scraping interaktif (HTTP, browser, sesi login, screenshot). Setelah
`pip install "scrapling[ai]"`, daftarkan server di konfigurasi MCP aplikasi Anda
dengan perintah:

```
scrapling-mcp
```

Lihat `AGENTS.md` §9 dan dokumentasi resmi:
https://scrapling.readthedocs.io/en/latest/ai/mcp-server.html

## Etika

Hanya scraping **data publik**, dengan rate-limit sopan, tanpa login ke area akun.
Detail di `AGENTS.md` §7.

## Lisensi / kredit

- Scrapling © D4Vinci (BSD-3-Clause) — https://github.com/D4Vinci/Scrapling
- Data milik SIPERINDU / BKKBN. Gunakan secara bertanggung jawab.
