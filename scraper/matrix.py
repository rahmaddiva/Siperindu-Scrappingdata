"""Crawler matriks lengkap SIPERINDU untuk satu provinsi (default Kalsel=63).

Mengumpulkan **semua indikator aktif × semua tahun yang tersedia × semua
kabupaten/kota** dari endpoint ``/dashboard/table_kab.php``, lalu menyusun:

- ``kalsel_matrix_long.csv|.json``  : satu baris per observasi (tidy/long)
- ``kalsel_matrix_wide.csv``        : pivot wilayah (baris) × indikator[tahun] (kolom)
- ``crawl_summary.json``            : ringkasan cakupan, jumlah baris, error

Dirancang **resumable**: progres disimpan ke checkpoint + JSONL inkremental, jadi
crawl panjang bisa dihentikan (Ctrl+C) dan dilanjutkan tanpa mengulang.
"""

from __future__ import annotations

import json
import logging
import time
from pathlib import Path

from . import config
from .client import PoliteClient
from .parsers import parse_indikator_options, parse_table_kab, parse_tahun_options
from .utils import save_csv, save_json

log = logging.getLogger("matrix")


def _load_jsonl(path: Path) -> list[dict]:
    out: list[dict] = []
    if path.exists():
        with path.open("r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    out.append(json.loads(line))
                except json.JSONDecodeError:
                    continue
    return out


def _to_number(v: str):
    try:
        if v is None or v == "":
            return None
        return float(str(v).replace(",", ".").strip())
    except (ValueError, TypeError):
        return None


def run_matrix(
    provinsi: str = config.KALSEL_KODE,
    out_prefix: str = "kalsel_matrix",
    delay_range: tuple[float, float] = (0.7, 1.5),
    only: list[str] | None = None,
    dry_run: bool = False,
    max_jobs: int | None = None,
    save_raw: bool = False,
    gapfill: bool = False,
) -> dict:
    """Jalankan crawl matriks. Mengembalikan dict ringkasan."""
    config.ensure_dirs()
    outdir = config.PARSED_DIR
    ckpt_path = outdir / f"_{out_prefix}_checkpoint.json"
    jsonl_path = outdir / f"_{out_prefix}_results.jsonl"
    errdir = config.RAW_DIR / "errors"

    client = PoliteClient(delay_range=delay_range)

    # --- 1) Katalog indikator aktif -------------------------------------
    log.info("Mengambil katalog indikator dari /dashboard/ ...")
    ind_html = client.get("/dashboard/").html_content
    indicators = parse_indikator_options(ind_html)
    if only:
        indicators = [i for i in indicators if i["kode"] in set(only)]
    log.info("  -> %d indikator akan diproses.", len(indicators))

    # --- 2) Tahun valid per indikator (via ambil_nasional) --------------
    jobs: list[tuple[str, str, str]] = []  # (kode, nama, tahun)
    years_by_ind: dict[str, list[str]] = {}
    for idx, ind in enumerate(indicators, 1):
        yrs: list[str] = []
        # Indikator yang benar-benar kosong jarang; ulangi sekali-dua kali bila 0
        # tahun untuk menghindari kehilangan data karena respons transien/rate-limit.
        for attempt in range(3):
            h = client.post("/dashboard/ambil_nasional.php",
                            data={"indikator": ind["kode"], "tahun": "2025"}).html_content
            yrs = parse_tahun_options(h)
            if yrs:
                break
        years_by_ind[ind["kode"]] = yrs
        for y in yrs:
            jobs.append((ind["kode"], ind["nama"], y))
        log.info("  [%d/%d] indikator %s: %d tahun", idx, len(indicators), ind["kode"], len(yrs))

    if max_jobs:
        jobs = jobs[:max_jobs]

    # --- 2b) Gap-fill (opsional): sapu indikator yang belum punya baris ----
    # Sebagian indikator (mis. #4 JUMLAH PENDUDUK) punya data di table_kab.php
    # walau ambil_nasional.php melaporkan 0 tahun. Untuk itu, probe indikator
    # yang belum menghasilkan baris apa pun di SEMUA tahun pada himpunan tahun
    # global (union), agar tidak ada data yang terlewat.
    if gapfill:
        union_years = sorted({y for vs in years_by_ind.values() for y in vs}, key=lambda x: int(x))
        have_rows = {r["indikator_kode"] for r in _load_jsonl(jsonl_path)}
        existing = {(k, y) for (k, _n, y) in jobs}
        zero = [ind for ind in indicators if ind["kode"] not in have_rows]
        added = 0
        for ind in zero:
            for y in union_years:
                if (ind["kode"], y) not in existing:
                    jobs.append((ind["kode"], ind["nama"], y))
                    added += 1
        log.info("GAP-FILL: %d indikator kosong x %d tahun -> +%d tugas", len(zero), len(union_years), added)

    log.info("TOTAL tugas (indikator×tahun) = %d", len(jobs))

    if dry_run:
        return {
            "dry_run": True,
            "indicators": len(indicators),
            "jobs": len(jobs),
            "years_total": sum(len(v) for v in years_by_ind.values()),
            "years_by_ind": years_by_ind,
        }

    # --- 3) Siapkan checkpoint (resume) ---------------------------------
    done: set[str] = set()
    if ckpt_path.exists():
        try:
            done = set(json.loads(ckpt_path.read_text(encoding="utf-8")).get("done", []))
        except Exception:  # noqa: BLE001
            done = set()
    if done:
        log.info("Resume: %d tugas sudah selesai sebelumnya.", len(done))

    errors: list[dict] = []
    t0 = time.monotonic()
    processed_now = 0

    def ckpt_save() -> None:
        tmp = ckpt_path.with_suffix(".tmp")
        tmp.write_text(json.dumps({"done": sorted(done)}, ensure_ascii=False), encoding="utf-8")
        tmp.replace(ckpt_path)

    # --- 4) Eksekusi -------------------------------------
    with jsonl_path.open("a", encoding="utf-8") as jf:
        for i, (kode, nama, tahun) in enumerate(jobs, 1):
            key = f"{kode}|{tahun}"
            if key in done:
                continue
            try:
                h = client.post(
                    "/dashboard/table_kab.php",
                    data={"indikator": kode, "tahun": tahun, "provinsi": provinsi},
                ).html_content
                if save_raw:
                    rp = config.RAW_DIR / "matrix" / f"{kode}_{tahun}.html"
                    rp.parent.mkdir(parents=True, exist_ok=True)
                    rp.write_text(h, encoding="utf-8")
                tbl = parse_table_kab(h, tahun=tahun)
                for row in tbl["rows"]:
                    rec = {
                        "indikator_kode": kode,
                        "indikator": nama,
                        "tahun": tahun,
                        "no": row["no"],
                        "wilayah": row["wilayah"],
                        "nilai": row["nilai"],
                        "nilai_num": _to_number(row["nilai"]),
                        "sumber": row["sumber"] or tbl.get("sumber", ""),
                    }
                    jf.write(json.dumps(rec, ensure_ascii=False) + "\n")
                jf.flush()
                done.add(key)
                processed_now += 1
            except Exception as exc:  # noqa: BLE001
                log.warning("GAGAL %s tahun %s: %s", kode, tahun, exc)
                errors.append({"indikator_kode": kode, "tahun": tahun, "error": str(exc)})
                errdir.mkdir(parents=True, exist_ok=True)
                (errdir / f"{kode}_{tahun}.txt").write_text(str(exc), encoding="utf-8")

            if processed_now % 20 == 0:
                ckpt_save()
                elapsed = time.monotonic() - t0
                rate = processed_now / elapsed if elapsed else 0
                remaining = len(jobs) - len(done)
                eta = remaining / rate if rate else 0
                log.info("  progres: %d/%d diproses (baru %d) | %.2f job/s | ETA %.0fs | error %d",
                         len(done), len(jobs), processed_now, rate, eta, len(errors))

    ckpt_save()

    # --- 5) Susun output akhir ------------------------------------------
    log.info("Menyusun output akhir dari JSONL ...")
    records = _load_jsonl(jsonl_path)
    # dedup berdasarkan (indikator_kode, tahun, wilayah)
    seen: set[tuple] = set()
    uniq: list[dict] = []
    for r in records:
        k = (r["indikator_kode"], r["tahun"], r["wilayah"])
        if k in seen:
            continue
        seen.add(k)
        uniq.append(r)

    # urutkan: kode (numerik), tahun, no
    def _sort_key(r):
        try:
            kk = int(r["indikator_kode"])
        except (ValueError, TypeError):
            kk = 10**9
        try:
            yy = int(r["tahun"])
        except (ValueError, TypeError):
            yy = 0
        try:
            nn = int(str(r["no"]).rstrip("."))
        except (ValueError, TypeError):
            nn = 0
        return (kk, yy, nn)

    uniq.sort(key=_sort_key)
    long_fields = ["indikator_kode", "indikator", "tahun", "no", "wilayah", "nilai", "nilai_num", "sumber"]
    save_csv(uniq, outdir / f"{out_prefix}_long.csv", fieldnames=long_fields)
    save_json(uniq, outdir / f"{out_prefix}_long.json")

    # Wide pivot: baris = wilayah, kolom = "<kode> <nama> [tahun]"
    cols_order: list[str] = []
    col_meta: dict[str, tuple] = {}
    pivot: dict[str, dict] = {}
    wilayah_order: list[str] = []
    for r in uniq:
        col = f"{r['indikator_kode']} {r['indikator']} [{r['tahun']}]"
        if col not in col_meta:
            col_meta[col] = _sort_key(r)
            cols_order.append(col)
        w = r["wilayah"]
        if w not in pivot:
            pivot[w] = {"wilayah": w}
            wilayah_order.append(w)
        pivot[w][col] = r["nilai"]
    cols_order.sort(key=lambda c: col_meta[c])
    wide_rows = [pivot[w] for w in wilayah_order]
    wide_fields = ["wilayah"] + cols_order
    save_csv(wide_rows, outdir / f"{out_prefix}_wide.csv", fieldnames=wide_fields)

    # --- 6) Ringkasan ----------------------------------------------------
    per_ind: dict[str, dict] = {}
    for r in uniq:
        d = per_ind.setdefault(r["indikator_kode"], {"indikator": r["indikator"], "rows": 0, "tahun": set()})
        d["rows"] += 1
        d["tahun"].add(r["tahun"])
    summary = {
        "provinsi": provinsi,
        "indikator_diproses": len(indicators),
        "tugas_total": len(jobs),
        "tugas_selesai": len(done),
        "observasi": len(uniq),
        "wilayah": len(wilayah_order),
        "kolom_wide": len(cols_order),
        "errors": errors,
        "per_indikator": {
            k: {"indikator": v["indikator"], "rows": v["rows"], "tahun": sorted(v["tahun"], key=int)}
            for k, v in sorted(per_ind.items(), key=lambda kv: (int(kv[0]) if kv[0].isdigit() else 10**9))
        },
        "elapsed_sec": round(time.monotonic() - t0, 1),
    }
    save_json(summary, outdir / f"{out_prefix}_summary.json")
    log.info("SELESAI: %d observasi, %d wilayah, %d kolom. errors=%d",
             len(uniq), len(wilayah_order), len(cols_order), len(errors))
    return summary
