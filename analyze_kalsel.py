"""Analisis & visualisasi matriks Kalsel (dari kalsel_matrix_long.csv).

Jalankan:
    .venv/Scripts/python.exe analyze_kalsel.py

Input : data/parsed/kalsel_matrix_long.csv
Output: data/analysis/*.csv, *.json  +  data/analysis/charts/*.png
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from scraper import analysis as A
from scraper import charts as C
from scraper.config import PARSED_DIR, DATA_DIR

import pandas as pd

ANALYSIS_DIR = DATA_DIR / "analysis"
CHART_DIR = ANALYSIS_DIR / "charts"

# indikator pilihan untuk grafik batang nilai terbaru & tren
BAR_CODES = ["43", "17", "26", "9", "12", "14", "20", "35"]
TREND_CODES = ["17", "43", "26", "35", "20", "28"]


def build_report(df, stats, latest_value, latest_year, composite, pillar_comp, pillar_scores, pillar_equal, trends) -> str:
    """Susun laporan markdown dari hasil analisis (angka eksak)."""
    L: list[str] = []
    L.append("# Analisis & Visualisasi Matriks Kalsel (SIPERINDU)\n")
    L.append(f"- Sumber data: `data/parsed/kalsel_matrix_long.csv`")
    L.append(f"- Cakupan: **{len(df)} observasi**, **{df['indikator_kode'].nunique()} indikator**, "
             f"**{df['wilayah'].nunique()} kab/kota**, tahun **{int(df['tahun'].min())}–{int(df['tahun'].max())}**")
    L.append("- Wilayah: Kalimantan Selatan (kode 63), seluruh kab/kota.\n")

    L.append("## Metodologi (ringkas)\n")
    L.append("- Perbandingan antar-wilayah memakai **nilai terbaru yang tersedia** per indikator "
             "(vintage bervariasi — lihat `latest_year.csv`).")
    L.append("- Skor tiap indikator dinormalisasi **min–max antar 13 wilayah** (0..1); indikator "
             "**\"makin rendah makin baik\"** dibalik (1−x).")
    L.append("- **Indeks komposit** = rata-rata skor indikator berarah (asumsi heuristik). Arah "
             "indikator dapat diubah di `scraper/analysis.py::INDICATOR_META`.\n")

    # --- Indeks berbobot pilar BKKBN (metode utama) --------------------
    short = {"Pengelolaan Kuantitas Penduduk": "Kuantitas",
             "Peningkatan Kualitas Penduduk": "Kualitas",
             "Pembangunan Keluarga": "Kel.Keluarga",
             "Penataan Persebaran & Pengarahan Mobilitas Penduduk": "Persebaran",
             "Penataan Administrasi Kependudukan": "Adminduk"}
    L.append("## Indeks Komposit Berbobot Pilar BKKBN (metode utama)\n")
    L.append("**Bobot antar-pilar** — *interpretasi terarah prioritas Renstra Kemendukbangga/BKKBN "
             "2025–2029 & Asta Cita 4/6; bukan bobot resmi yang dipublikasikan*:\n")
    L.append("| Pilar | Bobot | Dasar prioritas |")
    L.append("|---|---|---|")
    for p in A.PILAR_ORDER:
        L.append(f"| {short.get(p, p)} | {A.PILAR_WEIGHTS.get(p, 0):.2f} | "
                 f"{A.PILAR_WEIGHT_RATIONALE.get(p, '')} |")
    L.append("")
    L.append("Tiap indikator dipetakan ke salah satu dari 5 pilar BKKBN; skor sub-pilar = rata-rata "
             "skor indikator pada pilar tsb; indeks akhir = rata-rata berbobot antar sub-pilar. "
             f"Indikator turunan lintas-pilar ({', '.join(sorted(A.COMPOSITE_CODES))}) **dikeluarkan** "
             "agar tidak dihitung ganda.\n")
    L.append("| # | Wilayah | Indeks (bobot BKKBN) | #Pilar | Peringkat sama-bobot | Delta |")
    L.append("|---|---|---|---|---|---|")
    for r in pillar_comp.itertuples():
        d = int(r.delta_peringkat)
        ds = f"+{d}" if d > 0 else str(d)
        L.append(f"| {r.peringkat} | {r.wilayah} | {r.indeks_komposit_pilar:.3f} | {r.jumlah_pilar} | "
                 f"{int(r.peringkat_sama_bobot)} | {ds} |")
    L.append("")
    L.append("*(Delta positif = naik peringkat dibanding pembobotan sama-bobot.)*\n")

    L.append("**Skor sub-pilar (0-1):**\n")
    pcols = list(pillar_scores.columns)
    L.append("| Wilayah | " + " | ".join(short.get(c, c) for c in pcols) + " |")
    L.append("|" + "---|" * (len(pcols) + 1))
    for w in pillar_scores.index:
        vals = [pillar_scores.loc[w, c] for c in pcols]
        L.append("| " + w + " | " + " | ".join(f"{v:.2f}" if pd.notna(v) else "-" for v in vals) + " |")
    L.append("")

    L.append("## (Pembanding) Indeks Bila Bobot Pilar SAMA\n")
    L.append("| # | Wilayah | Indeks (bobot sama) |")
    L.append("|---|---|---|")
    for r in pillar_equal.itertuples():
        L.append(f"| {r.peringkat} | {r.wilayah} | {r.indeks_komposit_pilar:.3f} |")
    L.append("")

    L.append("## (Pembanding 2) Indeks Sama-Bobot per Indikator (v1)\n")
    L.append("| # | Wilayah | Indeks | #Indikator |")
    L.append("|---|---|---|---|")
    for r in composite.itertuples():
        L.append(f"| {r.peringkat} | {r.wilayah} | {r.indeks_komposit:.3f} | {r.jumlah_indikator_dipakai} |")
    L.append("")
    top = composite.iloc[0]
    bot = composite.iloc[-1]
    L.append(f"**Tertinggi (v1):** {top.wilayah} ({top.indeks_komposit:.3f}) &nbsp;•&nbsp; "
             f"**Terendah (v1):** {bot.wilayah} ({bot.indeks_komposit:.3f}).\n")

    # Sorotan indikator terpilih (nilai terbaru tertinggi/terendah)
    highlights = ["43", "17", "26", "9", "14", "20", "35", "12"]
    L.append("## Sorotan Indikator (nilai terbaru)\n")
    L.append("| Indikator | Terbaik | Terburuk | Rata-rata |")
    L.append("|---|---|---|---|")
    for c in highlights:
        if c not in latest_value.columns:
            continue
        s = latest_value[c].dropna()
        if s.empty:
            continue
        label, direction = A.INDICATOR_META.get(c, (c, ""))
        asc = direction == "down"
        best = s.idxmin() if asc else s.idxmax()
        worst = s.idxmax() if asc else s.idxmin()
        L.append(f"| {c} {label} | {best} ({s[best]:.3g}) | {worst} ({s[worst]:.3g}) | {s.mean():.3g} |")
    L.append("")

    # Tren: arah perubahan pertama->terakhir per indikator (rata2 wilayah)
    L.append("## Tren Antar-Wilayah (rata-rata)\n")
    L.append("| Indikator | Awal | Akhir | Arah |")
    L.append("|---|---|---|---|")
    t = trends.copy()
    t["indikator_kode"] = t["indikator_kode"].astype(str)
    for c in ["17", "43", "26", "35", "20", "28", "9", "12"]:
        d = t[t["indikator_kode"] == c].sort_values("tahun")
        if len(d) < 2:
            continue
        a, b = d.iloc[0], d.iloc[-1]
        arrow = "naik" if b["rata2_wilayah"] > a["rata2_wilayah"] else ("turun" if b["rata2_wilayah"] < a["rata2_wilayah"] else "stabil")
        label = A.INDICATOR_META.get(c, (c, ""))[0]
        L.append(f"| {c} {label} | {a['rata2_wilayah']:.3g} ({int(a['tahun'])}) | "
                 f"{b['rata2_wilayah']:.3g} ({int(b['tahun'])}) | {arrow} |")
    L.append("")

    L.append("## Catatan Kelengkapan Data\n")
    L.append("- 8 indikator **tidak tersedia** pada level kab/kota (ditembus penuh 33 tahun, "
             "tetap kosong): Angka Kematian Ibu (18), Rata-rata Lama Sekolah 15+ (57), APK Pendidikan "
             "Tinggi (58), TPAK Perempuan (60), Akses Sanitasi Aman (67), Indeks Pengasuhan Remaja (68), "
             "Cakupan Akta Kematian (73), Perkawinan Anak (48).")
    L.append("- Sel bernilai `*` pada sumber disimpan apa adanya (nilai numerik kosong).")
    L.append("- Vintage berbeda antar indikator/daerah memengaruhi perbandingan — lihat `latest_year.csv`.\n")

    L.append("## Berkas Output\n")
    L.append("Analisis (CSV/JSON) di `data/analysis/`: `descriptive_stats.csv`, `latest_value.csv`, "
             "`latest_year.csv`, `normalized_scores.csv`, `composite_index.csv`, `indicator_rankings.csv`, "
             "`trends_mean.csv`, `correlation_latest.csv`, `analysis_summary.json`.")
    L.append("\nGrafik (PNG) di `data/analysis/charts/`: `01_composite_ranking.png`, "
             "`02_heatmap_scores.png`, `03_latest_per_indicator.png`, `04_trends.png`, `05_correlation.png`.")
    return "\n".join(L)


def main() -> int:
    ANALYSIS_DIR.mkdir(parents=True, exist_ok=True)
    CHART_DIR.mkdir(parents=True, exist_ok=True)

    df = A.load_long(PARSED_DIR / "kalsel_matrix_long.csv")
    print(f"[load] {len(df)} baris, {df['indikator_kode'].nunique()} indikator, "
          f"{df['wilayah'].nunique()} wilayah")

    # --- 1) Statistik deskriptif per indikator -------------------------
    stats = A.descriptive_stats(df)
    stats.to_csv(ANALYSIS_DIR / "descriptive_stats.csv", index=False)
    print(f"[stats] {len(stats)} indikator -> descriptive_stats.csv")

    # --- 2) Nilai terbaru per indikator (matriks wilayah x indikator) ---
    latest_value, latest_year = A.latest_per_indicator(df)
    latest_value.to_csv(ANALYSIS_DIR / "latest_value.csv", index_label="wilayah")
    latest_year.to_csv(ANALYSIS_DIR / "latest_year.csv", index_label="wilayah")
    print(f"[latest] matriks {latest_value.shape[0]} wilayah x {latest_value.shape[1]} indikator")

    # --- 3) Skor ternormalisasi + indeks komposit ----------------------
    codes = [c for c in A.directional_codes() if c in latest_value.columns]
    norm = A.minmax_normalized(latest_value, codes)
    norm.to_csv(ANALYSIS_DIR / "normalized_scores.csv", index_label="wilayah")
    composite = A.composite_scores(latest_value)
    composite.to_csv(ANALYSIS_DIR / "composite_index.csv", index=False)
    print("[composite] peringkat teratas:", ", ".join(
        f"{r.wilayah} ({r.indeks_komposit:.3f})" for r in composite.head(3).itertuples()))

    # --- 3b) Indeks komposit BERBOBOT PILAR BKKBN (prioritas Renstra) ---
    pillar_comp, pillar_scores = A.pillar_composite(latest_value)          # bobot BKKBN
    pillar_equal, _ = A.pillar_composite(latest_value, A.EQUAL_PILAR_WEIGHTS)  # bobot sama
    pillar_scores.to_csv(ANALYSIS_DIR / "pillar_scores.csv", index_label="wilayah")
    A.indicator_pilar_table().to_csv(ANALYSIS_DIR / "indicator_pilar_map.csv", index=False)
    # selisih peringkat vs bobot sama
    eq_rank = dict(zip(pillar_equal["wilayah"], pillar_equal["peringkat"]))
    pillar_comp["peringkat_sama_bobot"] = pillar_comp["wilayah"].map(eq_rank)
    pillar_comp["delta_peringkat"] = pillar_comp["peringkat_sama_bobot"] - pillar_comp["peringkat"]
    pillar_comp.to_csv(ANALYSIS_DIR / "composite_index_pilar.csv", index=False)
    pillar_equal.to_csv(ANALYSIS_DIR / "composite_index_pilar_equal.csv", index=False)
    print("[pillar] BKKBN teratas:", ", ".join(
        f"{r.wilayah} ({r.indeks_komposit_pilar:.3f})" for r in pillar_comp.head(3).itertuples()))

    # --- 4) Peringkat per indikator ------------------------------------
    rankings = A.indicator_rankings(latest_value)
    rankings.to_csv(ANALYSIS_DIR / "indicator_rankings.csv", index=False)
    print(f"[rankings] {len(rankings)} baris -> indicator_rankings.csv")

    # --- 5) Tren rata-rata antar-wilayah -------------------------------
    trends = A.trends_mean(df)
    trends.to_csv(ANALYSIS_DIR / "trends_mean.csv", index=False)

    # --- 6) Korelasi antar indikator (nilai terbaru) -------------------
    corr = A.correlation_latest(latest_value)
    corr.to_csv(ANALYSIS_DIR / "correlation_latest.csv", index_label="indikator_kode")

    # --- 7) Grafik ------------------------------------------------------
    charts = []
    charts.append(C.chart_composite_ranking(composite, CHART_DIR / "01_composite_ranking.png"))
    charts.append(C.chart_composite_heatmap(latest_value, norm, CHART_DIR / "02_heatmap_scores.png"))
    charts.append(C.chart_indicator_latest_bars(latest_value, A.INDICATOR_META, BAR_CODES,
                                                CHART_DIR / "03_latest_per_indicator.png"))
    charts.append(C.chart_trends(trends, A.INDICATOR_META, TREND_CODES, CHART_DIR / "04_trends.png"))
    charts.append(C.chart_correlation(corr, CHART_DIR / "05_correlation.png"))
    charts.append(C.chart_pillar_composite_ranking(pillar_comp, CHART_DIR / "06_pillar_composite_ranking.png"))
    charts.append(C.chart_pillar_stacked(pillar_scores, CHART_DIR / "07_pillar_scores.png"))
    print(f"[charts] {len(charts)} grafik -> data/analysis/charts/")

    # --- 8) Ringkasan JSON ---------------------------------------------
    summary = {
        "n_observasi": int(len(df)),
        "n_indikator": int(df["indikator_kode"].nunique()),
        "n_wilayah": int(df["wilayah"].nunique()),
        "indikator_dipakai_indeks": len(codes),
        "periode_tahun": [int(df["tahun"].min()), int(df["tahun"].max())],
        "peringkat_komposit": composite[["peringkat", "wilayah", "indeks_komposit",
                                         "jumlah_indikator_dipakai"]].to_dict(orient="records"),
        "indeks_komposit_berbobot_pilar": {
            "bobot_pilar": A.PILAR_WEIGHTS,
            "bobot_dasar": "Interpretasi prioritas Renstra Kemendukbangga/BKKBN 2025-2029 & Asta Cita 4/6; BUKAN bobot resmi.",
            "rasional_bobot": A.PILAR_WEIGHT_RATIONALE,
            "pilar_dipakai": A.PILAR_ORDER,
            "indikator_komposit_dikeluarkan": sorted(A.COMPOSITE_CODES),
            "peringkat_bobot_bkkbn": pillar_comp.to_dict(orient="records"),
            "peringkat_bobot_sama": pillar_equal.to_dict(orient="records"),
        },
        "catatan_metodologi": [
            "Nilai terbaru per indikator dipakai untuk perbandingan antar-wilayah.",
            "Normalisasi min-max antar 13 wilayah; indikator 'lower is better' dibalik.",
            "Indeks komposit BERBOBOT PILAR BKKBN = rata-rata berbobot skor sub-pilar (5 pilar).",
            "Bobot pilar mengikuti prioritas Renstra Kemendukbangga/BKKBN 2025-2029 (interpretasi; tidak resmi).",
            "Indikator turunan lintas-pilar (IPM/IPG/IDG/IPBK) dikeluarkan dari sub-skor pilar.",
            "Disertakan juga indeks bobot-sama (pilar) & sama-bobot per indikator (v1) sebagai pembanding.",
        ],
    }
    with open(ANALYSIS_DIR / "analysis_summary.json", "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)

    # --- 8b) Laporan markdown ------------------------------------------
    report = build_report(df, stats, latest_value, latest_year, composite, pillar_comp, pillar_scores, pillar_equal, trends)
    (ANALYSIS_DIR / "kalsel_analysis_report.md").write_text(report, encoding="utf-8")
    print("[report] kalsel_analysis_report.md")

    # --- 9) Print ringkasan --------------------------------------------
    print("\n=== BOBOT PILAR (prioritas BKKBN; interpretasi Renstra 2025-2029) ===")
    for p in A.PILAR_ORDER:
        print(f"  {p:52} {A.PILAR_WEIGHTS.get(p,0):.2f}")
    print("\n=== PERINGKAT INDEKS BERBOBOT PILAR BKKBN (13 wilayah Kalsel) ===")
    print(f"{'#':>2}  {'Wilayah':32} {'IndeksPilar':>11}  {'#Pilar':>6}  {'dVsSama':>7}")
    for r in pillar_comp.itertuples():
        print(f"{r.peringkat:>2}  {r.wilayah:32} {r.indeks_komposit_pilar:11.3f}  {r.jumlah_pilar:>6}  {int(r.delta_peringkat):>+7}")

    print("\n=== (Pembanding) PERINGKAT INDEKS BOBOT PILAR SAMA ===")
    print(f"{'#':>2}  {'Wilayah':32} {'IndeksPilar':>11}")
    for r in pillar_equal.itertuples():
        print(f"{r.peringkat:>2}  {r.wilayah:32} {r.indeks_komposit_pilar:11.3f}")

    print("\n=== OUTPUT ===")
    for p in sorted(ANALYSIS_DIR.glob("*")):
        if p.is_file():
            print("  ", p.relative_to(DATA_DIR))
    for p in charts:
        print("  ", p.relative_to(DATA_DIR))
    return 0


if __name__ == "__main__":
    sys.exit(main())
