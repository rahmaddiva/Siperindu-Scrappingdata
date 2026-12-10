"""Analisis & visualisasi matriks SIPERINDU Kalsel.

Input : ``data/parsed/kalsel_matrix_long.csv`` (tidy: indikator_kode, indikator,
        tahun, no, wilayah, nilai, nilai_num, sumber).
Output: ``data/analysis/`` (CSV/JSON) + ``data/analysis/charts/`` (PNG).

Metodologi (transparan):
- Untuk perbandingan antar-wilayah, dipakai **nilai terbaru yang tersedia per
  indikator** (vintage bisa berbeda antar indikator; dicatat di output).
- Indikator punya satuan & arah berbeda → tiap indikator dinormalisasi **min–max
  antar 13 wilayah** (0..1). Indikator "lower is better" dibalik (1 − x) agar
  arah seragam "tinggi = baik".
- **Indeks komposit** = rata-rata skor ternormalisasi dari indikator yang punya
  arah jelas (up/down). Indikator netral (mis. jumlah penduduk) tidak diikutkan.
- Peta arah indikator (``INDICATOR_META``) adalah **asumsi heuristik** yang wajar,
  bukan definisi resmi BKKBN — mudah diubah di satu tempat.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

# direction: "up" = makin tinggi makin baik; "down" = makin rendah makin baik;
#            "neutral" = konteks/absolut (tidak dipakai di indeks komposit)
INDICATOR_META: dict[str, tuple[str, str]] = {
    # code: (label_singkat, direction)
    "4":  ("Jumlah Penduduk", "neutral"),
    "5":  ("Laju Pertumbuhan", "neutral"),
    "6":  ("Rasio Jenis Kelamin", "neutral"),
    "7":  ("Rasio Ketergantungan", "down"),
    "8":  ("Proporsi Lansia", "neutral"),
    "9":  ("TFR", "neutral"),
    "10": ("ASFR 15-19", "down"),
    "11": ("Tahapan Bonus Demografi", "neutral"),
    "12": ("CPR Modern", "up"),
    "13": ("MKJP", "up"),
    "14": ("Unmet Need", "down"),
    "15": ("Median Umur Kawin 1", "up"),
    "16": ("DCR Putus KB", "down"),
    "17": ("Harapan Hidup", "up"),
    "19": ("Kematian Bayi", "down"),
    "20": ("Stunting", "down"),
    "23": ("Partisipasi Sekolah 7-12", "up"),
    "24": ("Partisipasi Sekolah 13-15", "up"),
    "25": ("Partisipasi Sekolah 16-18", "up"),
    "26": ("Rata-rata Lama Sekolah", "up"),
    "28": ("Pengangguran Terbuka", "down"),
    "29": ("Gini Ratio", "down"),
    "30": ("Indeks Pemb. Gender", "up"),
    "31": ("Indeks Pemberdayaan Gender", "up"),
    "32": ("Perempuan di Parlemen", "up"),
    "33": ("Hunian Layak", "up"),
    "34": ("Air Minum Layak", "up"),
    "35": ("Kemiskinan", "down"),
    "36": ("Miskin Ekstrem", "down"),
    "37": ("Urbanisasi", "neutral"),
    "38": ("Kepadatan Penduduk", "neutral"),
    "39": ("Migrasi Risen Netto", "neutral"),
    "40": ("Migrasi Seumur Hidup Netto", "neutral"),
    "42": ("Akta Kelahiran 0-17", "up"),
    "43": ("IPM", "up"),
    "44": ("Kematian Balita", "down"),
    "45": ("Indeks Pemb. Keluarga", "up"),
    "46": ("Angka Kelahiran Kasar", "neutral"),
    "47": ("Sanitasi Layak", "up"),
    "49": ("Cakupan Akta Nikah", "up"),
    "50": ("Cakupan Jaminan Kesehatan", "up"),
    "51": ("IKIK", "up"),
    "52": ("IPBK", "up"),
    "53": ("Indeks Lansia Berdaya", "up"),
    "54": ("Indeks Kerentanan Keluarga", "down"),
    "55": ("IPBK (2)", "up"),
    "56": ("KB Terpenuhi", "up"),
    "70": ("Kampung KB Mandiri", "up"),
    "71": ("Akta Kelahiran Balita", "up"),
}

WILAYAH_ORDER = None  # isi dari data


# ---------------------------------------------------------------------------
# Load & transform
# ---------------------------------------------------------------------------
def load_long(path: str | Path) -> pd.DataFrame:
    df = pd.read_csv(path)
    df["tahun"] = pd.to_numeric(df["tahun"], errors="coerce").astype("Int64")
    df["nilai_num"] = pd.to_numeric(df["nilai_num"], errors="coerce")
    df["indikator_kode"] = df["indikator_kode"].astype(str)
    df["wilayah"] = df["wilayah"].astype(str).str.strip()
    return df


def latest_per_indicator(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Pivot nilai terbaru per indikator: baris=wilayah, kolom=kode indikator.

    Mengembalikan (latest_value, latest_year).
    """
    years = (
        df.dropna(subset=["nilai_num"])
        .groupby("indikator_kode")["tahun"].max()
        .astype(int)
    )
    rows = df.dropna(subset=["nilai_num"])
    rows = rows[rows.apply(lambda r: r["tahun"] == years.get(r["indikator_kode"]), axis=1)]
    latest_value = rows.pivot_table(index="wilayah", columns="indikator_kode",
                                    values="nilai_num", aggfunc="last")
    latest_year = rows.pivot_table(index="wilayah", columns="indikator_kode",
                                   values="tahun", aggfunc="max")
    return latest_value, latest_year


def directional_codes(meta=INDICATOR_META) -> list[str]:
    return [c for c, (_l, d) in meta.items() if d in ("up", "down")]


def minmax_normalized(latest_value: pd.DataFrame, codes: list[str]) -> pd.DataFrame:
    """Normalisasi min–max antar wilayah, dibalik untuk arah 'down'."""
    out = pd.DataFrame(index=latest_value.index)
    for c in codes:
        if c not in latest_value.columns:
            continue
        col = latest_value[c]
        if col.notna().sum() < 2:
            continue
        lo, hi = col.min(), col.max()
        if hi == lo:
            norm = col.notna().astype(float) * 1.0
        else:
            norm = (col - lo) / (hi - lo)
        direction = INDICATOR_META.get(c, ("", "neutral"))[1]
        if direction == "down":
            norm = 1.0 - norm
        out[c] = norm
    return out


def composite_scores(latest_value: pd.DataFrame) -> pd.DataFrame:
    codes = [c for c in directional_codes() if c in latest_value.columns]
    norm = minmax_normalized(latest_value, codes)
    comp = norm.mean(axis=1, skipna=True)
    used = norm.notna().sum(axis=1)
    res = pd.DataFrame({
        "wilayah": comp.index,
        "indeks_komposit": comp.values,
        "jumlah_indikator_dipakai": used.values,
    })
    res = res.sort_values("indeks_komposit", ascending=False).reset_index(drop=True)
    res.insert(0, "peringkat", res.index + 1)
    return res


def indicator_rankings(latest_value: pd.DataFrame) -> pd.DataFrame:
    """Peringkat wilayah per indikator berarah (best=1)."""
    recs = []
    for c in directional_codes():
        if c not in latest_value.columns:
            continue
        label = INDICATOR_META.get(c, (c, ""))[0]
        direction = INDICATOR_META.get(c, ("", "up"))[1]
        col = latest_value[c].dropna()
        if len(col) < 2:
            continue
        asc = direction == "down"  # lower better -> ascending
        ranked = col.sort_values(ascending=asc)
        for pos, (w, v) in enumerate(ranked.items(), 1):
            recs.append({"indikator_kode": c, "indikator": label, "arah": direction,
                         "wilayah": w, "nilai": v, "peringkat": pos, "dari_total": len(col)})
    return pd.DataFrame(recs)


def descriptive_stats(df: pd.DataFrame) -> pd.DataFrame:
    recs = []
    for (code, label), g in df.groupby(["indikator_kode", "indikator"]):
        gv = g.dropna(subset=["nilai_num"])
        latest_year = int(gv["tahun"].max()) if not gv.empty else None
        latest_vals = gv[gv["tahun"] == latest_year]["nilai_num"] if latest_year is not None else gv["nilai_num"]
        recs.append({
            "indikator_kode": code,
            "indikator": label,
            "arah": INDICATOR_META.get(code, ("", "neutral"))[1],
            "tahun_terbaru": latest_year,
            "n_observasi": len(g),
            "n_nilai": int(gv["nilai_num"].notna().sum()),
            "n_wilayah_terbaru": int(latest_vals.notna().sum()),
            "min": gv["nilai_num"].min(),
            "max": gv["nilai_num"].max(),
            "mean_terbaru": latest_vals.mean(),
            "std_terbaru": latest_vals.std(),
        })
    out = pd.DataFrame(recs)
    out["indikator_kode_sort"] = pd.to_numeric(out["indikator_kode"], errors="coerce")
    return out.sort_values("indikator_kode_sort").drop(columns="indikator_kode_sort").reset_index(drop=True)


def trends_mean(df: pd.DataFrame) -> pd.DataFrame:
    g = df.dropna(subset=["nilai_num"]).groupby(["indikator_kode", "indikator", "tahun"])
    out = g["nilai_num"].agg(["mean", "count"]).reset_index()
    out = out.rename(columns={"mean": "rata2_wilayah", "count": "n_wilayah"})
    return out.sort_values(["indikator_kode", "tahun"])


def correlation_latest(latest_value: pd.DataFrame, min_cov: int = 10) -> pd.DataFrame:
    cols = [c for c in latest_value.columns if latest_value[c].notna().sum() >= min_cov]
    sub = latest_value[cols]
    return sub.corr(method="pearson")


# ===========================================================================
# INDEKS KOMPOSIT BERBOBOT PILAR BKKBN
# ===========================================================================
# 5 pilar Pembangunan Kependudukan BKKBN.
PILAR_ORDER = [
    "Pengelolaan Kuantitas Penduduk",
    "Peningkatan Kualitas Penduduk",
    "Pembangunan Keluarga",
    "Penataan Persebaran & Pengarahan Mobilitas Penduduk",
    "Penataan Administrasi Kependudukan",
]

# Pemetaan indikator -> pilar.
# - Sebagian mengikuti grup <optgroup> di dashboard (/dashboard select#indikator).
# - Indikator "Lainnya" (mayoritas) dipetakan menurut definisi pilar BKKBN.
# - Ubah di sini bila ingin menyesuaikan; indeks akan mengikuti otomatis.
_KUANTITAS = "Pengelolaan Kuantitas Penduduk"
_KUALITAS = "Peningkatan Kualitas Penduduk"
_KELUARGA = "Pembangunan Keluarga"
_PERSEBARAN = "Penataan Persebaran & Pengarahan Mobilitas Penduduk"
_ADMIN = "Penataan Administrasi Kependudukan"

PILAR_MAP: dict[str, str] = {
    # Kuantitas: fertilitas, KB, struktur & jumlah penduduk
    "9": _KUANTITAS, "10": _KUANTITAS, "56": _KUANTITAS, "12": _KUANTITAS,
    "13": _KUANTITAS, "14": _KUANTITAS, "16": _KUANTITAS, "15": _KUANTITAS,
    "4": _KUANTITAS, "5": _KUANTITAS, "6": _KUANTITAS, "7": _KUANTITAS,
    "8": _KUANTITAS, "11": _KUANTITAS, "46": _KUANTITAS,
    # Kualitas: kesehatan, pendidikan, ekonomi, gender
    "17": _KUALITAS, "19": _KUALITAS, "44": _KUALITAS, "20": _KUALITAS,
    "26": _KUALITAS, "23": _KUALITAS, "24": _KUALITAS, "25": _KUALITAS,
    "28": _KUALITAS, "29": _KUALITAS, "35": _KUALITAS, "36": _KUALITAS,
    "32": _KUALITAS, "34": _KUALITAS, "47": _KUALITAS, "50": _KUALITAS,
    "30": _KUALITAS, "31": _KUALITAS, "43": _KUALITAS, "52": _KUALITAS, "55": _KUALITAS,
    # Pembangunan Keluarga
    "33": _KELUARGA, "45": _KELUARGA, "53": _KELUARGA, "54": _KELUARGA, "51": _KELUARGA,
    # Persebaran & mobilitas
    "38": _PERSEBARAN, "39": _PERSEBARAN, "40": _PERSEBARAN, "37": _PERSEBARAN, "70": _PERSEBARAN,
    # Administrasi kependudukan
    "42": _ADMIN, "71": _ADMIN, "49": _ADMIN, "73": _ADMIN,
}

# Indeks lintas-pilar / umum -> DIKELUARKAN dari sub-skor pilar (hindari double-count
# karena mengagregasi banyak sub-indikator yang sudah masuk pilar):
#   43=IPM, 30=IPG, 31=IDG, 52/55=IPBK. (Indeks spesifik-pilar seperti IBANGGA/Indeks
#   Lansia/Kerentanan/IKIK TETAP dipakai pada pilar Pembangunan Keluarga.)
COMPOSITE_CODES: set[str] = {"43", "30", "31", "52", "55"}

# Bobot antar-pilar sesuai PRIORITAS BKKBN (Renstra Kemendukbangga/BKKBN 2025-2029).
# CATATAN: angka bobot numerik resmi untuk 5 pilar dashboard TIDAK dipublikasikan;
# bobot ini adalah INTERPRETASI terarah berbasis prioritas Renstra & Asta Cita,
# bukan bobot resmi. Lihat PILAR_WEIGHT_RATIONALE. Total = 1.00.
PILAR_WEIGHTS: dict[str, float] = {
    "Pengelolaan Kuantitas Penduduk": 0.22,   # Sasaran 2 (ASFR 15-19) & 4 (KB/Kespro)
    "Peningkatan Kualitas Penduduk": 0.28,    # Asta Cita 4 (SDM: pendidikan, kesehatan, gender)
    "Pembangunan Keluarga": 0.25,             # Sasaran 1 (flaghsip iBangga)
    "Penataan Persebaran & Pengarahan Mobilitas Penduduk": 0.13,  # pendukung
    "Penataan Administrasi Kependudukan": 0.12,                  # fondasi/enabler
}

# Bobot sama untuk perbandingan (metode netral).
EQUAL_PILAR_WEIGHTS: dict[str, float] = {p: 1.0 for p in PILAR_ORDER}

# Dasar/justifikasi tiap bobot (untuk laporan & transparansi).
PILAR_WEIGHT_RATIONALE: dict[str, str] = {
    "Pengelolaan Kuantitas Penduduk":
        "Sasaran Strategis 2 (menurunkan ASFR 15-19) & 4 (efektivitas KB/Kespro: unmet need, "
        "proporsi kebutuhan KB terpenuhi) - inti mandat pengendalian penduduk BKKBN.",
    "Peningkatan Kualitas Penduduk":
        "Asta Cita 4 (penguatan SDM, pendidikan, kesehatan, kesetaraan gender) & Asta Cita 6 "
        "(pengurangan kemiskinan); pilar dengan cakupan indikator terluas.",
    "Pembangunan Keluarga":
        "Sasaran Strategis 1 (indeks iBangga) - mandat utama Kemendukbangga/BKKBN 2025-2029.",
    "Penataan Persebaran & Pengarahan Mobilitas Penduduk":
        "Pilar pendukung; indikator terbatas/tidak langsung (kepadatan, migrasi).",
    "Penataan Administrasi Kependudukan":
        "Fondasi/enabler (akta kelahiran/nikah/kematian, data kependudukan) yang menopang pilar lain.",
}


def pillar_scores(latest_value: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Skor sub-pilar per wilayah.

    Mengembalikan (skor_pilar [wilayah x pilar], norm [wilayah x indikator]).
    Hanya indikator berarah (up/down), non-komposit, yang punya data.
    """
    codes = [c for c in directional_codes()
             if c in latest_value.columns and c not in COMPOSITE_CODES and c in PILAR_MAP]
    norm = minmax_normalized(latest_value, codes)
    out = pd.DataFrame(index=latest_value.index)
    for pilar in PILAR_ORDER:
        pcs = [c for c in codes if PILAR_MAP.get(c) == pilar]
        if pcs:
            out[pilar] = norm[pcs].mean(axis=1, skipna=True)
    return out, norm


def pillar_composite(latest_value: pd.DataFrame,
                     weights: dict[str, float] | None = None) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Indeks komposit berbobot pilar. -> (peringkat_df, skor_pilar_df)."""
    weights = weights or PILAR_WEIGHTS
    ps, _ = pillar_scores(latest_value)
    rows = []
    for w in ps.index:
        row = ps.loc[w]
        avail = [p for p in ps.columns if pd.notna(row[p])]
        if not avail:
            rows.append((w, float("nan"), 0, ""))
            continue
        wsum = sum(weights.get(p, 1.0) for p in avail)
        val = sum(weights.get(p, 1.0) * row[p] for p in avail) / wsum if wsum else float("nan")
        rows.append((w, val, len(avail), ";".join(avail)))
    df = pd.DataFrame(rows, columns=["wilayah", "indeks_komposit_pilar", "jumlah_pilar", "pilar_dipakai"])
    df = df.sort_values("indeks_komposit_pilar", ascending=False).reset_index(drop=True)
    df.insert(0, "peringkat", df.index + 1)
    return df, ps


def indicator_pilar_table(meta=INDICATOR_META) -> pd.DataFrame:
    """Tabel pemetaan indikator -> pilar + arah + status komposit (untuk audit)."""
    rows = []
    for c in sorted(PILAR_MAP, key=lambda x: int(x) if x.isdigit() else 10**9):
        label, direction = meta.get(c, (c, "neutral"))
        rows.append({
            "indikator_kode": c,
            "indikator": label,
            "pilar": PILAR_MAP[c],
            "arah": direction,
            "komposit_dikeluarkan": c in COMPOSITE_CODES,
        })
    return pd.DataFrame(rows)

