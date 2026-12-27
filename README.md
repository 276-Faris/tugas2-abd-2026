# Tugas 2: Data Product — Dashboard Analitik Interaktif

- **Nama Dataset yang Digunakan:** Amazon Reviews 2023 — 3 Kategori (`All_Beauty`, `Handmade_Products`, `Appliances`)
- **Sumber Data:** https://huggingface.co/datasets/McAuley-Lab/Amazon-Reviews-2023

## Anggota Kelompok dan Peran
| No | Nama | Peran | Wilayah Kerja Utama |
|:--:|------|-------|---------------------|
| 1 | Zaskia Nurismi Lingga | **Data Backend** | `src/`, `tests/`, `data/README.md`, dataset di HuggingFace Datasets |
| 2 | Fany Fauzah | **Aplikasi Frontend** | `app.py`, `pages/` (jika ada), `.streamlit/config.toml` |
| 3 | Faris Eka Iswanto | **Repo & Deploy Maintainer** | `.github/`, `Dockerfile`, `requirements.txt`, `README.md`, pengaturan repo dan Streamlit Community Cloud |


---

## Link Produk Data

- **Live Dashboard (Streamlit Community Cloud):** `https://amazon-rvw.streamlit.app/`
- **Dataset Olahan (HuggingFace Datasets):** `https://huggingface.co/datasets/znlingga/amazon-reviews-2023-processed`
- **Video Presentasi (3–4 Menit):** `https://drive.google.com/drive/folders/1h9rdrpGu3hRryXWRiJoY1uGEX4yS1AYf?usp=sharing`
*untuk frame video Fany Fauzah tidak menampilkan orangnya karena kamera yang bermasalah
---

## Prasyarat dan Menjalankan Dashboard Secara Lokal

### 1. Menjalankan Langsung dengan Python (Lokal)
```bash
pip install -r requirements.txt
streamlit run app.py
```
Akses dashboard di browser melalui: `http://localhost:8501`

### 2. Menjalankan di Lingkungan Docker (bukti reprodusibilitas)
```bash
docker build -t amazonrvw-dashboard .
docker run --rm -p 8501:8501 amazonrvw-dashboard
```

---

## Struktur Folder Repositori

```text
.
├── .github/
│   ├── scripts/
│   │   └── bangunkan_app.py     # Membuka dashboard agar tidak tidur (dipakai jaga_app_aktif.yml)
│   └── workflows/
│       ├── lint_check.yml       # CI GitHub Actions: compile, lint, test
│       └── jaga_app_aktif.yml   # Cron setiap 6 jam: jaga dashboard Streamlit tetap aktif
├── data/
│   └── README.md                # Petunjuk pengunduhan dataset besar
├── docs/
│   ├── architecture.md          # Dokumen Pitch & Arsitektur Data Product (Phase 1)
│   └── tutorial_deploy.md       # Tutorial deploy & CI/CD (Phase 3)
├── src/
│   └── queries.py               # Modul kueri DuckDB dan transformasi Polars
├── tests/
│   └── test_queries.py          # Test otomatis (pytest), dijalankan CI
├── app.py                       # Skrip utama aplikasi Streamlit
├── Dockerfile                   # Container untuk menjalankan lokal (bukan untuk deploy)
├── identitas.md                 # Nama, NIM, akun GitHub, dan peran anggota
├── requirements.txt             # Daftar pustaka Python (juga dipakai Streamlit Community Cloud)
└── README.md                    # Laporan utama proyek tim
```

---

## Insight Utama

Berdasarkan analisis terhadap **3.456.984 ulasan bersih** yang ada pada dashboard dapat diketahui beberapa insight, diantaranya:

1. **Perbedaan Rating Kepuasan Antar Kategori Produk:**
Dari grafik pada tab Kategori dan Sentimen, kategori **`Handmade_Products`** memiliki tingkat kepuasan tertinggi dengan rata-rata **★4,50** dan proporsi sentimen positif **81,84%**. Sebaliknya, **`All_Beauty`** mencatat rata-rata rating terendah sebesar **★ 3,96** dan sentimen negatif tertinggi **20,24%**, sedangkan kategori **`Appliances`** yang mendominasi volume data sebanyak **2.105.948 ulasan** berada di tengah dengan rata-rata **★ 4,22** dan **73,69%** setimen positif serta **16,70%** sentimen negatif. Hal ini menunjukkan produk kecantikan jauh lebih sensitif terhadap ketidakcocokan personal dibanding produk kerajinan tangan.

2. **Polarisasi Rating Ekstrem pada Bintang 5 dan Bintang 1**:
Distribusi rating membentuk pola *J-shaped* di mana **bintang 5 mendominasi sebesar 69,7%** dari seluruh ulasan, tetapi posisi kedua terbesar justru ditempati **bintang 1 sebesar 11,3%**, lebih tinggi daripada bintang 2, 3, maupun 4. Polarisasi rating paling tinggi terjadi pada kategori `All_Beauty` dengan **14,53%** bintang 1 & **59,98%** bintang 5, serta pada kategori `Appliances` dengan **11,74%** bintang 1 & **69,85%** bintang 5. Sedangkan kategori `Handmade_Products` hanya memiliki **6,25%** bintang 1 dan **79,33%** bintang 5. Artinya, pembeli cenderung baru terdorong menulis ulasan ketika sangat puas atau sangat kecewa.

3. **Pembeli Terverifikasi Memberi Rating Lebih Tinggi Dibanding Non-Terverifikasi:**
Sebesar **94,6% ulasan (3.271.862 ulasan)** berasal dari pembeli terverifikasi (`verified_purchase = True`) dengan rata-rata rating **★ 4,24**, lebih tinggi **0,36 poin** dibandingkan ulasan dari pembeli tidak terverifikasi (**5,36%** atau **185.122 ulasan**) yang rata-ratanya hanya **★ 3,88**. Hal ini menunjukkan bahwa ulasan dari pembeli non-verified pada dataset ini lebih banyak berisi kritik atau keluhan dibanding ulasan promosi berbintang tinggi, meski perbedaan ini tidak serta-merta membuktikan hubungan sebab-akibat.

4. **Puncak Volume Ulasan Saat Pandemi Diikuti Penurunan Rata-rata Rating:**
Volume ulasan melonjak pesat sejak 2013 hingga mencapai puncaknya pada **tahun 2021 sebanyak 584.830 ulasan**. Sebaliknya, rata-rata rating tahunan justru turun bertahap dari puncak sebesar **★ 4,36 pada 2019** menjadi **★ 4,24 pada 2020**, kemudian **★ 4,13 pada 2021**, dan **★ 4,06 pada 2022** yang mengindikasikan meningkatnya keluhan kualitas barang atau pengiriman saat lonjakan aktivitas belanja online.

5. **Lonjakan Anomali Bulanan (IQR) Terdeteksi pada Maret 2021:**
Melalui metode deteksi *Interquartile Range* (1,5 × IQR) terhadap jumlah ulasan bulanan sepanjang 2000–2023, terdeteksi 1 bulan anomali yaitu pada **Maret 2021** dengan **61.607 ulasan** dalam satu bulan (melampaui Januari 2021 sebesar **58.253 ulasan** dan Desember 2019 sebesar **56.675 ulasan**) yang menandakan tingginya aktivitas belanja kebutuhan rumah tangga dan perawatan diri di awal 2021.

6. **Efek Musiman Pasca-Liburan pada Bulan Januari:**
Akumulasi lintas tahun menunjukkan bulan **Januari** selalu menjadi bulan paling ramai dengan **351.352 ulasan (10,2% dari seluruh ulasan)**, disusul bulan **Desember** dengan total **321.187 ulasan** kemudian bulan **Maret** sebanyak **321.115 ulasan**. Sementara itu titik terendah berada di bulan **September** dengan total **255.296 ulasan**. Pola ini mencerminkan jeda waktu antara lonjakan belanja akhir tahun dan waktu pembeli menuliskan ulasan setelah produk diterima dan dicoba.

7. **Perbedaan Isi Komentar dengan Bintang yang Diberikan:** Berdasarkan grafik *Komposisi sentimen*, terdapat presentase rata-rata tiap sentimen: **73,6% ulasan positif**, **16,1% negatif**, dan **10,4% netral**. Persentase ulasan positif dari grafik ini lebih kecil dibandingkan presentase total rating bintang 4 dan 5 (73,6% vs 79,2%), karena banyak pembeli yang tetap memberi bintang tinggi walaupun memberi keluhan atau catatan kekurangan produk di dalam ulasannya.

---

## Etika Data dan UU PDP

### 1. Kandungan Data Pribadi dalam Dataset (Tinjauan UU No. 27 Tahun 2022)
Dataset sumber mentah (Amazon Reviews 2023 dari McAuley Lab) memang tidak memuat identitas langsung seperti nama lengkap, alamat rumah, nomor telepon, atau alamat email. Namun, versi mentah `.jsonl` menyimpan **`user_id`**, kode produk spesifik (`asin`), tautan foto ulasan (`images`), waktu transaksi hingga satuan milidetik (`timestamp`), serta teks bebas (`title` dan `text`).

Merujuk pada **UU No. 27 Tahun 2022 tentang Pelindungan Data Pribadi (UU PDP) Pasal 1 angka 1 dan Pasal 4**, informasi yang belum menunjuk nama seseorang secara langsung tetapi dapat mengidentifikasi individu jika dikombinasikan dengan informasi lain tetap termasuk dalam lingkup Data Pribadi. Pada ulasan e-commerce, terdapat dua celah privasi utama jika data mentah ditampilkan langsung:
- Pembeli bisa saja menuliskan informasi pribadi atau kondisi sensitif di dalam kolom ulasan (misalnya kondisi kulit/kesehatan pada kategori `All_Beauty`, kota tempat tinggal, atau anggota keluarga).
- Gabungan `user_id`, `asin`, dan `timestamp` dapat dicocokkan kembali dengan halaman publik Amazon untuk memetakan riwayat belanja dan kebiasaan konsumsi seseorang.

### 2. Risiko yang Dapat Muncul dari Dashboard
- **Re-identifikasi individu:** Menampilkan baris ulasan mentah lengkap dengan `user_id`, kode produk, dan isi teks di tabel publik dapat membuka identitas atau kebiasaan belanja akun tertentu.
- **Data belum mewakili semua pembeli & tebakan model belum sempurna:** Di toko online, tidak semua pembeli menulis ulasan. Umumnya hanya mereka yang merasa sangat puas atau sangat kecewa yang mau berkomentar. Selain itu, model pembaca sentimen masih sering kesulitan membedakan komentar yang nadanya datar atau **Netral**. Karena itu, angka ringkasan di dashboard sebaiknya dipakai untuk melihat gambaran tren, bukan dianggap mewakili suara seluruh pembeli atau dijadikan bukti sebab-akibat dalam mengambil keputusan bisnis.

### 3. Langkah Pelindungan yang Diterapkan
Untuk mematuhi prinsip **minimisasi data** dan **pembatasan tujuan** dalam UU PDP (Pasal 16), kami menerapkan *privacy by design* sejak tahap *pipeline* hingga tampilan aplikasi:
- **Penghapusan atribut identitas & teks mentah sebelum publikasi:** Pada tahap pemrosesan offline menggunakan `notebooks/pipeline_amazon_reviews.ipynb`, kolom `user_id`, `asin`, `parent_asin`, `images`, `title`, dan `text` dihapus sepenuhnya setelah fitur panjang karakter dan prediksi sentimen selesai dihitung. File Parquet publik di HuggingFace Datasets hanya menyimpan **7 kolom non-identitas**: `kategori`, `tanggal`, `rating`, `sentimen`, `verified_purchase`, `panjang_ulasan`, dan `helpful_vote`.
- **Generalisasi dimensi waktu:** Waktu ulasan dari `timestamp` disederhanakan menjadi tanggal harian (`DATE`) untuk mencegah pencocokan waktu presisi ke halaman sumber.
- **Penyajian data berbasis agregasi & pembatasan cuplikan:** Seluruh visualisasi dan tombol unduh CSV di dashboard hanya menampilkan **data agregat bulanan/tahunan/kategori**. Pada tab **Data**, tabel detail dibatasi maksimal 500 baris terbaru tanpa identitas pengguna, tanpa ID produk, dan tanpa teks ulasan, sehingga tidak ada individu yang dapat ditelusuri.
- **Pengamanan rahasia akses:** Token tulis HuggingFace (`HF_TOKEN`) dikelola melalui *secret manager* seperti Google Colab Secrets / GitHub Secrets dan dikecualikan lewat `.gitignore` sehingga tidak pernah tersimpan di dalam repositori.

---

## Pernyataan Penggunaan AI (AI Disclosure Statement)

Wajib diisi oleh seluruh kelompok:
- **Apakah menggunakan AI (ChatGPT / Claude / GitHub Copilot / LLM lain)?** Ya (digunakan oleh seluruh anggota tim sesuai rincian di bawah).
- **Jika Ya, sebutkan alat yang digunakan:** Rincian alat per anggota tercantum pada tabel berikut.
- **Komponen mana yang dibantu AI:**

| Anggota | Peran | Alat AI yang Digunakan | Komponen yang Dibantu |
| :--- | :--- | :--- | :--- |
| **Zaskia Nurismi Lingga** | Data Backend | Google Gemini | Bahan diskusi teknis, membantu mempelajari alur sistem serta kelengkapan tahapan pengerjaan agar tidak ada syarat yang terlewat, dan mencari referensi kode yang dibutuhkan (kueri DuckDB berparameter, *unit test* `pytest`, dan perapian dokumentasi). |
| **Fany Fauzah** | Aplikasi Frontend | Claude | Penulisan kode `app.py` (filter, visualisasi Plotly, *caching*, *insight*, dan tata letak) |
| **Faris Eka Iswanto** | Repo & Deploy Maintainer | Google Gemini | Troubleshoot merge conflict, membantu penulisan dan edit file `.dockerignore`, `requirements.txt` dan `Dockerfile`, dan pengembangan kalimat deskripsi bagian insight dan etika data pada README laporan. |

- **Komitmen Tim:** Seluruh anggota tim memahami sepenuhnya kode yang diserahkan dan bertanggung jawab penuh atas integritas serta fungsionalitas aplikasi saat evaluasi/presentasi.
