# Panduan Dataset — Tugas 2 (Data Product)

Folder ini digunakan untuk menempatkan dataset yang dipakai dalam dashboard analitik.

> **PENTING:** Jangan pernah melakukan `git commit` atau `git push` file dataset besar (>100MB) langsung ke repository GitHub! File data besar harus diabaikan melalui `.gitignore`.

---

> **Data teks:** boleh jika setiap baris memiliki kolom waktu dan kategori/wilayah. Hasil NLP disimpan sebagai kolom baru dalam Parquet (lihat README utama, bagian Jenis Data).

## Informasi Dataset Kelompok

- **Nama Dataset:** Amazon Reviews 2023 — Gabungan 3 Kategori (`All_Beauty`, `Handmade_Products`, `Appliances`)
- **Sumber Data:** Data mentah dari https://huggingface.co/datasets/McAuley-Lab/Amazon-Reviews-2023 dan file Parquet hasil olahan di https://huggingface.co/datasets/znlingga/amazon-reviews-2023-processed dengan jalur akses `hf://datasets/znlingga/amazon-reviews-2023-processed/amazon_reviews_processed.parquet`
- **Ukuran File Mentah:** 1.473,51 MB atau sekitar 1,44 GB untuk tiga file `.jsonl` mentah, terdiri dari `All_Beauty` 311,48 MB, `Handmade_Products` 275,64 MB, dan `Appliances` 886,39 MB; menyusut menjadi 12,48 MB setelah dibersihkan ke Parquet ZSTD
- **Jumlah Baris:** 3.494.295 baris mentah, terdiri dari `All_Beauty` 701.528 baris, `Handmade_Products` 664.162 baris, dan `Appliances` 2.128.605 baris; menjadi 3.456.984 baris bersih setelah menghapus 37.311 baris duplikat atau tidak valid dengan rentang tanggal 2000-10-23 sampai 2023-09-12
- **Format File:** Mentah `.jsonl`, olahan akhir `.parquet` dengan kompresi ZSTD

---

## Instruksi Pengunduhan & Penyiapan Data

Untuk mengunduh file Parquet hasil olahan secara langsung ke folder lokal `data/`, jalankan perintah berikut:

```bash
curl -L -o data/amazon_reviews_processed.parquet [https://huggingface.co/datasets/znlingga/amazon-reviews-2023-processed/resolve/main/amazon_reviews_processed.parquet](https://huggingface.co/datasets/znlingga/amazon-reviews-2023-processed/resolve/main/amazon_reviews_processed.parquet)
```

Untuk mengulang seluruh proses dari data mentah, jalankan `notebooks/pipeline_amazon_reviews.ipynb` di Google Colab. Pipeline tersebut mengunduh tiga kategori `.jsonl` dari McAuley-Lab, membersihkan duplikat dan nilai kosong dengan DuckDB tanpa memuat seluruh data ke RAM, lalu menjalankan klasifikasi sentimen offline berbasis TF-IDF dan Logistic Regression pada 160.000 data latih dan 40.000 data uji dengan hasil akurasi 0,8602, F1 Macro 0,7332, dan F1 Weighted 0,8751. Prediksi untuk seluruh 3.456.984 baris dijalankan per batch menggunakan Polars sebelum diunggah ke HuggingFace Datasets tanpa menyertakan `user_id` maupun teks ulasan mentah.

---

## Skema Struktur Kolom Data

| Nama Kolom | Tipe Data | Deskripsi Makna Bisnis |
|------------|:---------:|------------------------|
| `kategori` | Utf8 | Nama kategori produk Amazon: `All_Beauty`, `Handmade_Products`, atau `Appliances` |
| `tanggal` | Date | Tanggal ulasan hasil konversi dari `timestamp` milidetik, rentang 2000-10-23 sampai 2023-09-12 |
| `rating` | Int8 | Nilai penilaian pembeli pada skala 1 sampai 5 |
| `sentimen` | Utf8 | Label sentimen hasil klasifikasi NLP offline dari judul dan isi ulasan: `Positif`, `Netral`, atau `Negatif` |
| `verified_purchase` | Boolean | Penanda apakah ulasan berasal dari pembeli terverifikasi atau bukan |
| `panjang_ulasan` | Int32 | Jumlah karakter pada teks ulasan setelah dirapikan |
| `helpful_vote` | Int32 | Jumlah klik bermanfaat yang diterima ulasan dari pengguna lain |
