# 🧺 Laundry Bersih Kilat — Sistem PoS & Manajemen Inventori Terpadu

**Tagline:** *"Bersihnya Terjaga, Pelayanannya Cepat!"*  
**Tim Pengembang:** Anisa, Anistya, Elisa  
**Kontak Resmi:** laundrybersihkilat@gmail.com  

---

## 📋 Deskripsi Aplikasi
**Laundry Bersih Kilat** adalah aplikasi berbasis web yang dibangun menggunakan **Python Streamlit** dengan penyimpanan basis data lokal berformat **CSV** di dalam folder `data/`. Sistem ini menghubungkan tiga aktor utama dalam operasional bisnis laundry:
1. **Manajemen / Owner Laundry**: Memantau 6 KPI operasional dan HPP (COGS) secara *real-time*, analisis efisiensi biaya bahan, serta rekomendasi optimasi paket layanan.
2. **Pemasok Bahan (Supplier)**: Pengelolaan data supplier deterjen, parfum, pemutih, pelembut, kemasan, pemantauan *lead time*, serta peringatan stok kritis & FEFO/FIFO.
3. **Konsumen / Pelanggan & Kasir**: Transaksi kasir (*Point of Sale*) untuk layanan **Kiloan, Satuan, dan Express**, pencatatan diskon, cetak struk ringkas, serta pelacakan status cucian (*Antrian, Dicuci, Disetrika, Siap Diambil, Selesai*).

---

## 🗂️ Struktur Direktori Proyek
```text
bersihkilat_v0.1/
├── app.py                  # Aplikasi utama Streamlit (Dashboard Owner, PoS, Inventory, Supplier, Pelanggan)
├── requirements.txt        # Daftar pustaka Python yang dibutuhkan
├── .env                    # Konfigurasi token API Telegram Bot & identitas aplikasi
├── README.md               # Dokumentasi panduan instalasi dan penggunaan
├── PRD.pdf                 # Product Requirements Document (Dokumen Spesifikasi Produk)
├── assets/
│   ├── logo.jpeg           # Logo resmi Laundry Bersih Kilat
│   └── mockup_ui.jpeg      # Referensi desain antarmuka PoS Kasir
└── data/
    ├── supplier.csv        # Master data pemasok bahan baku
    ├── bahan_baku.csv      # Master data bahan baku dan harga per satuan
    ├── resep_bom.csv       # Bill of Materials (takaran pemakaian bahan per layanan)
    ├── stok.csv            # Data batch stok masuk, tanggal kadaluarsa, & waste
    └── transaksi.csv       # Riwayat transaksi PoS dan status pengerjaan cucian
```

---

## ⚙️ Cara Instalasi & Menjalankan Aplikasi

1. **Ekstrak arsip** `bersihkilat_v0.1.zip` dan masuk ke direktori proyek:
   ```bash
   cd bersihkilat_v0.1
   ```
2. **Buat dan aktifkan virtual environment (opsional namun disarankan):**
   ```bash
   python -m venv .venv
   # Windows:
   .venv\Scripts\activate
   # Linux/macOS/WSL:
   source .venv/bin/activate
   ```
3. **Instal seluruh dependensi:**
   ```bash
   pip install -r requirements.txt
   ```
4. **Konfigurasi file `.env` (jika ingin menghubungkan notifikasi Telegram Bot):**
   Isi `TELEGRAM_BOT_TOKEN` dan `TELEGRAM_CHAT_ID` pada file `.env`.
5. **Jalankan aplikasi Streamlit:**
   ```bash
   streamlit run app.py
   ```

---

## 🌟 Fitur Unggulan
- **Point of Sale (PoS) Kasir Interaktif**: Pemilihan kartu layanan visual (Cuci Satuan, Cuci + Setrika, Setrika Satuan, Cuci Selimut, Cuci Sprei, Cuci Jas, Kiloan Reguler, Express Kilat), keranjang belanja otomatis, perhitungan diskon, pemotongan stok otomatis berdasarkan resep BOM (FEFO/FIFO), serta pelacakan status cucian pelanggan.
- **Inventory FEFO & FIFO Cerdas**: Pengurutan otomatis batch bahan baku berdasarkan `tgl_kadaluarsa` (FEFO untuk bahan sensitif seperti parfum/pelembut/pemutih) dan `tgl_masuk` (FIFO). Dilengkapi indikator peringatan merah (`sisa_hari < 2` atau stok menipis) dan kuning (`sisa_hari < 5`).
- **Dashboard Owner Real-Time & 6 KPI**:
  1. **Bahan / COGS Cost %** (dengan peringatan otomatis jika > 35% atau sukses jika < 25%)
  2. **Waste / Reject %**
  3. **Stockout Frequency**
  4. **Inventory Turnover**
  5. **Lead Time Supplier**
  6. **Dead Stock & Slow-Moving / Near Expired**
