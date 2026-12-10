# AGENTS.md — Panduan Scraping SIPERINDU (siperindu.online)

Dokumen ini adalah **peta kerja** untuk siapa pun (manusia atau agen AI) yang akan
melakukan scraping data dari **https://siperindu.online** — aplikasi SIPERINDU
(Sistem Informasi Kependudukan) milik BKKBN.

**Fokus wilayah:** **Kalimantan Selatan** (kode provinsi **`63`**), termasuk seluruh
kabupaten/kota di dalamnya.

> Baca dokumen ini dulu sebelum menulis scraper baru. Sebagian besar endpoint sudah
> dipetakan, dan ada jebakan (data via AJAX, file `.xls` yang rusak, map/piramida
> berbasis JS) yang bisa membuang waktu bila tidak diketahui.

---

## 1. Ringkasan arsitektur situs (PENTING)

- Situs ini **PHP klasik + jQuery + Bootstrap**, bukan SPA.
- **Data TIDAK ada di HTML awal.** Halaman dashboard memuat data belakangan lewat
  **AJAX `POST`** ke endpoint PHP relatif, kemudian menyuntikkan HTML hasilnya ke
  `<div id="isi">`.
- **Karena itu:** cukup pakai **HTTP request biasa** lalu **parse HTML** hasilnya.
  Tidak perlu browser/JS rendering untuk mayoritas data. Browser hanya perlu untuk
  halaman yang benar-benar menggambar grafik secara dinamis (lihat §5).
- Respons hampir selalu **HTML**, bukan JSON. Data diekstrak dari tabel/div/SVG.
- Contoh: kirim `POST /dashboard/ambil_nasional.php` dengan `indikator` & `tahun`,
  hasilnya HTML (peta/infografis), bukan JSON.

Semua request harus **sopan**: beri jeda acak antar-request, hormati batas laju, dan
jangan menembak ribuan request paralel (lihat §7).

---

## 2. Struktur proyek ini

```
Siperindu/
├── AGENTS.md                 # dokumen ini
├── README.md
├── requirements.txt
├── .venv/                    # virtual env (Python 3.13) — jangan di-commit
├── scraper/
│   ├── config.py             # BASE_URL, KALSEL_KODE=63, delay/retry, path data/
│   ├── client.py             # PoliteClient: Fetcher + rate-limit + retry
│   ├── parsers.py            # parse_wpi_wil, parse_daerah_options, parse_html_table
│   ├── utils.py              # save_csv / save_json / save_raw
│   ├── __main__.py           # `python -m scraper demo`
│   └── __init__.py
├── scrape_demo_kalsel.py     # DEMO end-to-end (kabupaten + capaian indikator + peta)
└── data/
    ├── raw/                  # HTML biner mentah per request (audit/debug)
    └── parsed/               # hasil akhir CSV + JSON
```

Cara pakai cepat:

```bash
# aktivasi venv (Windows / bash)
source .venv/Scripts/activate      # atau: .venv/Scripts/python.exe ...
pip install -r requirements.txt
scrapling install                  # OPSIONAL — hanya bila butuh browser

python scrape_demo_kalsel.py       # jalankan demo Kalsel
python -m scraper demo             # alternatif entry point
```

---

## 3. Peta modul menu & endpoint data

Menu "Dashboard/Situasi Kependudukan" di situs. Kolom **Endpoint** = file PHP yang
dipanggil halaman (relatif ke folder modulnya).

| Modul (menu) | Halaman | Endpoint data (POST) | Parameter | Bentuk respons |
|---|---|---|---|---|
| **Indikator Per Wilayah** | `/pilar` | `pilar/wpi.php` (nasional, `provinsi=1`) & `pilar/wpi_wil.php` (per wilayah) | `provinsi` (kode; Kalsel=`63`) | HTML accordion "CAPAIAN INDIKATOR …" (grid) |
| **Wilayah Per Indikator** | `/dashboard` | `dashboard/ambil_nasional.php` (peta/daftar tahun) & `ambil_<wilayah>.php` (Kalsel = `ambil_kalsel.php`) | `indikator`, `tahun`, `provinsi` | HTML infografis + **peta SVG** per kab/kota |
| **↳ Nilai per kab/kota (TABEL)** | `/dashboard` | **`dashboard/table_kab.php`** | `indikator`, `tahun`, `provinsi` | **HTML `<table>`** nilai per kab/kota ✅ |
| **↳ Nilai per provinsi (TABEL)** | `/dashboard` | **`dashboard/table_map.php`** | `indikator`, `tahun` | **HTML `<table>`** nilai per provinsi ✅ |
| Analisis — Indikator antar Wilayah | `/analisis` | `analisis/isi.php`, `isi_kab.php`, `isi_all.php`, `judul.php` | `indikator`, `tingkat`, `provinsi` | HTML tabel/analisis |
| Analisis — Pilar antar Wilayah | `/anpil` | `anpil/isi.php`, `isi_provinsi.php`, `isi_kab.php`, `isi_all.php`, `judul.php` | `tingkat`, `provinsi` | HTML |
| Graphic — Capaian | `/bar` | `bar/ambil_indikator.php`, `bar/isi.php`, `isi_ipbk.php` | `indikator`, `tingkat`, `provinsi`, `pilar` | HTML chart data (ApexCharts) |
| Graphic — Series | `/line` | `line/code.php` (POST `formData`) | varies | HTML/chart |
| Rapor | `/raport` | `raport/isi.php`, `raport/isi_kab.php` | `provinsi` | HTML |
| Rapor antar Wilayah | `/capaian` | **form POST ke `capaian/tampil.php`** | `tingkat`, `prov[]`, `kabupaten[]` | Halaman hasil |
| Rapor antar Indikator | `/capaian_ind` | **form POST ke `capaian_ind/tampil.php`** | `indikator`, `tingkat`, `prov[]`, `kabupaten[]` | Halaman hasil |
| Tabel Dinamis — Indikator per Wilayah | `/data2` | `data2/ambil_tahun.php` (+ `get_daerah.php`) | `provinsi` | HTML pemilih tahun/tabel |
| Tabel Dinamis — Wilayah per Indikator | `/data` | lihat §4 (open directory) | banyak | `.xls` / HTML tabel |
| Piramida Penduduk | `/piramida` | `piramida/piramida_nasional.php`, `piramida_daerah.php` (+ `get_daerah.php`) | `provinsi` (Kalsel=`63`) | HTML + **ApexCharts series** (di `<script>`) |
| Metadata | `/meta_data` | `meta_data/hasil_meta.php`, `detail_meta.php` | `nilai` | HTML |

**Daftar wilayah** (dipakai banyak modul):
`pilar/get_daerah.php` dengan `POST id=<kode_provinsi>&data=kabupaten`
→ HTML `<option value="63.xx">KAB./KOTA …</option>`.

**Kode provinsi penting:** `1` = NASIONAL, `63` = KALIMANTAN SELATAN.
Kab/kota Kalsel memakai kode `63.01`…`63.11`, `63.71`, `63.72`.

---

## 4. `/data/` — folder kerja yang TERBUKA (open directory listing)

`https://siperindu.online/data/` menampilkan **daftar file PHP** (tanpa proteksi).
Ini adalah kumpulan skrip backend/ekspor. Yang **berguna & berfungsi** untuk data:

| Endpoint | Output | Catatan |
|---|---|---|
| `data/provinsi.php` | **File `.xls`** (IPBK tiap Kab/Kota sebuah provinsi) | `content-disposition: attachment`. Untuk Kalsel coba `?provinsi=63` (belum tentu didukung — verifikasi). |
| `data/nasional.php` | **File `.xls`** (IPBK tiap provinsi) | 112 KB. |
| `data/tabel_indi.php` | **HTML = katalog wilayah** (515 baris kab/kota/kecamatan nasional; kolom `#`, `KAB / KOTA`) | Hanya **indeks wilayah**. Param `provinsi`/`indikator` **tidak** menambah kolom nilai (sudah diuji). Berguna untuk daftar referensi wilayah, bukan sumber nilai. |
| `data/tabel_dimensi.php` | Sama: katalog wilayah / kerangka tabel IPBK reformulasi | Tanpa kolom nilai pada request polos. |
| `data/ambil_tahun.php` | HTML pemilih tahun | Dipakai `/data2`. |

**Jebakan yang sudah diuji (jangan buang waktu):**
- `csv_provinsi.php`, `csv.php` → **"Database Connection Error: Access denied for user 'root'"** (butuh kredensial DB lokal server). Tidak bisa dipakai.
- `xml2_provinsi.php` → **HTTP 500**.
- File `.xls` dari `provinsi.php`/`nasional.php` dilaporkan sebagai
  `application/vnd...spreadsheetml.sheet` tetapi **sebenarnya berformat OLE2/Excel-97
  yang korup** → `xlrd`/`openpyxl` sering **gagal parse** (`CompDocError: Workbook
  corruption`). **Andalkan `tabel_indi.php` / `tabel_dimensi.php` (HTML) sebagai
  sumber utama**, dan perlakuan `.xls` sebagai bonus opsional.
- Banyak file di folder ini adalah skrip internal/berbahaya dijalankan sembarangan
  (`ekspor*.php`, `pdf*.php`, `aksi*.php`, `cb.php`, `cek_wa.php`, dll). **Jangan
  panggil** kecuali sudah jelas aman & perlu.

> Untuk **nilai per kab/kota**, andalkan `wpi_wil.php` (capaian indikator tingkat
> provinsi) + endpoint modul spesifik (mis. `capaian/tampil.php` untuk "Tabulasi
> Pencapaian", `dashboard/ambil_kalsel.php` untuk peta). `tabel_indi.php` /
> `tabel_dimensi.php` **hanya katalog wilayah**, bukan nilai. Matriks penuh
> indikator × kab/kota masih perlu pemetaan endpoint tambahan (lihat §9).

---

## 5. Halaman yang butuh perhatian khusus

- **Peta capaian (`ambil_kalsel.php`)** → HTML berisi **SVG**; tiap kabupaten adalah
  `<path data-name="Kab Tanah Laut 01" fill="#21ae41" …>`. Warna = kelas risiko
  (legenda: NORMAL/WASPADA/SIAGA/AWAS). **Nilai angka** tiap kabupaten umumnya tidak
  ada di HTML statis (hanya warna). Untuk nilai numerik per kab/kota, lebih baik pakai
  `wpi_wil.php` (provinsi) atau `tabel_*`. Jika butuh nilai peta, pertimbangkan
  `StealthyFetcher` (render JS) — **hanya bila benar-benar perlu**.
- **Piramida (`piramida_daerah.php`)** → data grafik ada di blok `<script>` ApexCharts
  (`series`, `categories`). Nilainya bisa diekstrak dengan regex dari script atau
  render via browser.
- **`/line`, `/bar`** → chart berbasis JS; data sering dibentuk di JS. Perlu inspeksi
  `code.php`/`isi.php` lebih lanjut atau render browser.

Prinsip: **coba HTTP + parse HTML dulu**; baru pakai `StealthyFetcher` bila elemen
data benar-benar tidak muncul tanpa JS.

---

## 6. Resep Scrapling (siap pakai)

### 6.1 HTTP + parse (cukup untuk mayoritas data)

```python
from scraper.client import PoliteClient
from scraper.parsers import parse_wpi_wil, parse_daerah_options

client = PoliteClient()  # rate-limit + retry otomatis

# Capaian indikator Provinsi Kalsel
resp = client.post("/pilar/wpi_wil.php", data={"provinsi": "63"})
data = parse_wpi_wil(resp.html_content)
print(data["judul"])                      # "CAPAIAN INDIKATOR PROVINSI KALIMANTAN SELATAN"
for row in data["indikator"]:
    print(row["indikator"], row["capaian"], row["tahun"], row["status"])

# Daftar kab/kota Kalsel
resp = client.post("/pilar/get_daerah.php", data={"id": "63", "data": "kabupaten"})
kab = parse_daerah_options(resp.html_content)
```

### 6.1b Nilai indikator per kabupaten/kota (sumber tabel utama) ⭐

```python
from scraper.parsers import parse_table_kab

# TFR (indikator 9) tahun 2025 untuk seluruh kab/kota Kalsel:
resp = client.post("/dashboard/table_kab.php",
                   data={"indikator": "9", "tahun": "2025", "provinsi": "63"})
tbl = parse_table_kab(resp.html_content)
print(tbl["judul"])            # "TABEL INDIKATOR FERTILITAS TOTAL/TFR | ... | TAHUN 2025"
for r in tbl["rows"]:          # [{'no','wilayah','nilai','tahun','sumber'}, ...]  (13 kab/kota)
    print(r["wilayah"], r["nilai"])
```

Untuk **matriks Kalsel lengkap**: loop `indikator` × `tahun` (lihat katalog §6.6),
panggil `table_kab.php` (+ `provinsi=63`), kumpulkan semua `rows`. Contoh skala penuh:
**57 indikator aktif × 19 tahun ≈ 1083 request** — jalankan dengan `PoliteClient`.

### 6.2 Fetcher mentah (Scrapling langsung)

```python
from scrapling.fetchers import Fetcher

page = Fetcher.post("https://siperindu.online/dashboard/ambil_nasional.php",
                    data={"indikator": "9", "tahun": "2025"})
# CSS selector gaya Scrapy/Parsel:
judul = page.css("h4::text").get()
svg_names = page.css("path::attr(data-name)").getall()
```

### 6.3 Browser (hanya bila perlu render JS)

```python
from scrapling.fetchers import StealthyFetcher

page = StealthyFetcher.fetch(
    "https://siperindu.online/piramida/",
    headless=True,
    network_idle=True,
)
# lalu interaksi/parse setelah JS jalan
```

### 6.4 Tabel generik & katalog wilayah

```python
from scraper.parsers import parse_html_table, filter_rows

# tabel_indi = katalog wilayah (515 baris). Contoh filter entri Kalsel:
rows = parse_html_table(client.get("/data/tabel_indi.php").html_content)
# NB: tabel ini TIDAK memuat nilai indikator; hanya indeks wilayah.
kalsel_terkait = filter_rows(rows, column_contains="KAB", needle="KALIMANTAN")
print(len(rows), "baris katalog;", len(kalsel_terkait), "terkait KALIMANTAN")
```

> `filter_rows` berguna untuk memilah baris tabel berdasarkan kolom. Untuk nilai
> capaian gunakan `wpi_wil.php` (§6.1) atau `table_kab.php` (§6.1b).

### 6.6 Katalog indikator & tahun (untuk loop)

```python
from scraper.parsers import parse_indikator_options, parse_tahun_options

indikator = parse_indikator_options(client.get("/dashboard/").html_content)   # 57 aktif
tahun = parse_tahun_options(client.post("/dashboard/ambil_nasional.php",
                                         data={"indikator": "9", "tahun": "2025"}).html_content)  # 19 tahun
# Loop matriks: for kode in indikator: for th in tahun: table_kab.php?provinsi=63
```

### 6.5 Referensi API Scrapling
- Parser/selection: `page.css(...)`, `page.xpath(...)`, `::text`, `::attr(x)`, `.get()`, `.getall()`
- Fetchers: `Fetcher` (HTTP, cepat), `StealthyFetcher` (browser stealth/Cloudflare)
- Spiders (kalau perlu crawl besar): `scrapling.spiders.Spider`
- Docs: https://scrapling.readthedocs.io/en/latest/

---

## 7. Aturan etika & kesopanan (WAJIB)

1. **Rate-limit**: pakai `PoliteClient` (delay acak 1–2,5 dtk, retry backoff). Jangan
   menembak paralel agresif.
2. **Identitas jelas**: sertakan User-Agent yang menyebut tujuan riset (lihat
   `config.USER_AGENT`).
3. **Hanya data publik** dashboard. **Jangan** login ke area `/2023/pb/*` atau mengakses
   data akun/pribadi.
4. Hormati `robots.txt` bila nanti tersedia (saat ini 404).
5. Simpan hasil di `data/`, jangan commit data mentah besar (lihat `.gitignore`).
6. Bila server mulai lambat/berkedip (rate-limit), **perlambat/berhenti**.

---

## 8. Konvensi output

- **Raw** HTML → `data/raw/<topik>.html` (untuk audit/debug).
- **Parsed** → `data/parsed/<topik>.csv` **dan** `.json`.
- CSV ditulis `utf-8-sig` (BOM) agar rapi di Excel.
- Kolom kanonik capaian indikator:
  `pilar, no, indikator, capaian, tahun, sumber, status`.

---

## 9. Status & langkah berikutnya

**Sudah terbukti jalan (demo):**
- Daftar 13 kab/kota Kalsel ✅ (`data/parsed/kalsel_kabupaten.*`)
- Capaian indikator Provinsi Kalsel: 6 pilar, 44 indikator (capaian/tahun/sumber/status) ✅
  (`data/parsed/kalsel_capaian_indikator.*`, `kalsel_pilar_ringkas.csv`)
- Peta capaian TFR 2025 (raw SVG) tersimpan ✅ (`data/raw/kalsel_peta_tfr_2025.*`)

**Belum dibuat (kerangka siap diperluas saat diperintahkan):**
- Crawler modul **non-tabel** (analisis, rapor awal-warning, piramida, metadata) untuk
  Kalsel — `table_kab.php` sudah menutup kebutuhan nilai per kab/kota.
- Ekstraksi nilai numerik dari peta SVG & piramida (butuh render JS/regex) — umumnya
  tidak perlu karena angka per kab sudah didapat via `table_kab.php`.
- Integrasi MCP Scrapling (lihat README) untuk scraping interaktif.

### Crawler matriks lengkap (SUDAH ADA)

`scraper/matrix.py` + `crawl_matrix_kalsel.py` — mengumpulkan semua indikator aktif ×
tahun tersedia × kab/kota Kalsel dari `table_kab.php`, resumable (checkpoint + JSONL),
menghasilkan `kalsel_matrix_long.csv/.json`, `kalsel_matrix_wide.csv`, dan
`kalsel_matrix_summary.json`. Jalankan `python crawl_matrix_kalsel.py --dry-run` untuk
melihat skala, lalu tanpa `--dry-run` untuk crawl penuh.

### Analisis & visualisasi (SUDAH ADA)

`analyze_kalsel.py` + `scraper/analysis.py` + `scraper/charts.py` mengubah matriks menjadi:
peringkat **indeks komposit berbobot pilar BKKBN** (`composite_index_pilar.csv`), skor sub-pilar
(`pillar_scores.csv`), peringkat per indikator, tren, korelasi, laporan markdown, dan 7 grafik PNG
di `data/analysis/`. Pemetaan indikator→pilar & bobot ada di `scraper/analysis.py` (`PILAR_MAP`,
`PILAR_WEIGHTS`, `COMPOSITE_CODES`).

Saat menambah modul baru: **petakan endpoint dulu** (§3), simpan raw, tulis parser di
`scraper/parsers.py`, dan tambahkan fungsi ke skrip driver.

---

## 10. Tooling yang sudah terpasang di environment ini

- **Scrapling** `0.5.3` di `.venv/` (Python 3.13).
- **Scrapling MCP server** — sudah di-mount di sesi Pi (`scrapling-mcp.exe`, transport
  stdio, **17 tools**). Tool penting untuk scraping interaktif:
  - `make_request` — HTTP request + `css_selector` (tanpa JS) → paling ringan, cocok
    untuk endpoint HTML situs ini.
  - `browser_fetch_once` / `browser_open` + `browser_actions` — render JS (untuk peta/
    piramida bila butuh nilai dinamis).
  - `list_sessions` / `close_session` — kelola sesi.
  Verifikasi cepat (berhasil diuji): `make_request(url="/pilar/wpi_wil.php", method="POST",
  data={provinsi:"63"}, css_selector="h4")` → `CAPAIAN INDIKATOR PROVINSI KALIMANTAN SELATAN`.
  Bila sesi Pi di-restart dan MCP hilang, mount ulang:
  `o2ctl mcp mount scrapling -- "<abs>/Siperindu/.venv/Scripts/scrapling-mcp.exe"`.
- **Agent Skill resmi Scrapling** `scrapling-official` (v0.5.3) di
  `~/.agents/skills/Scrapling-Skill/` (SKILL.md + `references/` + `examples/`).
  Berisi panduan API lengkap (fetching, parsing, spiders, MCP) — rujukan cepat bila
  butuh API Scrapling terbaru.
