"""Pembuatan grafik (matplotlib) dari hasil analisis matriks Kalsel.

Semua label memakai ASCII agar aman di konsol Windows. Grafik disimpan ke
``data/analysis/charts/*.png`` (150 dpi).
"""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # backend non-interaktif
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

plt.rcParams.update({
    "figure.dpi": 150,
    "font.size": 9,
    "axes.grid": True,
    "grid.alpha": 0.25,
    "axes.spines.top": False,
    "axes.spines.right": False,
})


def _save(fig, path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.tight_layout()
    fig.savefig(path, bbox_inches="tight")
    plt.close(fig)
    return path


def chart_composite_ranking(composite: pd.DataFrame, path: Path) -> Path:
    d = composite.sort_values("indeks_komposit", ascending=True)
    fig, ax = plt.subplots(figsize=(7, 4.6))
    bars = ax.barh(d["wilayah"], d["indeks_komposit"], color="#2b7bba")
    ax.set_xlabel("Indeks komposit (0-1, makin tinggi makin baik)")
    ax.set_title("Peringkat Kab/Kota Kalsel - Indeks Komposit\n(rasio indikator ternormalisasi)")
    ax.set_xlim(0, 1)
    for b, v in zip(bars, d["indeks_komposit"]):
        ax.text(v + 0.01, b.get_y() + b.get_height() / 2, f"{v:.3f}", va="center", fontsize=8)
    return _save(fig, path)


def chart_composite_heatmap(latest_value: pd.DataFrame, norm: pd.DataFrame, path: Path) -> Path:
    if norm.empty:
        return path
    order = norm.mean(axis=1).sort_values(ascending=False).index
    mat = norm.loc[order]
    fig, ax = plt.subplots(figsize=(max(8, mat.shape[1] * 0.28), 4.8))
    im = ax.imshow(mat.values, aspect="auto", cmap="RdYlGn", vmin=0, vmax=1)
    ax.set_yticks(range(len(mat.index)))
    ax.set_yticklabels(mat.index, fontsize=8)
    ax.set_xticks(range(mat.shape[1]))
    labels = [f"{c}" for c in mat.columns]
    ax.set_xticklabels(labels, rotation=90, fontsize=7)
    ax.set_title("Heatmap Skor Ternormalisasi (0=terburuk, 1=terbaik) per Wilayah x Indikator")
    ax.set_xlabel("Kode indikator (arah sudah diseragamkan)")
    fig.colorbar(im, ax=ax, fraction=0.02, pad=0.01)
    return _save(fig, path)


def chart_indicator_latest_bars(latest_value: pd.DataFrame, meta: dict, codes: list[str], path: Path) -> Path:
    codes = [c for c in codes if c in latest_value.columns]
    if not codes:
        return path
    n = len(codes)
    ncol = 2
    nrow = int(np.ceil(n / ncol))
    fig, axes = plt.subplots(nrow, ncol, figsize=(11, 2.6 * nrow))
    axes = np.array(axes).reshape(-1)
    for ax, c in zip(axes, codes):
        s = latest_value[c].dropna().sort_values()
        label, direction = meta.get(c, (c, ""))
        ax.barh(s.index, s.values, color="#d1712f" if direction == "down" else "#2b7bba")
        ax.set_title(f"{c} - {label}" + (" (makin rendah makin baik)" if direction == "down" else ""),
                     fontsize=8)
        ax.tick_params(axis="y", labelsize=6)
        ax.tick_params(axis="x", labelsize=6)
    for ax in axes[n:]:
        ax.axis("off")
    fig.suptitle("Nilai Terbaru per Kab/Kota - Indikator Terpilih", fontsize=11, y=1.01)
    return _save(fig, path)


def chart_trends(trends: pd.DataFrame, meta: dict, codes: list[str], path: Path) -> Path:
    codes = [c for c in codes if c in set(trends["indikator_kode"].astype(str))]
    if not codes:
        return path
    ncol = 2
    nrow = int(np.ceil(len(codes) / ncol))
    fig, axes = plt.subplots(nrow, ncol, figsize=(11, 2.6 * nrow))
    axes = np.array(axes).reshape(-1)
    for ax, c in zip(axes, codes):
        d = trends[trends["indikator_kode"].astype(str) == c].sort_values("tahun")
        label = meta.get(c, (c, ""))[0]
        ax.plot(d["tahun"], d["rata2_wilayah"], marker="o", color="#2b7bba", lw=1.6, ms=3)
        ax.set_title(f"{c} - {label} (rata-rata 13 wilayah)", fontsize=8)
        ax.tick_params(labelsize=6)
        ax.set_xlabel("tahun", fontsize=6)
    for ax in axes[len(codes):]:
        ax.axis("off")
    fig.suptitle("Tren Rata-rata Antar-Wilayah per Indikator", fontsize=11, y=1.01)
    return _save(fig, path)


def chart_correlation(corr: pd.DataFrame, path: Path) -> Path:
    if corr.empty:
        return path
    mat = corr
    fig, ax = plt.subplots(figsize=(max(7, mat.shape[1] * 0.45), max(6, mat.shape[0] * 0.45)))
    im = ax.imshow(mat.values, cmap="coolwarm", vmin=-1, vmax=1)
    ax.set_xticks(range(mat.shape[1]))
    ax.set_xticklabels(mat.columns, rotation=90, fontsize=6)
    ax.set_yticks(range(mat.shape[0]))
    ax.set_yticklabels(mat.index, fontsize=6)
    ax.set_title("Korelasi Antar Indikator (nilai terbaru, Pearson)")
    fig.colorbar(im, ax=ax, fraction=0.025, pad=0.01)
    return _save(fig, path)


def chart_pillar_composite_ranking(comp: pd.DataFrame, path: Path) -> Path:
    d = comp.sort_values("indeks_komposit_pilar", ascending=True)
    fig, ax = plt.subplots(figsize=(7.2, 4.6))
    bars = ax.barh(d["wilayah"], d["indeks_komposit_pilar"], color="#157f5b")
    ax.set_xlabel("Indeks Komposit berbobot pilar BKKBN (0-1, makin tinggi makin baik)")
    ax.set_title("Peringkat Kab/Kota Kalsel\nIndeks Komposit Berbobot Pilar BKKBN")
    ax.set_xlim(0, 1)
    for b, v, np_ in zip(bars, d["indeks_komposit_pilar"], d["jumlah_pilar"]):
        ax.text(v + 0.01, b.get_y() + b.get_height() / 2, f"{v:.3f} ({int(np_)} pilar)",
                va="center", fontsize=7.5)
    return _save(fig, path)


def chart_pillar_stacked(pillar_scores: pd.DataFrame, path: Path) -> Path:
    if pillar_scores.empty:
        return path
    ps = pillar_scores.copy()
    ps["_comp"] = ps.mean(axis=1)
    ps = ps.sort_values("_comp", ascending=True).drop(columns="_comp")
    labels = ["Kuantitas", "Kualitas", "Kel. Keluarga", "Persebaran", "Adminduk"]
    cols = list(ps.columns)
    colors = plt.get_cmap("tab10").colors
    fig, ax = plt.subplots(figsize=(8.2, 5))
    left = np.zeros(len(ps))
    n = len(cols)
    width = 0.8 / n
    y = np.arange(len(ps))
    for i, c in enumerate(cols):
        vals = ps[c].fillna(0).values
        ax.barh(y + i * width, vals, height=width, left=np.zeros(len(ps)),
                label=(labels[i] if i < len(labels) else c), color=colors[i % len(colors)])
    ax.set_yticks(y + width * (n - 1) / 2)
    ax.set_yticklabels(ps.index, fontsize=8)
    ax.set_xlabel("Skor sub-pilar (0-1)")
    ax.set_title("Skor Sub-Pilar BKKBN per Kab/Kota Kalsel")
    ax.legend(fontsize=7, loc="lower right", ncol=2)
    return _save(fig, path)

