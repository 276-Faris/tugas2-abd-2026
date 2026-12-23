"""Unit test untuk src/queries.py (peran Data Backend — tim AmazonRvw).

Jalankan dari akar repo:
    python -m pytest -q
"""

from datetime import date

import duckdb
import polars as pl
import pytest

from src import queries as q


@pytest.fixture
def con():
    return duckdb.connect()


@pytest.fixture
def sample_parquet(tmp_path):
    """Membuat file Parquet mini 60 baris dengan skema 7 kolom Amazon Reviews."""
    kategori_opsi = ["All_Beauty", "Handmade_Products", "Appliances"]
    baris = []

    for i in range(60):
        rating = (i % 5) + 1
        if rating >= 4:
            sentimen = "Positif"
        elif rating == 3:
            sentimen = "Netral"
        else:
            sentimen = "Negatif"

        baris.append(
            {
                "kategori": kategori_opsi[i % 3],
                "tanggal": date(2020 + (i // 15), (i % 12) + 1, 15),
                "rating": rating,
                "sentimen": sentimen,
                "verified_purchase": i % 2 == 0,
                "panjang_ulasan": 50 + (i * 10),
                "helpful_vote": i % 7,
            }
        )

    df = pl.DataFrame(baris).with_columns(
        pl.col("rating").cast(pl.Int8),
        pl.col("panjang_ulasan").cast(pl.Int32),
        pl.col("helpful_vote").cast(pl.Int32),
    )
    jalur = tmp_path / "sample_amazon_reviews.parquet"
    df.write_parquet(jalur)
    return str(jalur)


def test_metadata_filter_lengkap(con, sample_parquet):
    meta = q.query_metadata_filter(con, data_source=sample_parquet)
    assert meta["kategori"] == [
        "All_Beauty",
        "Appliances",
        "Handmade_Products",
    ]
    assert meta["sentimen"] == ["Negatif", "Netral", "Positif"]
    assert meta["tahun_min"] == 2020
    assert meta["tahun_max"] == 2023


def test_ringkasan_kpi_dan_filter_berparameter(con, sample_parquet):
    kpi_semua = q.query_ringkasan_kpi(con, data_source=sample_parquet)
    assert kpi_semua["total_ulasan"][0] == 60
    assert kpi_semua["persen_verified"][0] == pytest.approx(50.0)

    kpi_filter = q.query_ringkasan_kpi(
        con,
        data_source=sample_parquet,
        kategori_list=["All_Beauty"],
        verified_purchase=True,
    )
    assert kpi_filter["total_ulasan"][0] == 10

    kpi_tahun = q.query_ringkasan_kpi(
        con,
        data_source=sample_parquet,
        tahun_mulai=2022,
        tahun_selesai=2023,
    )
    assert kpi_tahun["total_ulasan"][0] == 30


def test_filter_kosong_tidak_error(con, sample_parquet):
    kpi_kosong = q.query_ringkasan_kpi(
        con,
        data_source=sample_parquet,
        kategori_list=[],
    )
    assert kpi_kosong.height == 1
    assert kpi_kosong["total_ulasan"][0] == 0
    assert kpi_kosong["rata_rating"][0] == 0.0


def test_tren_bulanan_terurut_dan_moving_average(con, sample_parquet):
    df_tren = q.query_tren_bulanan(con, data_source=sample_parquet)
    assert df_tren.height > 0
    assert df_tren["periode"].is_sorted()

    df_ma = q.hitung_moving_average_polars(
        df_tren,
        col_name="jumlah_ulasan",
        window_size=3,
    )
    assert "ma_3" in df_ma.columns
    assert df_ma.height == df_tren.height


def test_distribusi_rating_dan_sentimen_total_100_persen(con, sample_parquet):
    df_rating = q.query_distribusi_rating(con, data_source=sample_parquet)
    total_per_kat_rating = df_rating.group_by("kategori").agg(
        pl.col("persentase").sum().alias("total_persen")
    )
    for nilai in total_per_kat_rating["total_persen"].to_list():
        assert nilai == pytest.approx(100.0, abs=0.1)

    df_sen = q.query_komposisi_sentimen(con, data_source=sample_parquet)
    total_per_kat_sen = df_sen.group_by("kategori").agg(
        pl.col("persentase").sum().alias("total_persen")
    )
    for nilai in total_per_kat_sen["total_persen"].to_list():
        assert nilai == pytest.approx(100.0, abs=0.1)


def test_verified_ringkasan_dan_cuplikan_limit(con, sample_parquet):
    df_ver = q.query_verified_vs_nonverified(con, data_source=sample_parquet)
    assert df_ver.height == 2
    assert df_ver["jumlah_ulasan"].sum() == 60

    df_kat = q.query_ringkasan_kategori(con, data_source=sample_parquet)
    assert df_kat.height == 3
    assert df_kat["total_ulasan"].sum() == 60

    df_cuplikan = q.query_cuplikan_data(
        con,
        data_source=sample_parquet,
        limit=10,
    )
    assert df_cuplikan.height == 10
    assert df_cuplikan["tanggal"].is_sorted(descending=True)


def test_deteksi_anomali_iqr_menandai_lonjakan():
    df_uji = pl.DataFrame(
        {"jumlah_ulasan": [10, 12, 11, 13, 12, 10, 11, 250]}
    )
    hasil = q.deteksi_anomali_iqr_polars(df_uji, col_name="jumlah_ulasan")
    assert "is_outlier" in hasil.columns
    assert hasil["is_outlier"].sum() == 1
    assert hasil["is_outlier"][-1] is True

    df_kosong = pl.DataFrame({"jumlah_ulasan": []}, schema={"jumlah_ulasan": pl.Int64})
    hasil_kosong = q.deteksi_anomali_iqr_polars(df_kosong)
    assert hasil_kosong.height == 0
    assert "is_outlier" in hasil_kosong.columns
