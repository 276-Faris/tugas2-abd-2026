from typing import Any, List, Optional, Tuple
import duckdb
import polars as pl

DEFAULT_DATA_SOURCE = (
    "hf://datasets/znlingga/amazon-reviews-2023-processed/"
    "amazon_reviews_processed.parquet"
)


def buat_koneksi() -> duckdb.DuckDBPyConnection:
    """Membuat koneksi DuckDB in-process siap pakai."""
    return duckdb.connect()


def _execute_to_polars(
    con: duckdb.DuckDBPyConnection,
    sql: str,
    params: List[Any],
) -> pl.DataFrame:
    """Menjalankan kueri berparameter (?) dan mengembalikan Polars DataFrame."""
    rel = con.execute(sql, params)
    for method_name in ("to_arrow_table", "pl", "fetch_arrow_table", "arrow"):
        method = getattr(rel, method_name, None)
        if callable(method):
            try:
                result = method()
                if isinstance(result, pl.DataFrame):
                    return result
                return pl.from_arrow(result)
            except AttributeError:
                continue
    raise RuntimeError("Gagal mengonversi hasil kueri DuckDB ke Polars.")


def _build_where_clause(
    kategori_list: Optional[List[str]] = None,
    tahun_mulai: Optional[int] = None,
    tahun_selesai: Optional[int] = None,
    verified_purchase: Optional[bool] = None,
    sentimen_list: Optional[List[str]] = None,
) -> Tuple[str, List[Any]]:
    """Menyusun klausa WHERE dan daftar parameter (?) secara aman."""
    conditions: List[str] = ["1 = 1"]
    params: List[Any] = []

    if kategori_list is not None:
        if len(kategori_list) == 0:
            conditions.append("1 = 0")
        else:
            placeholders = ", ".join(["?"] * len(kategori_list))
            conditions.append(f"kategori IN ({placeholders})")
            params.extend(kategori_list)

    if tahun_mulai is not None:
        conditions.append("EXTRACT(YEAR FROM tanggal) >= ?")
        params.append(int(tahun_mulai))

    if tahun_selesai is not None:
        conditions.append("EXTRACT(YEAR FROM tanggal) <= ?")
        params.append(int(tahun_selesai))

    if verified_purchase is not None:
        conditions.append("verified_purchase = ?")
        params.append(bool(verified_purchase))

    if sentimen_list is not None:
        if len(sentimen_list) == 0:
            conditions.append("1 = 0")
        else:
            placeholders = ", ".join(["?"] * len(sentimen_list))
            conditions.append(f"sentimen IN ({placeholders})")
            params.extend(sentimen_list)

    return " AND ".join(conditions), params


def query_metadata_filter(
    con: duckdb.DuckDBPyConnection,
    data_source: str = DEFAULT_DATA_SOURCE,
) -> dict:
    """Mengambil opsi filter kategori, sentimen, dan rentang tahun dataset."""
    df_kat = _execute_to_polars(
        con,
        "SELECT DISTINCT kategori FROM read_parquet(?) ORDER BY kategori ASC",
        [data_source],
    )
    df_sen = _execute_to_polars(
        con,
        "SELECT DISTINCT sentimen FROM read_parquet(?) ORDER BY sentimen ASC",
        [data_source],
    )
    df_tahun = _execute_to_polars(
        con,
        """
        SELECT
            CAST(MIN(EXTRACT(YEAR FROM tanggal)) AS INTEGER) AS tahun_min,
            CAST(MAX(EXTRACT(YEAR FROM tanggal)) AS INTEGER) AS tahun_max
        FROM read_parquet(?)
        """,
        [data_source],
    )

    return {
        "kategori": df_kat["kategori"].to_list(),
        "sentimen": df_sen["sentimen"].to_list(),
        "tahun_min": df_tahun["tahun_min"][0],
        "tahun_max": df_tahun["tahun_max"][0],
    }


def query_ringkasan_kpi(
    con: duckdb.DuckDBPyConnection,
    data_source: str = DEFAULT_DATA_SOURCE,
    kategori_list: Optional[List[str]] = None,
    tahun_mulai: Optional[int] = None,
    tahun_selesai: Optional[int] = None,
    verified_purchase: Optional[bool] = None,
    sentimen_list: Optional[List[str]] = None,
) -> pl.DataFrame:
    """Menghitung metrik utama untuk 4 kartu KPI dashboard."""
    where_sql, filter_params = _build_where_clause(
        kategori_list=kategori_list,
        tahun_mulai=tahun_mulai,
        tahun_selesai=tahun_selesai,
        verified_purchase=verified_purchase,
        sentimen_list=sentimen_list,
    )
    sql = f"""
        SELECT
            COUNT(*) AS total_ulasan,
            COALESCE(ROUND(AVG(rating), 2), 0.0) AS rata_rating,
            COALESCE(
                ROUND(
                    100.0 * SUM(
                        CASE WHEN sentimen = 'Positif' THEN 1 ELSE 0 END
                    ) / NULLIF(COUNT(*), 0),
                    2
                ),
                0.0
            ) AS persen_positif,
            COALESCE(
                ROUND(
                    100.0 * SUM(
                        CASE WHEN verified_purchase THEN 1 ELSE 0 END
                    ) / NULLIF(COUNT(*), 0),
                    2
                ),
                0.0
            ) AS persen_verified,
            COALESCE(ROUND(AVG(panjang_ulasan), 1), 0.0) AS rata_panjang_ulasan,
            COALESCE(CAST(SUM(helpful_vote) AS BIGINT), 0) AS total_helpful_vote
        FROM read_parquet(?)
        WHERE {where_sql}
    """
    return _execute_to_polars(con, sql, [data_source, *filter_params])


def query_tren_bulanan(
    con: duckdb.DuckDBPyConnection,
    data_source: str = DEFAULT_DATA_SOURCE,
    kategori_list: Optional[List[str]] = None,
    tahun_mulai: Optional[int] = None,
    tahun_selesai: Optional[int] = None,
    verified_purchase: Optional[bool] = None,
    sentimen_list: Optional[List[str]] = None,
) -> pl.DataFrame:
    """Mengagregasi volume ulasan dan rata-rata rating secara bulanan."""
    where_sql, filter_params = _build_where_clause(
        kategori_list=kategori_list,
        tahun_mulai=tahun_mulai,
        tahun_selesai=tahun_selesai,
        verified_purchase=verified_purchase,
        sentimen_list=sentimen_list,
    )
    sql = f"""
        SELECT
            CAST(date_trunc('month', tanggal) AS DATE) AS periode,
            COUNT(*) AS jumlah_ulasan,
            ROUND(AVG(rating), 2) AS rata_rating,
            ROUND(
                100.0 * SUM(
                    CASE WHEN sentimen = 'Positif' THEN 1 ELSE 0 END
                ) / NULLIF(COUNT(*), 0),
                2
            ) AS persen_positif
        FROM read_parquet(?)
        WHERE {where_sql}
        GROUP BY 1
        ORDER BY 1 ASC
    """
    return _execute_to_polars(con, sql, [data_source, *filter_params])


def query_volume_tahunan(
    con: duckdb.DuckDBPyConnection,
    data_source: str = DEFAULT_DATA_SOURCE,
    kategori_list: Optional[List[str]] = None,
    tahun_mulai: Optional[int] = None,
    tahun_selesai: Optional[int] = None,
    verified_purchase: Optional[bool] = None,
    sentimen_list: Optional[List[str]] = None,
) -> pl.DataFrame:
    """Mengagregasi jumlah ulasan dan rata-rata rating per tahun dan kategori."""
    where_sql, filter_params = _build_where_clause(
        kategori_list=kategori_list,
        tahun_mulai=tahun_mulai,
        tahun_selesai=tahun_selesai,
        verified_purchase=verified_purchase,
        sentimen_list=sentimen_list,
    )
    sql = f"""
        SELECT
            CAST(EXTRACT(YEAR FROM tanggal) AS INTEGER) AS tahun,
            kategori,
            COUNT(*) AS jumlah_ulasan,
            ROUND(AVG(rating), 2) AS rata_rating
        FROM read_parquet(?)
        WHERE {where_sql}
        GROUP BY 1, 2
        ORDER BY 1 ASC, 2 ASC
    """
    return _execute_to_polars(con, sql, [data_source, *filter_params])


def query_distribusi_rating(
    con: duckdb.DuckDBPyConnection,
    data_source: str = DEFAULT_DATA_SOURCE,
    kategori_list: Optional[List[str]] = None,
    tahun_mulai: Optional[int] = None,
    tahun_selesai: Optional[int] = None,
    verified_purchase: Optional[bool] = None,
    sentimen_list: Optional[List[str]] = None,
) -> pl.DataFrame:
    """Menghitung distribusi rating 1 sampai 5 beserta persentase per kategori."""
    where_sql, filter_params = _build_where_clause(
        kategori_list=kategori_list,
        tahun_mulai=tahun_mulai,
        tahun_selesai=tahun_selesai,
        verified_purchase=verified_purchase,
        sentimen_list=sentimen_list,
    )
    sql = f"""
        WITH data_filter AS (
            SELECT kategori, rating
            FROM read_parquet(?)
            WHERE {where_sql}
        ),
        total_kat AS (
            SELECT kategori, COUNT(*) AS total_kategori
            FROM data_filter
            GROUP BY kategori
        )
        SELECT
            d.kategori,
            d.rating,
            COUNT(*) AS jumlah_ulasan,
            ROUND(
                COUNT(*) * 100.0 / NULLIF(t.total_kategori, 0),
                2
            ) AS persentase
        FROM data_filter d
        JOIN total_kat t ON d.kategori = t.kategori
        GROUP BY d.kategori, d.rating, t.total_kategori
        ORDER BY d.kategori ASC, d.rating ASC
    """
    return _execute_to_polars(con, sql, [data_source, *filter_params])


def query_ringkasan_kategori(
    con: duckdb.DuckDBPyConnection,
    data_source: str = DEFAULT_DATA_SOURCE,
    kategori_list: Optional[List[str]] = None,
    tahun_mulai: Optional[int] = None,
    tahun_selesai: Optional[int] = None,
    verified_purchase: Optional[bool] = None,
    sentimen_list: Optional[List[str]] = None,
) -> pl.DataFrame:
    """Menghitung statistik per kategori termasuk kuartil panjang ulasan."""
    where_sql, filter_params = _build_where_clause(
        kategori_list=kategori_list,
        tahun_mulai=tahun_mulai,
        tahun_selesai=tahun_selesai,
        verified_purchase=verified_purchase,
        sentimen_list=sentimen_list,
    )
    sql = f"""
        SELECT
            kategori,
            COUNT(*) AS total_ulasan,
            ROUND(AVG(rating), 2) AS rata_rating,
            ROUND(
                100.0 * SUM(
                    CASE WHEN sentimen = 'Positif' THEN 1 ELSE 0 END
                ) / NULLIF(COUNT(*), 0),
                2
            ) AS persen_positif,
            ROUND(AVG(helpful_vote), 2) AS rata_helpful_vote,
            MIN(panjang_ulasan) AS min_panjang,
            CAST(QUANTILE_CONT(panjang_ulasan, 0.25) AS DOUBLE) AS q1_panjang,
            CAST(QUANTILE_CONT(panjang_ulasan, 0.50) AS DOUBLE) AS median_panjang,
            CAST(QUANTILE_CONT(panjang_ulasan, 0.75) AS DOUBLE) AS q3_panjang,
            MAX(panjang_ulasan) AS max_panjang
        FROM read_parquet(?)
        WHERE {where_sql}
        GROUP BY kategori
        ORDER BY total_ulasan DESC
    """
    return _execute_to_polars(con, sql, [data_source, *filter_params])


def query_komposisi_sentimen(
    con: duckdb.DuckDBPyConnection,
    data_source: str = DEFAULT_DATA_SOURCE,
    kategori_list: Optional[List[str]] = None,
    tahun_mulai: Optional[int] = None,
    tahun_selesai: Optional[int] = None,
    verified_purchase: Optional[bool] = None,
    sentimen_list: Optional[List[str]] = None,
) -> pl.DataFrame:
    """Menghitung jumlah dan persentase komposisi sentimen per kategori."""
    where_sql, filter_params = _build_where_clause(
        kategori_list=kategori_list,
        tahun_mulai=tahun_mulai,
        tahun_selesai=tahun_selesai,
        verified_purchase=verified_purchase,
        sentimen_list=sentimen_list,
    )
    sql = f"""
        WITH data_filter AS (
            SELECT kategori, sentimen
            FROM read_parquet(?)
            WHERE {where_sql}
        ),
        total_kat AS (
            SELECT kategori, COUNT(*) AS total_kategori
            FROM data_filter
            GROUP BY kategori
        )
        SELECT
            d.kategori,
            d.sentimen,
            COUNT(*) AS jumlah_ulasan,
            ROUND(
                COUNT(*) * 100.0 / NULLIF(t.total_kategori, 0),
                2
            ) AS persentase
        FROM data_filter d
        JOIN total_kat t ON d.kategori = t.kategori
        GROUP BY d.kategori, d.sentimen, t.total_kategori
        ORDER BY d.kategori ASC, jumlah_ulasan DESC
    """
    return _execute_to_polars(con, sql, [data_source, *filter_params])


def query_verified_vs_nonverified(
    con: duckdb.DuckDBPyConnection,
    data_source: str = DEFAULT_DATA_SOURCE,
    kategori_list: Optional[List[str]] = None,
    tahun_mulai: Optional[int] = None,
    tahun_selesai: Optional[int] = None,
    verified_purchase: Optional[bool] = None,
    sentimen_list: Optional[List[str]] = None,
) -> pl.DataFrame:
    """Membandingkan metrik ulasan pembeli terverifikasi vs non-terverifikasi."""
    where_sql, filter_params = _build_where_clause(
        kategori_list=kategori_list,
        tahun_mulai=tahun_mulai,
        tahun_selesai=tahun_selesai,
        verified_purchase=verified_purchase,
        sentimen_list=sentimen_list,
    )
    sql = f"""
        SELECT
            verified_purchase,
            COUNT(*) AS jumlah_ulasan,
            ROUND(AVG(rating), 2) AS rata_rating,
            ROUND(
                100.0 * SUM(
                    CASE WHEN sentimen = 'Positif' THEN 1 ELSE 0 END
                ) / NULLIF(COUNT(*), 0),
                2
            ) AS persen_positif,
            ROUND(AVG(panjang_ulasan), 1) AS rata_panjang_ulasan,
            ROUND(AVG(helpful_vote), 2) AS rata_helpful_vote
        FROM read_parquet(?)
        WHERE {where_sql}
        GROUP BY verified_purchase
        ORDER BY verified_purchase DESC
    """
    return _execute_to_polars(con, sql, [data_source, *filter_params])


def query_cuplikan_data(
    con: duckdb.DuckDBPyConnection,
    data_source: str = DEFAULT_DATA_SOURCE,
    kategori_list: Optional[List[str]] = None,
    tahun_mulai: Optional[int] = None,
    tahun_selesai: Optional[int] = None,
    verified_purchase: Optional[bool] = None,
    sentimen_list: Optional[List[str]] = None,
    limit: int = 500,
) -> pl.DataFrame:
    """Mengambil cuplikan baris data terbaru sesuai batas limit."""
    where_sql, filter_params = _build_where_clause(
        kategori_list=kategori_list,
        tahun_mulai=tahun_mulai,
        tahun_selesai=tahun_selesai,
        verified_purchase=verified_purchase,
        sentimen_list=sentimen_list,
    )
    sql = f"""
        SELECT
            kategori,
            tanggal,
            rating,
            sentimen,
            verified_purchase,
            panjang_ulasan,
            helpful_vote
        FROM read_parquet(?)
        WHERE {where_sql}
        ORDER BY tanggal DESC
        LIMIT ?
    """
    return _execute_to_polars(
        con,
        sql,
        [data_source, *filter_params, int(limit)],
    )


def hitung_moving_average_polars(
    df: pl.DataFrame,
    col_name: str = "jumlah_ulasan",
    window_size: int = 3,
) -> pl.DataFrame:
    """Menghitung rata-rata bergerak (moving average) menggunakan Polars."""
    nama_kolom = f"ma_{window_size}"
    if df.is_empty():
        return df.with_columns(
            pl.lit(None, dtype=pl.Float64).alias(nama_kolom)
        )

    return df.with_columns(
        pl.col(col_name)
        .cast(pl.Float64)
        .rolling_mean(window_size=window_size)
        .round(2)
        .alias(nama_kolom)
    )


def deteksi_anomali_iqr_polars(
    df: pl.DataFrame,
    col_name: str = "jumlah_ulasan",
    multiplier: float = 1.5,
) -> pl.DataFrame:
    """Mendeteksi data pencilan (outlier) dengan metode IQR di Polars."""
    if df.is_empty():
        return df.with_columns(
            pl.lit(False, dtype=pl.Boolean).alias("is_outlier")
        )

    q1 = df[col_name].quantile(0.25)
    q3 = df[col_name].quantile(0.75)
    if q1 is None or q3 is None:
        return df.with_columns(
            pl.lit(False, dtype=pl.Boolean).alias("is_outlier")
        )

    iqr = q3 - q1
    batas_bawah = q1 - (multiplier * iqr)
    batas_atas = q3 + (multiplier * iqr)

    return df.with_columns(
        (
            (pl.col(col_name) < batas_bawah)
            | (pl.col(col_name) > batas_atas)
        ).alias("is_outlier")
    )
