# Analisis & Visualisasi Matriks Kalsel (SIPERINDU)

- Sumber data: `data/parsed/kalsel_matrix_long.csv`
- Cakupan: **3093 observasi**, **49 indikator**, **13 kab/kota**, tahun **2010–2026**
- Wilayah: Kalimantan Selatan (kode 63), seluruh kab/kota.

## Metodologi (ringkas)

- Perbandingan antar-wilayah memakai **nilai terbaru yang tersedia** per indikator (vintage bervariasi — lihat `latest_year.csv`).
- Skor tiap indikator dinormalisasi **min–max antar 13 wilayah** (0..1); indikator **"makin rendah makin baik"** dibalik (1−x).
- **Indeks komposit** = rata-rata skor indikator berarah (asumsi heuristik). Arah indikator dapat diubah di `scraper/analysis.py::INDICATOR_META`.

## Indeks Komposit Berbobot Pilar BKKBN (metode utama)

**Bobot antar-pilar** — *interpretasi terarah prioritas Renstra Kemendukbangga/BKKBN 2025–2029 & Asta Cita 4/6; bukan bobot resmi yang dipublikasikan*:

| Pilar | Bobot | Dasar prioritas |
|---|---|---|
| Kuantitas | 0.22 | Sasaran Strategis 2 (menurunkan ASFR 15-19) & 4 (efektivitas KB/Kespro: unmet need, proporsi kebutuhan KB terpenuhi) - inti mandat pengendalian penduduk BKKBN. |
| Kualitas | 0.28 | Asta Cita 4 (penguatan SDM, pendidikan, kesehatan, kesetaraan gender) & Asta Cita 6 (pengurangan kemiskinan); pilar dengan cakupan indikator terluas. |
| Kel.Keluarga | 0.25 | Sasaran Strategis 1 (indeks iBangga) - mandat utama Kemendukbangga/BKKBN 2025-2029. |
| Persebaran | 0.13 | Pilar pendukung; indikator terbatas/tidak langsung (kepadatan, migrasi). |
| Adminduk | 0.12 | Fondasi/enabler (akta kelahiran/nikah/kematian, data kependudukan) yang menopang pilar lain. |

Tiap indikator dipetakan ke salah satu dari 5 pilar BKKBN; skor sub-pilar = rata-rata skor indikator pada pilar tsb; indeks akhir = rata-rata berbobot antar sub-pilar. Indikator turunan lintas-pilar (30, 31, 43, 52, 55) **dikeluarkan** agar tidak dihitung ganda.

| # | Wilayah | Indeks (bobot BKKBN) | #Pilar | Peringkat sama-bobot | Delta |
|---|---|---|---|---|---|
| 1 | KOTA BANJARBARU | 0.748 | 5 | 1 | 0 |
| 2 | KABUPATEN TABALONG | 0.696 | 5 | 3 | +1 |
| 3 | KABUPATEN BALANGAN | 0.660 | 5 | 2 | -1 |
| 4 | KABUPATEN HULU SUNGAI UTARA | 0.571 | 5 | 4 | 0 |
| 5 | KABUPATEN TANAH LAUT | 0.562 | 5 | 6 | +1 |
| 6 | KABUPATEN TANAH BUMBU | 0.537 | 5 | 8 | +2 |
| 7 | KABUPATEN TAPIN | 0.534 | 5 | 5 | -2 |
| 8 | KABUPATEN HULU SUNGAI SELATAN | 0.515 | 5 | 7 | -1 |
| 9 | KOTA BANJARMASIN | 0.441 | 5 | 9 | 0 |
| 10 | KABUPATEN HULU SUNGAI TENGAH | 0.411 | 5 | 10 | 0 |
| 11 | KABUPATEN BANJAR | 0.375 | 5 | 11 | 0 |
| 12 | KABUPATEN KOTABARU | 0.352 | 5 | 12 | 0 |
| 13 | KABUPATEN BARITO KUALA | 0.350 | 5 | 13 | 0 |

*(Delta positif = naik peringkat dibanding pembobotan sama-bobot.)*

**Skor sub-pilar (0-1):**

| Wilayah | Kuantitas | Kualitas | Kel.Keluarga | Persebaran | Adminduk |
|---|---|---|---|---|---|
| KABUPATEN BALANGAN | 0.71 | 0.64 | 0.53 | 1.00 | 0.52 |
| KABUPATEN BANJAR | 0.68 | 0.39 | 0.23 | 0.06 | 0.43 |
| KABUPATEN BARITO KUALA | 0.71 | 0.31 | 0.20 | 0.10 | 0.39 |
| KABUPATEN HULU SUNGAI SELATAN | 0.57 | 0.53 | 0.29 | 0.85 | 0.49 |
| KABUPATEN HULU SUNGAI TENGAH | 0.48 | 0.47 | 0.36 | 0.00 | 0.70 |
| KABUPATEN HULU SUNGAI UTARA | 0.64 | 0.45 | 0.59 | 0.53 | 0.72 |
| KABUPATEN KOTABARU | 0.46 | 0.43 | 0.22 | 0.32 | 0.28 |
| KABUPATEN TABALONG | 0.81 | 0.65 | 0.78 | 0.24 | 0.90 |
| KABUPATEN TANAH BUMBU | 0.61 | 0.52 | 0.50 | 0.26 | 0.82 |
| KABUPATEN TANAH LAUT | 0.77 | 0.62 | 0.35 | 0.17 | 0.91 |
| KABUPATEN TAPIN | 0.50 | 0.62 | 0.28 | 0.92 | 0.51 |
| KOTA BANJARBARU | 0.73 | 0.77 | 0.89 | 0.39 | 0.82 |
| KOTA BANJARMASIN | 0.29 | 0.63 | 0.35 | 0.44 | 0.47 |

## (Pembanding) Indeks Bila Bobot Pilar SAMA

| # | Wilayah | Indeks (bobot sama) |
|---|---|---|
| 1 | KOTA BANJARBARU | 0.721 |
| 2 | KABUPATEN BALANGAN | 0.680 |
| 3 | KABUPATEN TABALONG | 0.677 |
| 4 | KABUPATEN HULU SUNGAI UTARA | 0.587 |
| 5 | KABUPATEN TAPIN | 0.566 |
| 6 | KABUPATEN TANAH LAUT | 0.564 |
| 7 | KABUPATEN HULU SUNGAI SELATAN | 0.545 |
| 8 | KABUPATEN TANAH BUMBU | 0.543 |
| 9 | KOTA BANJARMASIN | 0.436 |
| 10 | KABUPATEN HULU SUNGAI TENGAH | 0.401 |
| 11 | KABUPATEN BANJAR | 0.357 |
| 12 | KABUPATEN KOTABARU | 0.342 |
| 13 | KABUPATEN BARITO KUALA | 0.340 |

## (Pembanding 2) Indeks Sama-Bobot per Indikator (v1)

| # | Wilayah | Indeks | #Indikator |
|---|---|---|---|
| 1 | KOTA BANJARBARU | 0.785 | 37 |
| 2 | KABUPATEN TABALONG | 0.706 | 38 |
| 3 | KABUPATEN BALANGAN | 0.633 | 38 |
| 4 | KABUPATEN TANAH LAUT | 0.602 | 38 |
| 5 | KABUPATEN HULU SUNGAI UTARA | 0.532 | 38 |
| 6 | KABUPATEN TANAH BUMBU | 0.525 | 37 |
| 7 | KOTA BANJARMASIN | 0.522 | 38 |
| 8 | KABUPATEN TAPIN | 0.511 | 38 |
| 9 | KABUPATEN HULU SUNGAI SELATAN | 0.501 | 38 |
| 10 | KABUPATEN HULU SUNGAI TENGAH | 0.480 | 37 |
| 11 | KABUPATEN BANJAR | 0.451 | 37 |
| 12 | KABUPATEN BARITO KUALA | 0.391 | 38 |
| 13 | KABUPATEN KOTABARU | 0.359 | 38 |

**Tertinggi (v1):** KOTA BANJARBARU (0.785) &nbsp;•&nbsp; **Terendah (v1):** KABUPATEN KOTABARU (0.359).

## Sorotan Indikator (nilai terbaru)

| Indikator | Terbaik | Terburuk | Rata-rata |
|---|---|---|---|
| 43 IPM | KOTA BANJARBARU (82.2) | KABUPATEN BARITO KUALA (72) | 75.5 |
| 17 Harapan Hidup | KOTA BANJARBARU (75.4) | KABUPATEN BARITO KUALA (72.8) | 74.2 |
| 26 Rata-rata Lama Sekolah | KOTA BANJARBARU (11) | KABUPATEN KOTABARU (7.56) | 8.52 |
| 9 TFR | KABUPATEN TANAH BUMBU (2.41) | KOTA BANJARBARU (2.06) | 2.26 |
| 14 Unmet Need | KABUPATEN TANAH LAUT (4.9) | KOTA BANJARMASIN (14.5) | 7.82 |
| 20 Stunting | KABUPATEN TAPIN (13.2) | KABUPATEN BANJAR (32.3) | 21.3 |
| 35 Kemiskinan | KABUPATEN BANJAR (2.74) | KABUPATEN HULU SUNGAI TENGAH (5.03) | 3.9 |
| 12 CPR Modern | KABUPATEN TANAH LAUT (77.1) | KOTA BANJARMASIN (63.6) | 71.8 |

## Tren Antar-Wilayah (rata-rata)

| Indikator | Awal | Akhir | Arah |
|---|---|---|---|
| 17 Harapan Hidup | 66.6 (2010) | 74.2 (2025) | naik |
| 43 IPM | 68.1 (2010) | 75.5 (2025) | naik |
| 26 Rata-rata Lama Sekolah | 6.99 (2010) | 8.52 (2024) | naik |
| 35 Kemiskinan | 6.84 (2011) | 3.9 (2025) | turun |
| 20 Stunting | 34.1 (2018) | 21.3 (2024) | turun |
| 28 Pengangguran Terbuka | 4.31 (2020) | 3.96 (2025) | turun |
| 9 TFR | 2.32 (2022) | 2.26 (2025) | turun |
| 12 CPR Modern | 62.4 (2022) | 71.8 (2025) | naik |

## Catatan Kelengkapan Data

- 8 indikator **tidak tersedia** pada level kab/kota (ditembus penuh 33 tahun, tetap kosong): Angka Kematian Ibu (18), Rata-rata Lama Sekolah 15+ (57), APK Pendidikan Tinggi (58), TPAK Perempuan (60), Akses Sanitasi Aman (67), Indeks Pengasuhan Remaja (68), Cakupan Akta Kematian (73), Perkawinan Anak (48).
- Sel bernilai `*` pada sumber disimpan apa adanya (nilai numerik kosong).
- Vintage berbeda antar indikator/daerah memengaruhi perbandingan — lihat `latest_year.csv`.

## Berkas Output

Analisis (CSV/JSON) di `data/analysis/`: `descriptive_stats.csv`, `latest_value.csv`, `latest_year.csv`, `normalized_scores.csv`, `composite_index.csv`, `indicator_rankings.csv`, `trends_mean.csv`, `correlation_latest.csv`, `analysis_summary.json`.

Grafik (PNG) di `data/analysis/charts/`: `01_composite_ranking.png`, `02_heatmap_scores.png`, `03_latest_per_indicator.png`, `04_trends.png`, `05_correlation.png`.