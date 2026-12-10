"""Buat dashboard HTML mandiri dari hasil collect di data/.

Sumber (jangan edit manual):
  data/parsed/kalsel_matrix_long.json      57 indikator x tahun x 13 kab/kota
  data/parsed/kalsel_matrix_summary.json   cakupan crawl
  data/parsed/kalsel_capaian_indikator.csv capaian tingkat provinsi (wpi_wil)
  data/analysis/composite_index_pilar.csv  peringkat komposit berbobot pilar
  data/analysis/pillar_scores.csv          skor 5 pilar per kab/kota
  data/analysis/latest_value.csv           nilai terbaru per indikator x wilayah
  data/analysis/trends_mean.csv            tren rata-rata antar-wilayah
  data/raw/kalsel_peta_tfr_2025.html       geometri SVG peta Kalsel (ambil_kalsel.php)

Output: data/dashboard/index.html (satu file, data tertanam, tanpa CDN).
Jalankan ulang setiap habis crawl/analisis:  python build_dashboard.py
"""
import csv
import json
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from html.parser import HTMLParser

ROOT = Path(__file__).parent
PARSED, ANALYSIS = ROOT / "data/parsed", ROOT / "data/analysis"
OUT = ROOT / "data/dashboard/index.html"


def read_csv(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


# suffix data-name SVG ("Kab Tanah Laut 01") -> nama wilayah di matriks hasil crawl
CODE2WIL = {1: "KABUPATEN TANAH LAUT", 2: "KABUPATEN KOTABARU", 3: "KABUPATEN BANJAR",
            4: "KABUPATEN BARITO KUALA", 5: "KABUPATEN TAPIN", 6: "KABUPATEN HULU SUNGAI SELATAN",
            7: "KABUPATEN HULU SUNGAI TENGAH", 8: "KABUPATEN HULU SUNGAI UTARA",
            9: "KABUPATEN TABALONG", 10: "KABUPATEN TANAH BUMBU", 11: "KABUPATEN BALANGAN",
            71: "KOTA BANJARMASIN", 72: "KOTA BANJARBARU"}


def read_peta(wilayah):
    """13 <path> geometri Kalsel dari SVG asli SIPERINDU -> [{w, d}] + viewBox."""
    class P(HTMLParser):
        def __init__(self):
            super().__init__(); self.paths = []; self.vb = "0 0 326 397"
        def handle_starttag(self, tag, attrs):
            a = dict(attrs)
            if tag == "svg" and a.get("viewbox"): self.vb = a["viewbox"]
            if tag == "path" and a.get("data-name") and a.get("d"): self.paths.append(a)
    p = P()
    p.feed((ROOT / "data/raw/kalsel_peta_tfr_2025.html").read_text(encoding="utf-8", errors="ignore"))
    out = []
    for a in p.paths:
        w = CODE2WIL[int(a["data-name"].rsplit(" ", 1)[-1])]
        assert w in wilayah, f"peta: {w} tidak ada di matriks"
        out.append({"w": w, "d": a["d"]})
    assert len(out) == 13, f"peta: {len(out)} path, expected 13"
    return p.vb, out


def build_data():
    matrix = json.loads((PARSED / "kalsel_matrix_long.json").read_text(encoding="utf-8"))
    summary = json.loads((PARSED / "kalsel_matrix_summary.json").read_text(encoding="utf-8"))
    wilayah = sorted({r["wilayah"] for r in matrix})
    widx = {w: i for i, w in enumerate(wilayah)}
    ind = {}
    for kode, info in summary["per_indikator"].items():
        ind[kode] = {"kode": kode, "nama": info["indikator"], "tahun": sorted(info["tahun"])}
    # rows ringkas: [kode, tahun, wilayah_idx, nilai_num, nilai_asli, sumber]
    rows = [[r["indikator_kode"], int(r["tahun"]), widx[r["wilayah"]],
             r.get("nilai_num"), r["nilai"], r.get("sumber", "")] for r in matrix]
    rows.sort(key=lambda x: (x[0], x[1], x[2]))

    tren = defaultdict(list)
    for r in read_csv(ANALYSIS / "trends_mean.csv"):
        tren[r["indikator_kode"]].append([int(r["tahun"]), float(r["rata2_wilayah"])])

    latest = {r["wilayah"]: {k: v for k, v in r.items() if k != "wilayah" and v != ""}
              for r in read_csv(ANALYSIS / "latest_value.csv")}
    peta_vb, peta = read_peta(wilayah)

    return {
        "generated": datetime.now().strftime("%d %b %Y %H:%M"),
        "summary": {"indikator": summary["indikator_diproses"], "wilayah": summary["wilayah"],
                    "observasi": summary["observasi"], "tugas": summary["tugas_total"],
                    "tahun_min": min(int(t) for v in ind.values() for t in v["tahun"]),
                    "tahun_max": max(int(t) for v in ind.values() for t in v["tahun"])},
        "wilayah": wilayah,
        "indikator": [ind[k] for k in sorted(ind, key=lambda k: int(k))],
        "rows": rows,
        "tren": dict(tren),
        "komposit": read_csv(ANALYSIS / "composite_index_pilar.csv"),
        "pilar": read_csv(ANALYSIS / "pillar_scores.csv"),
        "latest": latest,
        "peta_vb": peta_vb,
        "peta": peta,
        "capaian_provinsi": read_csv(PARSED / "kalsel_capaian_indikator.csv"),
    }


HTML = r"""<!doctype html>
<html lang="id"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Dashboard SIPERINDU — Kalimantan Selatan</title>
<style>
:root{--bg:#eef3f0;--card:#fff;--ink:#143328;--muted:#40564b;--line:#cfded4;--soft:#e9f2ec;
--brand:#0e7a55;--brand2:#128a5f;--brand-hover:#0a5c40;--gold:#d9a441;--bad:#b33624;--radius:16px;--head:86px}
*{box-sizing:border-box} body{margin:0;font:16px/1.55 system-ui,Segoe UI,Arial,sans-serif;background:var(--bg);color:var(--ink)}
a{color:var(--brand)} :focus-visible{outline:3px solid var(--gold);outline-offset:2px;border-radius:6px}
html{scroll-behavior:smooth;scroll-padding-top:var(--head)}
@media(prefers-reduced-motion:reduce){html{scroll-behavior:auto}*,*::before,*::after{transition:none!important;animation:none!important}}
header{position:sticky;top:0;z-index:5;background:#0b3d2c;color:#fff;padding:12px 20px;box-shadow:0 2px 12px #0003}
header .wrap{display:flex;gap:14px;align-items:center;flex-wrap:wrap;max-width:1240px;margin:auto}
.logo{font-size:24px} h1{font-size:19px;margin:0} header p{margin:2px 0 0;color:#bfe3d4;font-size:12.5px}
nav{margin-left:auto;display:flex;gap:6px;flex-wrap:wrap}
nav a{color:#fff;text-decoration:none;padding:8px 14px;border-radius:99px;font-size:13.5px;font-weight:600;border:1px solid #ffffff2e;background:#ffffff14;display:inline-flex;align-items:center;min-height:44px;transition:background .2s}
nav a:hover{background:var(--brand-hover)}
nav a[aria-current="true"]{background:var(--gold);color:#17352a;border-color:transparent}
main{max-width:1240px;margin:auto;padding:24px 20px;display:grid;gap:22px;counter-reset:sec}
main>*,.top-grid>*,.grid2>*{min-width:0}
.kpis{display:grid;grid-template-columns:repeat(6,minmax(0,1fr));gap:14px}
.kpi{background:var(--card);border:1px solid var(--line);border-top:3px solid var(--brand);border-radius:var(--radius);padding:16px 18px;min-height:94px;min-width:0;display:flex;flex-direction:column;justify-content:center;box-shadow:0 1px 3px #17352a12}
.kpi b{font-size:26px;line-height:1.15;color:var(--brand)} .kpi span{color:var(--muted);font-size:12.5px;font-weight:600;text-transform:uppercase;letter-spacing:.04em;margin-top:4px}
section{background:var(--card);border:1px solid var(--line);border-radius:var(--radius);padding:22px 24px;box-shadow:0 1px 3px #17352a12;scroll-margin-top:var(--head);counter-increment:sec}
section.latest{counter-increment:none}
h2{margin:0 0 6px;font-size:20px;line-height:1.3} h2::before{content:counter(sec) ".  ";color:var(--brand)}
h3{margin:0 0 4px;font-size:16px}
.sub{color:var(--muted);font-size:13.5px;line-height:1.5;margin:0 0 16px}
.grid2{display:grid;grid-template-columns:1fr 1fr;gap:22px;align-items:start}
.top-grid{display:grid;grid-template-columns:minmax(360px,5fr) 7fr;gap:22px;align-items:stretch}
.detail-grid{grid-template-columns:1.12fr .88fr;align-items:stretch}
#peta{display:flex;flex-direction:column} #petaSvg{flex:1}
@media(max-width:1024px){.top-grid,.grid2,.detail-grid{grid-template-columns:minmax(0,1fr)}.kpis{grid-template-columns:repeat(3,minmax(0,1fr))}}
@media(max-width:560px){:root{--head:118px}header{padding:10px 14px}header p{display:none}header .wrap{gap:8px}.logo{font-size:20px}h1{font-size:17px}nav{margin-left:0;flex-wrap:nowrap;overflow-x:auto;max-width:100%;padding:2px 2px 4px;scrollbar-width:none}nav::-webkit-scrollbar{display:none}nav a{flex:0 0 auto}.kpis{grid-template-columns:repeat(2,minmax(0,1fr))}.kpi{min-height:84px;padding:13px 14px}.kpi b{font-size:20px}main{padding:16px 12px;gap:16px}section{padding:18px}#btnCsv{width:100%}}
table{width:100%;border-collapse:collapse;font-size:13.5px} th,td{padding:8px 12px;border-bottom:1px solid var(--line);text-align:left;vertical-align:top}
th{background:var(--soft);text-transform:uppercase;font-size:11.5px;font-weight:700;letter-spacing:.05em;color:var(--muted)}
thead th{position:sticky;top:0;z-index:1}
tbody tr:nth-child(even){background:#f7faf8} tbody tr{transition:background .15s} tbody tr:hover{background:#eef6f1} tbody tr[tabindex]{cursor:pointer}
tr.sel{background:#e2f2e9!important} .num{text-align:right;font-variant-numeric:tabular-nums}
.bar{height:12px;background:#e3e8e5;border-radius:6px;min-width:80px} .bar i{display:block;height:100%;background:var(--brand);border-radius:6px}
.badge{display:inline-block;padding:2px 9px;border-radius:99px;font-size:12px;font-weight:600;background:#eef5f1}
.b-awas{background:#fdeceb;color:var(--bad)} .b-waspada{background:#fdf3e3;color:#7a5508} .b-normal{background:#e6f4ec;color:var(--brand)}
select,input[type=search]{padding:9px 12px;border:1px solid #b9cfc1;border-radius:10px;font-size:14px;min-height:44px;background:#fcfefd;color:var(--ink)}
label{font-size:13px;font-weight:600;color:var(--muted);display:grid;gap:5px}
select,input[type=search]{max-width:100%;min-width:0;width:100%}
.controls>label{flex:1 1 220px;min-width:0}
.controls{display:flex;gap:14px;flex-wrap:wrap;align-items:end;margin-bottom:16px}
#tabel .controls label:first-child{flex:1 1 260px}
button{padding:9px 16px;border:0;border-radius:10px;background:var(--brand);color:#fff;font-weight:600;cursor:pointer;min-height:44px;font-size:14px;transition:background .2s}
button:hover{background:var(--brand-hover)}
.scroll{overflow:auto;max-height:460px;border:1px solid var(--line);border-radius:10px;overscroll-behavior:contain}
#tabel table{min-width:620px}
#peringkat .scroll{max-height:none}
#peringkat table{font-size:13px} #peringkat td,#peringkat th{padding-top:15px;padding-bottom:15px}
.latest .scroll{max-height:600px}
svg text{font-size:13px;font-family:system-ui,sans-serif;fill:var(--ink)} svg .mut{fill:var(--muted)}
footer{color:var(--muted);font-size:13.5px;max-width:1200px;margin:auto;padding:0 20px 28px}
#petaSvg{display:flex;justify-content:center;align-items:center;background:#f7faf8;border:1px solid var(--line);border-radius:12px;padding:12px}
#petaSvg svg{max-width:min(100%,400px);height:auto}
#petaSvg path{cursor:pointer;transition:fill .2s} #petaSvg path:hover{stroke:#143328;stroke-width:1.5} #petaSvg path:focus-visible{stroke:var(--gold);stroke-width:3;outline:none}
.peta-legend{display:flex;flex-wrap:wrap;gap:6px 16px;justify-content:center;margin-top:12px;font-size:12.5px}
.peta-legend .tt{flex:0 0 100%;text-align:center}
.peta-legend .li{display:inline-flex;align-items:center;gap:6px}
.sw{display:inline-block;width:22px;height:14px;border:1px solid var(--line);border-radius:3px}
.peta-sel{margin:12px 0 0!important;background:var(--soft);border:1px solid var(--line);border-radius:10px;padding:10px 14px;text-align:center}
#radar{display:flex;justify-content:center;align-items:center;flex:1} #radar svg{max-width:min(100%,460px);height:auto}
#pilarBars{margin-top:8px;border-top:1px dashed var(--line);padding-top:12px}
#barChart,#lineChart{min-width:0;overflow-x:auto} #barChart svg,#lineChart svg{display:block;min-width:520px}
</style></head><body>
<header><div class="wrap"><span class="logo" aria-hidden="true">▦</span>
<div><h1>Dashboard SIPERINDU — Kalimantan Selatan</h1>
<p>Sumber: <a style="color:#fff" href="https://siperindu.online" target="_blank" rel="noopener">siperindu.online</a> (BKKBN) · dibuat <span id="gen"></span> · data: <code>data/parsed</code> + <code>data/analysis</code></p></div>
<nav aria-label="Navigasi dashboard">
<a href="#peta">Peta</a>
<a href="#peringkat">Peringkat</a><a href="#wilayah">Detail Wilayah</a><a href="#explorer">Explorer Indikator</a><a href="#tabel">Tabel Data</a><a href="#provinsi">Capaian Provinsi</a>
</nav></div></header>
<main>
<div class="kpis" id="kpis" aria-label="Ringkasan cakupan data"></div>

<div class="top-grid">
<section id="peta"><h2>Peta Kabupaten/Kota Kalimantan Selatan</h2>
<p class="sub">Geometri SVG asli SIPERINDU dari endpoint <code>ambil_kalsel.php</code> (tersimpan di <code>data/raw/kalsel_peta_tfr_2025.html</code>). Klik wilayah pada peta untuk detailnya.</p>
<div class="controls"><label>Pewarnaan peta<select id="selPetaMode" aria-label="Sumber pewarnaan peta">
<option value="komposit">Indeks Komposit (berbobot pilar)</option>
<option value="explorer">Ikuti Explorer Indikator di bawah</option></select></label></div>
<div id="petaSvg" role="img" aria-label="Peta choropleth 13 kabupaten kota Kalimantan Selatan"></div>
<div id="petaLegend" class="peta-legend"></div>
<p class="sub peta-sel" id="petaSel" aria-live="polite"></p></section>
<section id="peringkat"><h2>Peringkat Indeks Komposit (berbobot pilar)</h2>
<p class="sub">Skor 0–1 dari 5 pilar BKKBN — <code>data/analysis/composite_index_pilar.csv</code>. Klik baris untuk detail wilayah.</p>
<div class="scroll" tabindex="0" role="region" aria-label="Tabel peringkat komposit (dapat digulir)"><table><thead><tr><th>#</th><th>Kabupaten/Kota</th><th style="min-width:110px">Skor komposit</th><th class="num">Nilai</th><th class="num">Peringkat bobot sama</th></tr></thead><tbody id="kompositBody"></tbody></table></div></section>
</div>

<div class="grid2 detail-grid">
<section id="wilayah"><h2>Detail Wilayah</h2><p class="sub">Skor 5 pilar + nilai indikator terbaru.</p>
<label>Pilih wilayah<select id="selWilayah" aria-label="Pilih wilayah"></select></label>
<div id="radar" role="img" aria-label="Diagram radar skor pilar"></div><div id="pilarBars"></div></section>

<section class="latest"><h3>Nilai Terbaru per Indikator</h3><p class="sub" id="latestSub"></p>
<div class="scroll" tabindex="0" role="region" aria-label="Tabel nilai terbaru per indikator (dapat digulir)"><table><thead><tr><th>Indikator</th><th class="num">Nilai</th></tr></thead><tbody id="latestBody"></tbody></table></div></section>
</div>

<section id="explorer"><h2>Explorer Indikator</h2><p class="sub">Nilai per kab/kota pada tahun terpilih + tren rata-rata 13 wilayah — dari <code>kalsel_matrix_long.json</code>.</p>
<div class="controls">
<label>Indikator<select id="selIndikator" aria-label="Pilih indikator"></select></label>
<label>Tahun<select id="selTahun" aria-label="Pilih tahun"></select></label>
</div>
<div class="grid2"><div id="barChart" role="img" aria-label="Grafik batang nilai per wilayah"></div><div id="lineChart" role="img" aria-label="Grafik tren rata-rata"></div></div>
<p class="sub" id="expInfo"></p></section>

<section id="tabel"><h2>Tabel Data Matriks</h2><p class="sub">Semua observasi hasil crawl (<span id="rowCount"></span> baris). Filter bebas, ekspor CSV sesuai filter.</p>
<div class="controls">
<label>Cari (wilayah/indikator/sumber)<input type="search" id="q" placeholder="cth: TFR, Banjar, SP2020"></label>
<label>Indikator<select id="fIndikator"><option value="">Semua indikator</option></select></label>
<label>Wilayah<select id="fWilayah"><option value="">Semua wilayah</option></select></label>
<button id="btnCsv" type="button">↓ Ekspor CSV hasil filter</button>
</div>
<p class="sub" id="filterInfo" aria-live="polite"></p>
<div class="scroll" tabindex="0" role="region" aria-label="Tabel data matriks (dapat digulir)"><table><thead><tr><th>Kode</th><th>Indikator</th><th class="num">Tahun</th><th>Wilayah</th><th class="num">Nilai</th><th>Sumber</th></tr></thead><tbody id="dataBody"></tbody></table></div></section>

<section id="provinsi"><h2>Capaian Indikator Provinsi Kalsel</h2><p class="sub">Endpoint <code>/pilar/wpi_wil.php?provinsi=63</code> — <code>kalsel_capaian_indikator.csv</code>.</p>
<div class="scroll" tabindex="0" role="region" aria-label="Tabel capaian indikator provinsi (dapat digulir)"><table><thead><tr><th>Pilar</th><th>Indikator</th><th class="num">Capaian</th><th class="num">Tahun</th><th>Sumber</th><th>Status</th></tr></thead><tbody id="provBody"></tbody></table></div></section>
</main>
<footer>Dashboard digenerate ulang dengan <code>python build_dashboard.py</code> setiap ada crawl/analisis baru. Tidak ada data contoh — semua angka dari file di <code>data/</code>.</footer>

<script id="data" type="application/json">__DATA_JSON__</script>
<script>
"use strict";
const D = JSON.parse(document.getElementById("data").textContent);
const $ = id => document.getElementById(id);
const fmt = (v, d=2) => v == null ? "—" : Number(v).toLocaleString("id-ID",{maximumFractionDigits:d});
const esc = s => String(s).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const indName = Object.fromEntries(D.indikator.map(i => [i.kode, i.nama]));
$("gen").textContent = D.generated;
const setHead = () => document.documentElement.style.setProperty("--head", (document.querySelector("header").offsetHeight + 8) + "px");
setHead(); addEventListener("resize", setHead);
$("kpis").innerHTML = [
  [D.summary.indikator, "indikator aktif"], [D.summary.wilayah, "kabupaten/kota"],
  [fmt(D.summary.observasi,0), "observasi matriks"], [D.summary.tugas, "tugas crawl selesai"],
  [D.summary.tahun_min + "–" + D.summary.tahun_max, "rentang tahun data"],
  [fmt(D.komposit[0].indeks_komposit_pilar,2),
   D.komposit[0].wilayah.replace("KABUPATEN ","Kab. ").replace("KOTA ","Kota ") + " — tertinggi (komposit)"]
].map(([v,l]) => `<div class="kpi"><b>${esc(v)}</b><span>${esc(l)}</span></div>`).join("");

// --- Peringkat komposit ---
$("kompositBody").innerHTML = D.komposit.map(r => {
  const v = +r.indeks_komposit_pilar;
  return `<tr tabindex="0" data-w="${esc(r.wilayah)}" aria-label="Lihat detail ${esc(r.wilayah)}">
  <td>${r.peringkat}</td><td>${esc(r.wilayah)}</td>
  <td><div class="bar"><i style="width:${(v*100).toFixed(1)}%"></i></div></td>
  <td class="num">${fmt(v,3)}</td><td class="num">${r.peringkat_sama_bobot}</td></tr>`;
}).join("");
function selectWilayah(w){
  $("selWilayah").value = w;
  document.querySelectorAll("#kompositBody tr").forEach(tr => tr.classList.toggle("sel", tr.dataset.w === w));
  renderWilayah(w);
  renderMap();
}
$("kompositBody").addEventListener("click", e => { const tr = e.target.closest("tr[data-w]"); if (tr) selectWilayah(tr.dataset.w); });
$("kompositBody").addEventListener("keydown", e => { const tr = e.target.closest("tr[data-w]"); if (tr && (e.key === "Enter" || e.key === " ")) { e.preventDefault(); selectWilayah(tr.dataset.w); } });

// --- Detail wilayah: radar 5 pilar + nilai terbaru ---
const PILAR = Object.keys(D.pilar[0]).filter(k => k !== "wilayah");
const PILAR_SHORT = {"Pengelolaan Kuantitas Penduduk":"Kuantitas","Peningkatan Kualitas Penduduk":"Kualitas","Pembangunan Keluarga":"Keluarga","Penataan Persebaran & Pengarahan Mobilitas Penduduk":"Persebaran","Penataan Administrasi Kependudukan":"Administrasi"};
$("selWilayah").innerHTML = D.wilayah.map(w => `<option>${esc(w)}</option>`).join("");
function renderWilayah(w){
  const p = D.pilar.find(r => r.wilayah === w), vals = PILAR.map(k => +p[k]);
  const cx=190, cy=158, R=102, n=PILAR.length;
  const pt = (i,v) => { const a = -Math.PI/2 + i*2*Math.PI/n; return [cx+Math.cos(a)*R*v, cy+Math.sin(a)*R*v]; };
  const ring = f => PILAR.map((_,i) => pt(i,f).join(",")).join(" ");
  const poly = PILAR.map((_,i) => pt(i,Math.min(vals[i],1)).join(",")).join(" ");
  $("radar").innerHTML = `<svg viewBox="0 0 380 312" width="100%" aria-hidden="true">
    ${[0.25,0.5,0.75,1].map(f => `<polygon points="${ring(f)}" fill="none" stroke="#dbe6df"/>`).join("")}
    <polygon points="${poly}" fill="#128a5f59" stroke="#0a5c40" stroke-width="2.5"/>` +
    PILAR.map((k,i) => { const [x,y]=pt(i,1.24); return `<text x="${x}" y="${y}" text-anchor="middle" font-weight="600">${esc(PILAR_SHORT[k]||k)}<tspan x="${x}" dy="14" class="mut" font-weight="400">${fmt(vals[i],2)}</tspan></text>`; }).join("") + `</svg>`;
  $("pilarBars").innerHTML = PILAR.map((k,i) =>
    `<div style="display:grid;grid-template-columns:minmax(0,1fr) 96px 42px;gap:10px;align-items:center;margin:7px 0">
     <span style="font-size:13px" title="${esc(k)}">${esc(PILAR_SHORT[k]||k)}</span><span class="bar"><i style="width:${(Math.min(vals[i],1)*100).toFixed(1)}%"></i></span><b class="num" style="font-size:13px">${fmt(vals[i],2)}</b></div>`).join("");
  const latest = D.latest[w] || {};
  $("latestSub").textContent = w + " — " + Object.keys(latest).length + " indikator bernilai.";
  $("latestBody").innerHTML = Object.entries(latest)
    .sort((a,b) => (indName[a[0]]||a[0]).localeCompare(indName[b[0]]||b[0]))
    .map(([k,v]) => `<tr><td>${esc(indName[k] || ("Kode " + k))}</td><td class="num">${esc(v)}</td></tr>`).join("");
}
$("selWilayah").addEventListener("change", e => selectWilayah(e.target.value));

// --- Explorer indikator: batang per wilayah + tren ---
function hBars(el, rows, label){
  if (!rows.length){ el.innerHTML = "<p class='sub'>Tidak ada nilai untuk pilihan ini.</p>"; return; }
  const max = Math.max(...rows.map(r => r.v)), W=560, rh=26, H=rows.length*rh+34;
  el.innerHTML = `<svg viewBox="0 0 ${W} ${H}" width="100%"><text x="0" y="14" font-weight="700">${esc(label)}</text><text x="${W}" y="14" text-anchor="end" class="mut">maks ${fmt(max)}</text>` +
    rows.map((r,i) => { const y=24+i*rh, w=Math.max(2,(r.v/max)*(W-250));
      return `<text x="0" y="${y+13}">${esc(r.w.replace("KABUPATEN ","Kab. ").replace("KOTA ","Kota "))}</text>
      <rect x="170" y="${y}" width="${w.toFixed(1)}" height="15" rx="4" fill="#128a5f"/>
      <text x="${175+w}" y="${y+13}" font-weight="600">${fmt(r.v)}</text>`; }).join("") + `</svg>`;
}
function trendLine(el, pts, label){
  if (!pts || pts.length < 2){ el.innerHTML = `<p class='sub'>${esc(label)}: data tren &lt; 2 titik tahun.</p>`; return; }
  const W=520,H=250,x0=52,x1=W-14,y0=24,y1=H-32;
  const xs=pts.map(p=>p[0]), ys=pts.map(p=>p[1]), mn=Math.min(...ys), mx=Math.max(...ys), pad=(mx-mn)*0.15||1;
  const X=t=>x0+(t-Math.min(...xs))/(Math.max(...xs)-Math.min(...xs)||1)*(x1-x0);
  const Y=v=>y1-(v-(mn-pad))/((mx+pad)-(mn-pad))*(y1-y0);
  el.innerHTML = `<svg viewBox="0 0 ${W} ${H}" width="100%"><text x="0" y="14" font-weight="700">${esc(label)}</text>
    ${[mn,(mn+mx)/2,mx].map(v => `<line x1="${x0}" y1="${Y(v)}" x2="${x1}" y2="${Y(v)}" stroke="#b9cfc1"/><text class="mut" x="${x0-4}" y="${Y(v)+4}" text-anchor="end">${fmt(v,0)}</text>`).join("")}
    <polyline fill="none" stroke="#0e7a55" stroke-width="2.5" points="${pts.map(p=>X(p[0])+","+Y(p[1])).join(" ")}"/>` +
    pts.map((p,i) => `<circle cx="${X(p[0])}" cy="${Y(p[1])}" r="3.5" fill="#d9a441"><title>${p[0]}: ${fmt(p[1])}</title></circle>` +
      (i % Math.ceil(pts.length/8) === 0 || i === pts.length-1 ? `<text class="mut" x="${X(p[0])}" y="${y1+17}" text-anchor="middle">${p[0]}</text>` : "")).join("") + `</svg>`;
}

// --- Peta choropleth (geometri SVG asli SIPERINDU, di-embed generator) ---
const MAP_COLORS = ["#cfe5d8", "#9ccdb2", "#5cb08c", "#1f8a64", "#065f46"];
function mapValues(){
  if ($("selPetaMode").value === "explorer"){
    const kode = $("selIndikator").value, tahun = +$("selTahun").value, m = {};
    D.rows.forEach(r => { if (r[0]===kode && r[1]===tahun && r[3]!=null) m[D.wilayah[r[2]]] = r[3]; });
    return {m, label: indName[kode] + " " + tahun};
  }
  const m = {}; D.komposit.forEach(r => m[r.wilayah] = +r.indeks_komposit_pilar);
  return {m, label: "Indeks Komposit berbobot pilar"};
}
function renderMap(){
  const {m, label} = mapValues(), vals = Object.values(m);
  const mn = Math.min(...vals), mx = Math.max(...vals), sel = $("selWilayah").value;
  const col = v => v == null ? "#e5e7e5" : MAP_COLORS[Math.min(4, Math.floor((v-mn)/((mx-mn)||1)*5))];
  $("petaSvg").innerHTML = `<svg viewBox="${D.peta_vb}" width="100%" role="group" aria-label="Peta Kalsel">${D.peta.map(p => {
    const v = m[p.w], isSel = p.w === sel;
    return `<path d="${p.d}" data-w="${esc(p.w)}" tabindex="0" role="button" aria-label="${esc(p.w)}: ${v==null?"tidak ada data":fmt(v,2)} — klik untuk detail wilayah" fill="${col(v)}" stroke="${isSel?"#d9a441":"#54705f"}" stroke-width="${isSel?3:1.2}"><title>${esc(p.w)}: ${v==null?"tidak ada data":fmt(v,2)}</title></path>`;
  }).join("")}</svg>`;
  $("petaLegend").innerHTML = `<div class="tt"><b>${esc(label)}</b> — ${fmt(mn)} s.d. ${fmt(mx)} (rendah → tinggi)</div>` +
    MAP_COLORS.map((c,i) => `<span class="li"><span class="sw" style="background:${c}"></span>${fmt(mn+(mx-mn)*i/5)} – ${fmt(mn+(mx-mn)*(i+1)/5)}</span>`).join("") +
    `<span class="li"><span class="sw" style="background:#e5e7e5"></span>tidak ada data</span>`;
  const kom = D.komposit.find(r => r.wilayah === sel);
  $("petaSel").innerHTML = sel ? `<b>${esc(sel)}</b><br>Nilai pada peta: ${m[sel]==null?"—":fmt(m[sel],2)} (${esc(label)})` +
    (kom ? `<br>Peringkat komposit #${kom.peringkat} — skor ${fmt(kom.indeks_komposit_pilar,3)}` : "") : "";
}
$("petaSvg").addEventListener("click", e => { const p = e.target.closest("path[data-w]"); if (p) selectWilayah(p.dataset.w); });
$("petaSvg").addEventListener("keydown", e => { const p = e.target.closest("path[data-w]"); if (p && (e.key === "Enter" || e.key === " ")) { e.preventDefault(); selectWilayah(p.dataset.w); } });
$("selPetaMode").addEventListener("change", renderMap);
$("selIndikator").innerHTML = D.indikator.map(i => `<option value="${i.kode}">${esc(i.kode)} — ${esc(i.nama)}</option>`).join("");
function renderExplorer(){
  const kode = $("selIndikator").value, ind = D.indikator.find(i => i.kode === kode);
  const cur = $("selTahun").value, def = ind.tahun.includes(cur) ? cur : ind.tahun[ind.tahun.length - 1];
  $("selTahun").innerHTML = ind.tahun.map(t => `<option ${t==def?"selected":""}>${t}</option>`).join("");
  const tahun = +$("selTahun").value;
  const rows = D.rows.filter(r => r[0]===kode && r[1]===tahun && r[3]!=null)
    .map(r => ({w:D.wilayah[r[2]], v:r[3]})).sort((a,b)=>b.v-a.v);
  hBars($("barChart"), rows, ind.nama + " — " + tahun);
  trendLine($("lineChart"), D.tren[kode], "Tren rata-rata antar-wilayah");
  if ($("selPetaMode").value === "explorer") renderMap();
  $("expInfo").textContent = rows.length ? `Tertinggi: ${rows[0].w} (${fmt(rows[0].v)}). Terendah: ${rows[rows.length-1].w} (${fmt(rows[rows.length-1].v)}). ${rows.length} wilayah bernilai.` : "";
}
$("selIndikator").addEventListener("change", () => { $("selTahun").value=""; renderExplorer(); });
$("selTahun").addEventListener("change", renderExplorer);
$("selIndikator").value = indName["9"] ? "9" : D.indikator[0].kode;
renderExplorer();

// --- Tabel data + filter + ekspor ---
$("fIndikator").innerHTML += D.indikator.map(i => `<option value="${i.kode}">${esc(i.nama)}</option>`).join("");
$("fWilayah").innerHTML += D.wilayah.map(w => `<option>${esc(w)}</option>`).join("");
$("rowCount").textContent = fmt(D.rows.length,0);
function filtered(){
  const q = $("q").value.trim().toLowerCase(), fi = $("fIndikator").value, fw = $("fWilayah").value;
  return D.rows.filter(r => (!fi || r[0]===fi) && (!fw || D.wilayah[r[2]]===fw) &&
    (!q || indName[r[0]].toLowerCase().includes(q) || D.wilayah[r[2]].toLowerCase().includes(q) || (r[5]||"").toLowerCase().includes(q)));
}
function renderTable(){
  const rows = filtered(), show = rows.slice(0,150);
  $("filterInfo").textContent = fmt(rows.length,0) + " baris cocok" + (rows.length>150 ? " — menampilkan 150 pertama." : ".");
  $("dataBody").innerHTML = show.map(r => `<tr><td>${r[0]}</td><td>${esc(indName[r[0]])}</td><td class="num">${r[1]}</td>
    <td>${esc(D.wilayah[r[2]])}</td><td class="num">${esc(r[4])}</td><td>${esc(r[5]||"")}</td></tr>`).join("");
}
["q","fIndikator","fWilayah"].forEach(id => $(id).addEventListener("input", renderTable));
$("btnCsv").addEventListener("click", () => {
  const csv = "indikator_kode,indikator,tahun,wilayah,nilai,nilai_num,sumber\n" +
    filtered().map(r => [r[0], '"'+indName[r[0]].replace(/"/g,'""')+'"', r[1], '"'+D.wilayah[r[2]]+'"', '"'+String(r[4]).replace(/"/g,'""')+'"', r[3] ?? "", r[5]||""].join(",")).join("\n");
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob(["\ufeff"+csv], {type:"text/csv"})); a.download = "kalsel_matrix_filtered.csv"; a.click();
});

// --- Capaian provinsi ---
const badge = s => { s = String(s||"").trim(); if (!s) return `<span aria-label="tidak ada status">—</span>`; const c = s.toLowerCase(); return `<span class="badge ${c.includes("awas")?"b-awas":c.includes("waspada")?"b-waspada":"b-normal"}">${esc(s)}</span>`; };
$("provBody").innerHTML = D.capaian_provinsi.map(r =>
  `<tr><td>${esc(r.pilar)}</td><td>${esc(r.indikator)}</td><td class="num">${esc(r.capaian)}</td><td class="num">${esc(r.tahun)}</td><td>${esc(r.sumber)}</td><td>${badge(r.status)}</td></tr>`).join("");
// Nav aktif mengikuti section yang terlihat (scrollspy ringan)
const spy = new IntersectionObserver(es => es.forEach(en => { if (en.isIntersecting) document.querySelectorAll("nav a").forEach(a => { if (a.getAttribute("href") === "#" + en.target.id) a.setAttribute("aria-current","true"); else a.removeAttribute("aria-current"); }); }), {rootMargin:"-100px 0px -60% 0px"});
["peta","peringkat","wilayah","explorer","tabel","provinsi"].forEach(id => { const el = $(id); if (el) spy.observe(el); });

selectWilayah(D.komposit[0].wilayah);
renderTable();
</script></body></html>
"""


def main():
    OUT.parent.mkdir(parents=True, exist_ok=True)
    data = build_data()
    # ponytail: satu file HTML dgn JSON tertanam — gak perlu server/CDN; embed aman dari </script>
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    OUT.write_text(HTML.replace("__DATA_JSON__", payload), encoding="utf-8")
    print(f"dashboard -> {OUT} ({OUT.stat().st_size/1024:.0f} KB)")
    print(f"  indikator={data['summary']['indikator']} wilayah={data['summary']['wilayah']} "
          f"observasi={data['summary']['observasi']} tahun={data['summary']['tahun_min']}-{data['summary']['tahun_max']}")


if __name__ == "__main__":
    main()
