# Dokumen Arsitektur & Pitch Proposal Produk Data (Phase 1)

- **Mata Kuliah:** Analisis Big Data
- **Target Check-in:** Pertemuan 10
- **Nama Tim:** AmazonRvw
- **Topik / Judul Produk Data:** Dashboard Analitik Kepuasan dan Sentimen Ulasan Produk Amazon

---

## 1. Problem Statement & Sasaran Pengguna

### 1.1 Latar Belakang Masalah
Jumlah ulasan pembeli di platform e-commerce seperti Amazon mencapai jutaan baris dan terus bertambah setiap tahun. Volume data yang besar menyulitkan penjual maupun calon pembeli untuk memantau tren kepuasan pelanggan dari waktu ke waktu, membandingkan kualitas antar kategori produk, serta melihat lonjakan keluhan tanpa bantuan dashboard yang cepat dan interaktif.

### 1.2 Target Pengguna
Pengguna utama produk data ini adalah penjual atau pemilik toko online yang perlu memantau performa produk serta keluhan pembeli. Selain itu, dashboard juga ditujukan bagi calon pembeli dan analis e-commerce yang ingin melihat tingkat kepuasan pelanggan serta perbandingan ulasan pembeli terverifikasi dengan non-verifikasi.

### 1.3 Nilai Tambah & Wawasan Utama
Melalui dashboard ini, pengguna dapat memantau tren jumlah ulasan dan rata-rata rating antar tahun, mengidentifikasi kategori produk dengan rating tertinggi maupun terendah, melihat komposisi sentimen positif, netral, dan negatif, serta mendeteksi periode dengan lonjakan ulasan yang tidak biasa.

---

## 2. Sumber Dataset & Skala Data

| Parameter | Keterangan |
| :--- | :--- |
| **Nama Dataset** | Amazon Reviews 2023 gabungan 3 kategori: `All_Beauty`, `Handmade_Products`, `Appliances` |
| **Sumber Resmi** | https://huggingface.co/datasets/McAuley-Lab/Amazon-Reviews-2023 |
| **Format & Penyimpanan** | Data mentah berformat `.jsonl`, dibersihkan dan diolah secara offline ke `.parquet`, lalu diunggah ke HuggingFace Datasets agar dibaca aplikasi lewat jalur `hf://` |
| **Ukuran Data** | 1.473,51 MB atau sekitar 1,44 GB dengan total 3.494.295 baris. Rinciannya: `All_Beauty` 701.528 baris / 311,48 MB, `Handmade_Products` 664.162 baris / 275,64 MB, dan `Appliances` 2.128.605 baris / 886,39 MB |
| **Dimensi Waktu** | 23 Oktober 2000 hingga 12 September 2023, bersumber dari `timestamp` milidetik yang dikonversi menjadi tanggal harian |
| **Kolom Kunci** | Kolom mentah terdiri dari `rating`, `title`, `text`, `asin`, `parent_asin`, `user_id`, `timestamp`, `helpful_vote`, dan `verified_purchase`, sedangkan kolom `images` dibuang karena mayoritas kosong. Setelah olahan offline, file Parquet dashboard hanya menyimpan kolom analitik `kategori`, `tanggal`, `rating`, `sentimen`, `verified_purchase`, `panjang_ulasan`, dan `helpful_vote` tanpa menyertakan `user_id` maupun teks ulasan mentah untuk menjaga privasi dan efisiensi memori |

---

## 3. Diagram Arsitektur Sistem

```mermaid
flowchart TD
    A["Dataset Mentah Amazon Reviews 2023 - 3,49 Juta Baris JSONL"] --> B["Pipeline Offline: Pembersihan, Ekstraksi Fitur, dan Klasifikasi Sentimen"]
    B --> C["HuggingFace Datasets - File Parquet Olahan"]
    C -- "read_parquet hf://" --> D["DuckDB Query Engine"]
    D -- "Filter dan Agregasi Berparameter" --> E["Polars Transformasi Ringkas"]
    E --> F["Streamlit Caching - @st.cache_data"]
    F --> G["Kontrol Sidebar dan Kartu KPI"]
    G --> H["Visualisasi Interaktif Plotly"]
    H --> I["Streamlit Community Cloud Live App"]
```

---

## 4. Rencana Pemrosesan Data & Strategi Caching

### 4.1 Peran DuckDB
DuckDB membaca dan meringkas file `.parquet` langsung dari HuggingFace Datasets lewat protokol `hf://` tanpa memuat 3,49 juta baris sekaligus ke memori. Karena Parquet menyimpan data per kolom, DuckDB hanya menarik kolom yang dibutuhkan tiap grafik sambil menyaring baris sejak awal menggunakan kueri SQL berparameter `?`.

Operasi analitik utama yang dikerjakan DuckDB meliputi:
- Penyaringan data sesuai pilihan filter sidebar berdasarkan kategori, rentang tahun dari kolom `tanggal`, status `verified_purchase`, dan label `sentimen`.
- Perhitungan 4 metrik KPI sekaligus menjadi satu baris ringkasan, yaitu total ulasan, rata-rata rating, persentase `verified_purchase`, dan total `helpful_vote`.
- Agregasi grafik antar tab berupa jumlah ulasan dan rata-rata rating per bulan maupun per tahun, distribusi nilai rating 1 sampai 5, komposisi sentimen, serta perbandingan rata-rata rating pembeli terverifikasi dan non-verifikasi per kategori.
- Perhitungan statistik kuartil box plot menggunakan `QUANTILE_CONT` untuk nilai minimum, Q1, median, Q3, dan maksimum dari `panjang_ulasan` per kategori agar browser tidak perlu memuat jutaan titik mentah.
- Pembatasan cuplikan tabel detail memakai `LIMIT 500` langsung di kueri SQL.

### 4.2 Peran Polars & Analitik Lanjutan
Polars hanya menerima tabel hasil agregasi dari DuckDB yang ukurannya sudah kecil sehingga pemakaian RAM tetap rendah. Proses yang ditangani Polars mencakup:
- Menghitung rata-rata bergerak atau moving average untuk jumlah ulasan dan rata-rata rating bulanan agar pola tren lebih mudah dibaca.
- Mendeteksi anomali lonjakan ulasan bulanan menggunakan metode Interquartile Range untuk menandai periode yang menyimpang dari sebaran normal.
- Menghitung persentase komposisi sentimen per kategori untuk grafik stacked bar serta merapikan tabel ringkasan bulanan agar siap diunduh sebagai CSV.

Untuk memenuhi analitik lanjutan, klasifikasi sentimen pada teks ulasan dijalankan secara offline dengan pembagian data latih dan data uji serta evaluasi metrik seperti F1-score dan akurasi. Pemrosesan dilakukan bertahap agar hemat memori, lalu label `sentimen` hasilnya disimpan langsung ke Parquet sehingga dashboard tidak perlu menjalankan inferensi model saat runtime.

### 4.3 Strategi Optimasi Memori & Caching Streamlit
Lingkungan Streamlit Community Cloud memiliki batas memori sekitar 1 GB. Agar aplikasi tetap stabil saat melayani interaksi pengguna, diterapkan dua langkah utama:
- Membungkus fungsi kueri DuckDB dan olahan Polars dengan `@st.cache_data` lengkap dengan parameter `ttl` dan `max_entries`. Saat pengguna berpindah tab tanpa mengubah filter atau kembali ke kombinasi filter sebelumnya, hasil diambil dari cache tanpa kueri ulang, sementara `max_entries` mencegah tumpukan cache menghabiskan RAM.
- Tidak memuat dataset mentah ke memori Python ataupun menyimpannya di `st.session_state`. State sesi hanya menyimpan nilai filter pengguna, sedangkan data yang masuk ke memori aplikasi dibatasi pada hasil agregasi ringkas dan cuplikan maksimal 500 baris.

---

## 5. Rencana Tampilan Dashboard

Antarmuka dashboard dibangun menggunakan Streamlit dan Plotly dengan sumber data tunggal dari Parquet olahan di HuggingFace Datasets melalui modul `src/queries.py`.

1. **Header & Kartu KPI**
   Empat kartu metrik `st.metric` yang diperbarui mengikuti filter aktif:
   - Total Ulasan terfilter
   - Rata-rata Rating skala 1 sampai 5
   - Persentase Pembeli Asli berdasarkan `verified_purchase` bernilai benar
   - Total Klik Bermanfaat dari akumulasi `helpful_vote`

2. **Filter Interaktif di Sidebar**
   - Pilihan kategori produk: `All_Beauty`, `Handmade_Products`, dan `Appliances`
   - Slider rentang tahun dari 2000 hingga 2023
   - Status pembeli asli: semua, verified saja, atau non-verified saja
   - Pilihan label sentimen: positif, netral, dan negatif
   - Penanganan hasil kosong: bila kombinasi filter tidak menghasilkan baris data, dashboard menampilkan pesan informatif memakai `st.info` atau `st.warning` agar tidak memunculkan error.

3. **Panel Visualisasi Utama dan Narasi Insight**
   Tersedia 4 tab berisi 8 grafik Plotly dari 3 jenis visualisasi yaitu line chart, bar atau stacked bar chart, dan box plot, disertai minimal 5 narasi insight tertulis langsung di dashboard untuk menjelaskan grafik dan hasil model:
   - **Tab 1 — Tren Temporal:** grafik garis jumlah ulasan atau rata-rata rating bulanan lengkap dengan garis moving average dan range slider, ditambah bar chart jumlah ulasan per tahun menurut kategori.
   - **Tab 2 — Distribusi & Anomali:** bar chart distribusi rating 1 sampai 5, box plot sebaran panjang ulasan per kategori, dan grafik jumlah ulasan bulanan dengan penanda lonjakan anomali metode IQR.
   - **Tab 3 — Perbandingan Kategori & Sentimen:** stacked bar 100 persen komposisi sentimen per kategori, bar chart rata-rata rating per kategori, serta perbandingan rata-rata rating ulasan verified dan non-verified.
   - **Tab 4 — Tabel Data Detail:** cuplikan 500 baris hasil filter beserta tombol unduh tabel ringkasan bulanan dalam format CSV.

---

## 6. Pembagian Tugas & Tanggung Jawab Anggota Tim

Pembagian tugas disusun mengikuti tiga peran resmi pada `identitas.md` dan rubrik penilaian repositori:

| Anggota Tim | Peran | Wilayah Kerja Utama | Tanggung Jawab Utama |
| :--- | :--- | :--- | :--- |
| **Zaskia Nurismi Lingga** | Data Backend | `src/`, `tests/`, `scripts/`, `notebooks/`, `data/README.md`, HuggingFace Datasets | Pembersihan dataset offline ke Parquet, publikasi dataset di HuggingFace Datasets, klasifikasi sentimen dan evaluasi model, kueri DuckDB berparameter di `src/queries.py`, serta pengujian otomatis di `tests/` |
| **Faris Eka Iswanto** | Aplikasi Frontend | `app.py`, `pages/`, `.streamlit/config.toml` | Pengembangan UI Streamlit, filter sidebar dan penanganan data kosong, kartu KPI, visualisasi grafik Plotly, caching `@st.cache_data`, serta penyusunan narasi insight di dashboard |
| **Fany Fauzah** | Repo & Deploy Maintainer | `.github/`, `Dockerfile`, `requirements.txt`, `packages.txt`, `README.md` | Pengelolaan alur Git dan PR, CI GitHub Actions dan workflow keep-alive, `Dockerfile` untuk pengujian lokal, deployment ke Streamlit Community Cloud, laporan `README.md`, serta rilis `v1.0` |
