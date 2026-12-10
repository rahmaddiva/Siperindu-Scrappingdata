"""Parser HTML untuk endpoint-endpoint SIPERINDU.

Semua fungsi menerima HTML mentah (str) dan mengembalikan struktur Python
(list of dict). Tidak melakukan I/O jaringan.
"""

from __future__ import annotations

import re
from typing import Any

from scrapling.parser import Selector


def _clean(texts: list[str]) -> str:
    """Gabung beberapa potongan teks & rapikan spasi."""
    joined = " ".join(t for t in texts if t and t.strip())
    return re.sub(r"\s+", " ", joined).strip()


def _cell_text(el) -> str:
    return _clean(el.css("::text").getall())


def _status_from_classes(classes: str) -> str:
    """Petakan kelas warna bootstrap -> label status kualitas capaian."""
    if "bg-success" in classes:
        return "baik"
    if "bg-warning" in classes:
        return "waspada"
    if "bg-danger" in classes:
        return "awas"
    return ""


# ---------------------------------------------------------------------------
# Pilar /pilar/wpi_wil.php  &  /pilar/wpi.php
# ---------------------------------------------------------------------------
def parse_wpi_wil(html: str) -> dict[str, Any]:
    """Parse 'CAPAIAN INDIKATOR PROVINSI ...' (accordion per pilar + baris indikator).

    Mengembalikan::

        {
          "judul": "CAPAIAN INDIKATOR PROVINSI KALIMANTAN SELATAN",
          "pilar": [ {"pilar", "jumlah_indikator", "skor_pilar"} , ... ],
          "indikator": [
             {"pilar", "no", "indikator", "capaian", "tahun", "sumber", "status"},
             ...
          ],
        }
    """
    page = Selector(html)
    h4 = page.css("h4")
    judul = _cell_text(h4[0]) if h4 else ""
    buttons = page.css("button.accordion")
    panels = page.css("div.panel")

    pilar_rows: list[dict[str, Any]] = []
    indikator_rows: list[dict[str, Any]] = []

    for btn, panel in zip(buttons, panels):
        nama_span = btn.css("div.col-7 span::text").get()
        pilar_nama = _clean([nama_span]) if nama_span else _clean(btn.css("div.col-7::text").getall())
        pilar_nama = re.sub(r"^PILAR\s*", "", pilar_nama, flags=re.I).strip()
        nums = [_cell_text(d) for d in btn.css("div.col-1")]
        jumlah = next((n for n in nums if n.isdigit()), "")
        skor = ""
        for d in btn.css("div.bg-success, div.bg-warning, div.bg-danger"):
            skor = _cell_text(d)
            break
        pilar_rows.append({"pilar": pilar_nama, "jumlah_indikator": jumlah, "skor_pilar": skor})

        # Baris indikator di dalam panel
        for row in panel.css("div.row"):
            cells = row.xpath("./div")
            if len(cells) < 5:
                continue
            no = _cell_text(cells[0]).rstrip(".")
            indikator = _cell_text(cells[1])
            capaian_div = cells[2]
            capaian = _cell_text(capaian_div)
            cls = capaian_div.attrib.get("class") or ""
            status = _status_from_classes(cls)
            if not capaian:
                capaian = _clean(capaian_div.css("::text").getall())
            tahun = _cell_text(cells[3])
            sumber = _cell_text(cells[4])
            if indikator:
                indikator_rows.append(
                    {
                        "pilar": pilar_nama,
                        "no": no,
                        "indikator": indikator,
                        "capaian": capaian,
                        "tahun": tahun,
                        "sumber": sumber,
                        "status": status,
                    }
                )

    return {"judul": judul, "pilar": pilar_rows, "indikator": indikator_rows}


# ---------------------------------------------------------------------------
# Daftar wilayah
# ---------------------------------------------------------------------------
def _strip_tags(s: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", s)).strip()


def _extract_select_block(html: str, select_id: str | None = None) -> str:
    """Ambil isi satu blok <select> (berdasarkan id, atau yang pertama)."""
    if select_id:
        m = re.search(
            r'<select\b[^>]*\bid\s*=\s*["\']' + re.escape(select_id) + r'["\'][^>]*>(.*?)</select>',
            html,
            re.S | re.I,
        )
        if m:
            return m.group(1)
    m = re.search(r"<select\b[^>]*>(.*?)</select>", html, re.S | re.I)
    return m.group(1) if m else html


def _options_in(block: str) -> list[tuple[str, str, bool]]:
    """Kembalikan [(value, text, disabled)] dari potongan HTML berisi <option>."""
    out: list[tuple[str, str, bool]] = []
    for m in re.finditer(r"<option\b([^>]*)>(.*?)</option>", block, re.S | re.I):
        attrs, inner = m.group(1), m.group(2)
        vm = re.search(r'value\s*=\s*["\']([^"\']*)["\']', attrs, re.I)
        val = vm.group(1).strip() if vm else ""
        disabled = "disabled" in attrs.lower()
        out.append((val, _strip_tags(inner), disabled))
    return out


def parse_options(html: str, select_id: str | None = None) -> list[dict[str, str]]:
    """Daftar opsi (value/text) dari sebuah <select>, melewati placeholder & disabled."""
    out: list[dict[str, str]] = []
    for val, text, disabled in _options_in(_extract_select_block(html, select_id)):
        if not val or not text or disabled:
            continue
        if text.lower().startswith(("pilih", "--", "- ")):
            continue
        out.append({"value": val, "text": text})
    return out


def parse_daerah_options(html: str) -> list[dict[str, str]]:
    """Parse hasil /pilar/get_daerah.php -> list {"kode","nama"}."""
    out = []
    for opt in parse_options(html):
        out.append({"kode": opt["value"], "nama": opt["text"]})
    return out


def parse_indikator_options(html: str) -> list[dict[str, str]]:
    """Ambil daftar indikator (id + nama) dari <select id="indikator"> dashboard.

    Melewati opsi ``disabled`` (indikator tanpa data).
    """
    return [{"kode": o["value"], "nama": o["text"]} for o in parse_options(html, select_id="indikator")]


def parse_tahun_options(html: str) -> list[str]:
    """Ambil daftar tahun tersedia dari respons ``ambil_nasional.php`` / ``ambil_kalsel.php``."""
    years: list[str] = []
    for m in re.finditer(r'name\s*=\s*["\']satuna["\'][^>]*value\s*=\s*["\'](\d{4})["\']', html, re.I):
        if m.group(1) not in years:
            years.append(m.group(1))
    if not years:  # fallback: urutan value sebelum name
        for m in re.finditer(r'value\s*=\s*["\'](\d{4})["\'][^>]*name\s*=\s*["\']satuna["\']', html, re.I):
            if m.group(1) not in years:
                years.append(m.group(1))
    return years


# ---------------------------------------------------------------------------
# Tabel generik (mis. /data/tabel_indi.php, /data/tabel_dimensi.php)
# ---------------------------------------------------------------------------
def parse_html_table(html: str) -> list[dict[str, str]]:
    """Ubah <table> pertama menjadi list-of-dict berdasarkan header <th>.

    Bila tidak ada <th>, baris pertama dianggap header.
    """
    page = Selector(html)
    table = page.css("table")
    if not table:
        return []
    table = table[0]
    rows = table.css("tr")
    if not rows:
        return []

    def cells(tr) -> list[str]:
        tds = tr.css("th, td")
        return [_cell_text(td) for td in tds]

    header = cells(rows[0])
    out: list[dict[str, str]] = []
    for tr in rows[1:]:
        vals = cells(tr)
        if not any(vals):
            continue
        rec = {}
        for i, key in enumerate(header):
            rec[key or f"kolom_{i}"] = vals[i] if i < len(vals) else ""
        out.append(rec)
    return out


def filter_rows(rows: list[dict[str, str]], column_contains: str, needle: str) -> list[dict[str, str]]:
    """Ambil baris di mana kolom tertentu mengandung ``needle`` (case-insensitive)."""
    needle_l = needle.lower()
    out = []
    for r in rows:
        for k, v in r.items():
            if column_contains.lower() in k.lower() and needle_l in (v or "").lower():
                out.append(r)
                break
    return out


# ---------------------------------------------------------------------------
# /dashboard/table_kab.php  &  /dashboard/table_map.php  (NILAI per wilayah)
# ---------------------------------------------------------------------------
def parse_table_kab(html: str, tahun: str | None = None) -> dict[str, Any]:
    """Parse ``/dashboard/table_kab.php`` -> nilai indikator per kabupaten/kota.

    Struktur respons (sudah diuji): baris ``<th>`` pertama = header
    ``['#', 'KABUPATEN / KOTA', '<tahun>']``; satu baris ``<th>`` tunggal = nama
    sumber (mis. "Pendataan Keluarga 25"); baris ``<td>`` = data
    ``[no, wilayah, nilai]``.

    Mengembalikan::

        {"judul", "tahun", "sumber",
         "rows": [{"no","wilayah","nilai","tahun","sumber"}, ...]}
    """
    page = Selector(html)
    heads = [_strip_tags(h) for h in re.findall(r"<h[1-6][^>]*>(.*?)</h[1-6]>", html, re.S | re.I)]
    judul = " | ".join(h for h in heads if h)
    tables = page.css("table")
    year = tahun or ""
    sumber = ""
    rows: list[dict[str, str]] = []
    if tables:
        for tr in tables[0].css("tr"):
            ths = tr.css("th")
            tds = tr.css("td")
            if ths and not tds:  # header atau baris sumber
                txt = _clean(tr.css("::text").getall())
                m = re.search(r"\b(?:19|20)\d{2}\b", txt)
                if m and not year:
                    year = m.group(0)
                upper = txt.upper()
                if txt and not txt.startswith("#") and "KABUPATEN" not in upper and "KOTA" not in upper and "PROVINSI" not in upper:
                    sumber = txt
                continue
            cells = [_cell_text(c) for c in tds]
            if len(cells) < 3:
                continue
            no, wilayah, nilai = cells[0], cells[1], cells[2]
            if not wilayah:
                continue
            rows.append({"no": no.rstrip("."), "wilayah": wilayah, "nilai": nilai, "tahun": year, "sumber": sumber})
    return {"judul": judul, "tahun": year, "sumber": sumber, "rows": rows}
