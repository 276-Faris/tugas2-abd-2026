"""Dashboard ulasan produk Amazon (tim AmazonRvw)."""

import os
import time

import plotly.express as px
import polars as pl
import streamlit as st

from src import queries as q

SUMBER = os.environ.get("DATA_SOURCE", q.DEFAULT_DATA_SOURCE)
WARNA_SENTIMEN = {"Positif": "#2a9d8f", "Netral": "#e9c46a", "Negatif": "#c0392b"}
HARI = ["Senin", "Selasa", "Rabu", "Kamis", "Jumat", "Sabtu", "Minggu"]

st.set_page_config(page_title="Dashboard Ulasan Amazon", page_icon="🛍️", layout="wide")


@st.cache_data(ttl=3600, show_spinner="Membaca daftar filter...")
def muat_opsi(sumber):
    return q.query_metadata_filter(q.buat_koneksi(), sumber)


@st.cache_data(ttl=3600, max_entries=20, show_spinner="Menghitung dari data...")
def muat_data(sumber, kategori, sentimen, awal, akhir, verified):
    con = q.buat_koneksi()
    f = {
        "kategori_list": list(kategori) or None,
        "sentimen_list": list(sentimen) or None,
        "tanggal_mulai": awal,
        "tanggal_selesai": akhir,
        "verified_purchase": verified,
    }
    fungsi = {
        "kpi": q.query_ringkasan_kpi,
        "harian": q.query_harian,
        "rating": q.query_distribusi_rating,
        "kategori": q.query_ringkasan_kategori,
        "sentimen": q.query_komposisi_sentimen,
        "verified": q.query_verified_vs_nonverified,
        "cuplikan": q.query_cuplikan_data,
    }
    return {nama: fn(con, sumber, **f) for nama, fn in fungsi.items()}


def angka(n):
    return f"{int(n):,}".replace(",", ".")


def desimal(n, d=2):
    return f"{n:.{d}f}".replace(".", ",")


def per_periode(harian, lebar):
    return (
        harian.group_by(pl.col("tanggal").dt.truncate(lebar).alias("periode"))
        .agg(pl.col("jumlah_ulasan").sum(), pl.col("total_rating").sum())
        .with_columns((pl.col("total_rating") / pl.col("jumlah_ulasan")).round(2).alias("rata_rating"))
        .sort("periode")
    )


def tampilkan(fig, judul, x="", y=""):
    fig.update_layout(title=judul, xaxis_title=x, yaxis_title=y, separators=",.")
    st.plotly_chart(fig, width="stretch")


try:
    opsi = muat_opsi(SUMBER)
except Exception as e:
    st.error(f"Data tidak bisa dibaca. Coba muat ulang halaman. Detail: {e}")
    st.stop()

# --- Sidebar ---
st.sidebar.header("🔍 Filter")
dmin, dmax = opsi["tanggal_min"], opsi["tanggal_max"]
with st.sidebar.form("filter"):
    kategori = st.multiselect("Kategori", opsi["kategori"], placeholder="Semua kategori")
    sentimen = st.multiselect("Sentimen", opsi["sentimen"], placeholder="Semua sentimen")
    status = st.selectbox("Status pembeli", ["Semua", "Terverifikasi", "Tidak terverifikasi"])
    rentang = st.date_input("Rentang tanggal", (dmin, dmax), min_value=dmin, max_value=dmax)
    gran = st.radio("Granularitas tren", ["Harian", "Mingguan", "Bulanan"], index=2, horizontal=True)
    st.form_submit_button("Terapkan filter", type="primary", width="stretch")

st.sidebar.divider()
tanpa_cache = st.sidebar.toggle("Mode demo: matikan cache", help="Untuk membandingkan kecepatan.")
if st.sidebar.button("Kosongkan cache data", width="stretch"):
    st.cache_data.clear()

if len(rentang) != 2:
    st.warning("Pilih tanggal awal dan tanggal akhir, lalu klik Terapkan filter.")
    st.stop()
awal, akhir = rentang
verified = {"Semua": None, "Terverifikasi": True, "Tidak terverifikasi": False}[status]

mulai = time.perf_counter()
pemuat = muat_data.__wrapped__ if tanpa_cache else muat_data
d = pemuat(SUMBER, tuple(kategori), tuple(sentimen), awal, akhir, verified)
if tanpa_cache:
    st.sidebar.caption(f"Waktu muat tanpa cache: {desimal(time.perf_counter() - mulai)} detik")

# --- Judul dan KPI ---
st.title("🛍️ Dashboard Ulasan Produk Amazon")
st.caption(
    f"Sumber: Amazon Reviews 2023 (McAuley Lab) | Periode {awal:%d/%m/%Y} sampai {akhir:%d/%m/%Y} | "
    f"Kategori: {', '.join(kategori) or 'semua'} | Sentimen: {', '.join(sentimen) or 'semua'}"
)

kpi = d["kpi"].row(0, named=True)
total = kpi["total_ulasan"]
if total == 0:
    st.warning("Tidak ada ulasan untuk filter ini. Perlebar tanggal atau kurangi filter.")
    st.stop()

k1, k2, k3, k4 = st.columns(4)
k1.metric("Jumlah ulasan", angka(total), border=True)
k2.metric("Rata-rata rating", f"{desimal(kpi['rata_rating'])} ★", border=True)
k3.metric("Ulasan positif", f"{desimal(kpi['persen_positif'], 1)}%", border=True,
          help="Sentimen hasil prediksi model (F1 macro 0,73).")
k4.metric("Pembeli terverifikasi", f"{desimal(kpi['persen_verified'], 1)}%", border=True)

harian, kat, rating = d["harian"], d["kategori"], d["rating"]
komposisi, ver = d["sentimen"], d["verified"]
bulanan = q.deteksi_anomali_iqr_polars(per_periode(harian, "1mo"))

# --- Insight ---
insight = {}
urut = kat.sort("rata_rating", descending=True)
a, b = urut.row(0, named=True), urut.row(-1, named=True)
insight["kategori"] = (
    f"Rating tertinggi: **{a['kategori']}** ({desimal(a['rata_rating'])}). "
    f"Terendah: **{b['kategori']}** ({desimal(b['rata_rating'])})."
    if urut.height > 1 else f"**{a['kategori']}** memiliki rating {desimal(a['rata_rating'])}."
)

per_sen = dict(komposisi.group_by("sentimen").agg(pl.col("jumlah_ulasan").sum()).iter_rows())
insight["sentimen"] = ", ".join(
    f"{desimal(100 * per_sen.get(s, 0) / total, 1)}% {s.lower()}" for s in WARNA_SENTIMEN
) + " (prediksi model)."

bintang = dict(rating.group_by("rating").agg(pl.col("jumlah_ulasan").sum()).iter_rows())
insight["rating"] = (
    f"Bintang 5 mencakup **{desimal(100 * bintang.get(5, 0) / total, 1)}%** ulasan, "
    f"bintang 1 **{desimal(100 * bintang.get(1, 0) / total, 1)}%**."
)

tahunan = per_periode(harian, "1y")
puncak = tahunan.sort("jumlah_ulasan", descending=True).row(0, named=True)
insight["tren"] = (
    f"Ulasan terbanyak pada **{puncak['periode'].year}**: {angka(puncak['jumlah_ulasan'])}. "
    "Periode di ujung rentang bisa tidak penuh (data berakhir 12/09/2023)."
)

v = {r["verified_purchase"]: r for r in ver.iter_rows(named=True)}
insight["pembeli"] = (
    f"Rating terverifikasi **{desimal(v[True]['rata_rating'])}**, tidak terverifikasi "
    f"**{desimal(v[False]['rata_rating'])}**."
    if len(v) == 2 else "Pilih status pembeli 'Semua' untuk membandingkan."
)

pola_hari = (
    harian.group_by(pl.col("tanggal").dt.weekday().alias("no"))
    .agg(pl.col("jumlah_ulasan").sum()).sort("no")
    .with_columns(pl.col("no").replace_strict(dict(enumerate(HARI, 1)), return_dtype=pl.String).alias("hari"))
)
ramai = pola_hari.sort("jumlah_ulasan", descending=True).row(0, named=True)
insight["hari"] = (
    f"Hari paling ramai: **{ramai['hari']}** ({desimal(100 * ramai['jumlah_ulasan'] / total, 1)}% ulasan)."
)

lonjakan = bulanan.filter(pl.col("is_outlier"))
insight["lonjakan"] = (
    f"**{lonjakan.height} bulan** berada di luar batas IQR jumlah ulasan bulanan."
)

# --- Tab ---
t1, t2, t3, t4, t5 = st.tabs(
    ["📈 Tren", "🗂️ Kategori & Sentimen", "🕒 Pola Waktu", "💡 Insight", "📋 Data"]
)

with t1:
    metrik = st.radio("Metrik", ["Jumlah ulasan", "Rata-rata rating"], horizontal=True)
    kolom = "jumlah_ulasan" if metrik == "Jumlah ulasan" else "rata_rating"
    data = per_periode(harian, {"Harian": "1d", "Mingguan": "1w", "Bulanan": "1mo"}[gran])
    fig = px.line(data.to_pandas(), x="periode", y=kolom, markers=data.height <= 400)
    tampilkan(fig, f"{metrik} ({gran.lower()})", "", metrik)
    st.info(insight["tren"])

with t2:
    kiri, kanan = st.columns(2)
    with kiri:
        fig = px.bar(urut.to_pandas(), x="kategori", y="rata_rating", text="rata_rating", range_y=[0, 5])
        tampilkan(fig, "Rata-rata rating per kategori", "", "Rating")
        st.info(insight["kategori"])
        fig = px.bar(rating.to_pandas(), x="rating", y="persentase", color="kategori", barmode="group")
        tampilkan(fig, "Sebaran rating", "Bintang", "Persen dalam kategori")
        st.info(insight["rating"])
    with kanan:
        fig = px.bar(komposisi.to_pandas(), x="persentase", y="kategori", color="sentimen",
                     orientation="h", color_discrete_map=WARNA_SENTIMEN)
        tampilkan(fig, "Komposisi sentimen", "Persen", "")
        st.info(insight["sentimen"])
        label = ver.with_columns(
            pl.when(pl.col("verified_purchase")).then(pl.lit("Terverifikasi"))
            .otherwise(pl.lit("Tidak terverifikasi")).alias("status")
        )
        fig = px.pie(label.to_pandas(), names="status", values="jumlah_ulasan", hole=0.55)
        tampilkan(fig, "Status pembeli")
        st.info(insight["pembeli"])

with t3:
    fig = px.bar(pola_hari.to_pandas(), x="hari", y="jumlah_ulasan")
    tampilkan(fig, "Jumlah ulasan per hari dalam seminggu", "", "Jumlah ulasan")
    st.info(insight["hari"])
    peta = harian.group_by(
        pl.col("tanggal").dt.year().alias("tahun"), pl.col("tanggal").dt.month().alias("bulan")
    ).agg(pl.col("jumlah_ulasan").sum())
    fig = px.density_heatmap(peta.to_pandas(), x="bulan", y="tahun", z="jumlah_ulasan",
                             histfunc="sum", color_continuous_scale="Reds", nbinsx=12,
                             nbinsy=peta["tahun"].n_unique())
    tampilkan(fig, "Peta ulasan per bulan dan tahun", "Bulan", "Tahun")
    fig = px.line(bulanan.to_pandas(), x="periode", y="jumlah_ulasan")
    fig.add_scatter(x=lonjakan["periode"].to_list(), y=lonjakan["jumlah_ulasan"].to_list(),
                    mode="markers", name="Lonjakan", marker={"color": "#c43d4b", "size": 10})
    tampilkan(fig, "Lonjakan bulanan (IQR)", "", "Jumlah ulasan")
    st.info(insight["lonjakan"])

with t4:
    for i, teks in enumerate(insight.values(), 1):
        st.markdown(f"{i}. {teks}")
    st.caption("Perbedaan antar kelompok tidak membuktikan sebab-akibat.")

with t5:
    st.caption("Maksimal 500 ulasan terbaru, tanpa identitas pengguna dan teks ulasan.")
    st.dataframe(d["cuplikan"].to_pandas(), width="stretch", hide_index=True)
    st.download_button("Unduh ringkasan bulanan (CSV)", bulanan.write_csv(),
                       "ringkasan_bulanan.csv", "text/csv")
