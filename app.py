import os
from datetime import datetime, date
import pandas as pd
import numpy as np
import plotly.express as px
import streamlit as st
from dotenv import load_dotenv

# Muat konfigurasi environment dari file .env (untuk API key Telegram Bot jika diperlukan)
load_dotenv()
APP_NAME = os.getenv("APP_NAME", "Laundry Bersih Kilat")
APP_EMAIL = os.getenv("APP_EMAIL", "laundrybersihkilat@gmail.com")
TELEGRAM_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")

# Konfigurasi halaman utama Streamlit
st.set_page_config(
    page_title="Laundry Bersih Kilat - PoS & Inventory",
    page_icon="🧺",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Lokasi folder database CSV dan aset gambar
DATA_DIR = "data"
LOGO_PATH = os.path.join("assets", "logo.jpeg")

# Gaya CSS kustom agar tampilan PoS & Dashboard menyerupai desain referensi biru cerah
st.markdown("""
<style>
    .header-banner {
        background: linear-gradient(135deg, #0D47A1 0%, #1976D2 60%, #42A5F5 100%);
        padding: 18px 24px;
        border-radius: 14px;
        color: white;
        margin-bottom: 18px;
        box-shadow: 0 4px 12px rgba(13, 71, 161, 0.18);
    }
    .header-banner h1 {
        margin: 0;
        font-size: 28px;
        font-weight: 800;
        color: #FFEB3B;
        text-shadow: 1px 1px 3px rgba(0,0,0,0.3);
    }
    .header-banner p {
        margin: 4px 0 0 0;
        font-size: 14px;
        color: #E3F2FD;
    }
    .section-box {
        background-color: #1565C0;
        color: white;
        padding: 8px 14px;
        border-radius: 8px;
        font-weight: 700;
        margin-bottom: 10px;
    }
    .grand-total-box {
        background-color: #0D47A1;
        color: #FFEB3B;
        padding: 14px 18px;
        border-radius: 10px;
        font-size: 22px;
        font-weight: 800;
        display: flex;
        justify-content: space-between;
        margin-top: 10px;
        margin-bottom: 12px;
    }
    .kpi-card {
        background-color: #F8FAFC;
        border-left: 5px solid #1976D2;
        padding: 12px 14px;
        border-radius: 10px;
        box-shadow: 0 2px 6px rgba(0,0,0,0.06);
        margin-bottom: 10px;
    }
    .kpi-title {
        font-size: 12px;
        color: #475569;
        font-weight: 600;
    }
    .kpi-value {
        font-size: 21px;
        color: #0F172A;
        font-weight: 800;
        margin: 4px 0;
    }
    .kpi-sub {
        font-size: 11px;
        color: #64748B;
    }
</style>
""", unsafe_allow_html=True)


# Fungsi bantu untuk memuat seluruh dataset CSV
def muat_semua_data():
    df_supplier = pd.read_csv(os.path.join(DATA_DIR, "supplier.csv"))
    df_bahan = pd.read_csv(os.path.join(DATA_DIR, "bahan_baku.csv"))
    df_resep = pd.read_csv(os.path.join(DATA_DIR, "resep_bom.csv"))
    df_stok = pd.read_csv(os.path.join(DATA_DIR, "stok.csv"))
    df_transaksi = pd.read_csv(os.path.join(DATA_DIR, "transaksi.csv"))
    return df_supplier, df_bahan, df_resep, df_stok, df_transaksi


# Fungsi simpan perubahan data ke file CSV
def simpan_csv(df, nama_file):
    df.to_csv(os.path.join(DATA_DIR, nama_file), index=False)


# Fungsi format angka ke mata uang Rupiah
def format_rp(nilai):
    return f"Rp{int(round(nilai)):,}".replace(",", ".")


# Fungsi menghitung HPP (COGS) per layanan berdasarkan resep_bom dan bahan_baku
def hitung_hpp_layanan(df_resep, df_bahan):
    # Gabungkan resep BOM dengan harga satuan bahan baku
    df_merge = pd.merge(
        df_resep,
        df_bahan[["id_bahan", "nama_bahan", "harga_per_satuan", "satuan"]],
        on="id_bahan",
        how="left"
    )
    # Hitung biaya bahan per baris resep
    df_merge["biaya_bahan"] = df_merge["jumlah_kebutuhan"] * df_merge["harga_per_satuan"]

    # Kelompokkan berdasarkan id_layanan untuk memperoleh HPP total per unit layanan
    df_hpp = df_merge.groupby(
        ["id_layanan", "nama_layanan", "kategori_layanan", "harga_jual", "satuan_layanan"],
        as_index=False
    ).agg(hpp_per_unit=("biaya_bahan", "sum"))

    # Hitung persentase HPP (Cost %) terhadap harga jual katalog
    df_hpp["cost_persen_katalog"] = (df_hpp["hpp_per_unit"] / df_hpp["harga_jual"]) * 100
    return df_hpp, df_merge


# Fungsi pemotongan stok otomatis menggunakan prioritas FEFO/FIFO saat transaksi PoS berhasil
def potong_stok_otomatis(keranjang, df_resep, df_bahan, df_stok):
    df_stok_baru = df_stok.copy()
    df_stok_baru["tgl_kadaluarsa_dt"] = pd.to_datetime(df_stok_baru["tgl_kadaluarsa"])
    df_stok_baru["tgl_masuk_dt"] = pd.to_datetime(df_stok_baru["tgl_masuk"])

    for item in keranjang:
        id_lyn = item["id_layanan"]
        qty_order = item["qty"]
        kebutuhan_bahan = df_resep[df_resep["id_layanan"] == id_lyn]

        for _, baris in kebutuhan_bahan.iterrows():
            id_bhn = baris["id_bahan"]
            total_butuh = baris["jumlah_kebutuhan"] * qty_order

            # Cek apakah bahan sensitif kadaluarsa (FEFO) atau reguler (FIFO)
            info_bhn = df_bahan[df_bahan["id_bahan"] == id_bhn].iloc[0]
            if info_bhn["sensitif_kadaluarsa"]:
                # Prioritas FEFO: urutkan berdasarkan tanggal kadaluarsa terdekat
                kandidat = df_stok_baru[
                    (df_stok_baru["id_bahan"] == id_bhn) & (df_stok_baru["jumlah_tersedia"] > 0)
                ].sort_values(by="tgl_kadaluarsa_dt", ascending=True)
            else:
                # Prioritas FIFO: urutkan berdasarkan tanggal masuk terlama
                kandidat = df_stok_baru[
                    (df_stok_baru["id_bahan"] == id_bhn) & (df_stok_baru["jumlah_tersedia"] > 0)
                ].sort_values(by="tgl_masuk_dt", ascending=True)

            sisa_kebutuhan = total_butuh
            for idx in kandidat.index:
                if sisa_kebutuhan <= 0:
                    break
                tersedia = df_stok_baru.at[idx, "jumlah_tersedia"]
                diambil = min(tersedia, sisa_kebutuhan)
                df_stok_baru.at[idx, "jumlah_tersedia"] = tersedia - diambil
                sisa_kebutuhan -= diambil

    df_stok_baru = df_stok_baru.drop(columns=["tgl_kadaluarsa_dt", "tgl_masuk_dt"])
    simpan_csv(df_stok_baru, "stok.csv")


# Muat data utama aplikasi
df_supplier, df_bahan, df_resep, df_stok, df_transaksi = muat_semua_data()

# ==================== SIDEBAR NAVIGASI ====================
with st.sidebar:
    if os.path.exists(LOGO_PATH):
        st.image(LOGO_PATH, use_container_width=True)
    st.markdown("### 🧺 Laundry Bersih Kilat")
    st.caption("Bersihnya Terjaga, Pelayanannya Cepat!")
    st.divider()

    # Pilihan menu utama di sidebar
    menu = st.radio(
        "Navigasi Sistem:",
        [
            "🛒 Kasir (Point of Sale)",
            "📊 Dashboard Owner (KPI & COGS)",
            "📦 Manajemen Inventory (FEFO/FIFO)",
            "🚚 Pemasok & Resep BOM",
            "👕 Cek Status Cucian Pelanggan"
        ]
    )

    st.divider()
    kasir_aktif = st.selectbox("Petugas Kasir Aktif:", ["Elisa", "Anisa", "Anistya"])
    st.info(f"📅 Tanggal: {date.today().strftime('%d %B %Y')}\n\n📧 {APP_EMAIL}")
    st.caption("Tim Pengembang: Anisa, Anistya, Elisa")


# ==================== HEADER BANNER ATAS ====================
st.markdown(f"""
<div class="header-banner">
    <h1>🧺 {APP_NAME}</h1>
    <p>Bersihnya Terjaga, Pelayanannya Cepat! &nbsp;|&nbsp; Kasir Aktif: <b>{kasir_aktif}</b> &nbsp;|&nbsp; Status Sistem: 🟢 Terhubung</p>
</div>
""", unsafe_allow_html=True)


# ==================== HALAMAN 1: POINT OF SALE (POS) ====================
if menu == "🛒 Kasir (Point of Sale)":
    # Inisialisasi keranjang belanja di session_state
    if "keranjang" not in st.session_state:
        st.session_state.keranjang = []

    # Daftar katalog layanan unik dari resep_bom.csv
    katalog_layanan = df_resep[
        ["id_layanan", "nama_layanan", "kategori_layanan", "harga_jual", "satuan_layanan"]
    ].drop_duplicates().reset_index(drop=True)

    # Ikon visual untuk tiap kartu layanan (mengacu pada mockup UI)
    ikon_map = {
        "Cuci Satuan": "👕",
        "Cuci + Setrika": "🧺",
        "Setrika Satuan": "♨️",
        "Cuci Selimut": "🛏️",
        "Cuci Sprei": "🛌",
        "Cuci Jas": "🧥",
        "Cuci Kiloan Reguler": "⚖️",
        "Express Kilat 3 Jam": "⚡"
    }

    kolom_kiri, kolom_kanan = st.columns([1.15, 1.15], gap="large")

    # --- KOLOM KIRI: PILIH LAYANAN & DATA PELANGGAN ---
    with kolom_kiri:
        st.markdown('<div class="section-box">Pilih Layanan (Kiloan / Satuan / Express)</div>', unsafe_allow_html=True)

        filter_kat = st.segmented_control(
            "Filter Kategori:",
            ["Semua", "Kiloan", "Satuan", "Express"],
            default="Semua"
        )
        if filter_kat and filter_kat != "Semua":
            katalog_tampil = katalog_layanan[katalog_layanan["kategori_layanan"] == filter_kat].reset_index(drop=True)
        else:
            katalog_tampil = katalog_layanan

        # Tampilkan grid tombol kartu layanan (3 kolom seperti acuan gambar)
        cols_grid = st.columns(3)
        for idx, row in katalog_tampil.iterrows():
            ikon = ikon_map.get(row["nama_layanan"], "🧼")
            label_tombol = f"{ikon} {row['nama_layanan']}\n{format_rp(row['harga_jual'])}/{row['satuan_layanan']}"
            with cols_grid[idx % 3]:
                if st.button(label_tombol, key=f"btn_lyn_{row['id_layanan']}", use_container_width=True):
                    # Cek apakah layanan sudah ada di keranjang
                    ditemukan = False
                    for item in st.session_state.keranjang:
                        if item["id_layanan"] == row["id_layanan"]:
                            item["qty"] += 1
                            item["subtotal"] = item["qty"] * item["harga_satuan"]
                            ditemukan = True
                            break
                    if not ditemukan:
                        st.session_state.keranjang.append({
                            "id_layanan": row["id_layanan"],
                            "nama_layanan": row["nama_layanan"],
                            "kategori": row["kategori_layanan"],
                            "satuan": row["satuan_layanan"],
                            "qty": 1,
                            "harga_satuan": int(row["harga_jual"]),
                            "subtotal": int(row["harga_jual"])
                        })
                    st.rerun()

        st.markdown("<br>", unsafe_allow_html=True)
        st.markdown('<div class="section-box">Data Pelanggan & Status Cucian</div>', unsafe_allow_html=True)
        nama_pelanggan = st.text_input("👤 Nama Pelanggan", placeholder="Contoh: Budi Santoso")
        no_hp = st.text_input("📞 No. HP (Opsional)", placeholder="Contoh: 081234567890")
        status_awal = st.selectbox(
            "📌 Status Awal Cucian",
            ["Antrian", "Dicuci", "Disetrika", "Siap Diambil", "Selesai"],
            index=0
        )

    # --- KOLOM KANAN: DAFTAR TRANSAKSI & PEMBAYARAN ---
    with kolom_kanan:
        st.markdown('<div class="section-box">Daftar Transaksi</div>', unsafe_allow_html=True)

        if len(st.session_state.keranjang) == 0:
            st.info("Belum ada layanan dipilih. Klik kartu layanan di sebelah kiri untuk menambahkan ke daftar transaksi.")
            total_belanja = 0
        else:
            # Tampilkan tabel keranjang belanja dengan opsi ubah qty
            df_cart = pd.DataFrame(st.session_state.keranjang)
            df_cart.insert(0, "No", range(1, len(df_cart) + 1))

            edited_cart = st.data_editor(
                df_cart[["No", "nama_layanan", "qty", "harga_satuan", "subtotal"]],
                column_config={
                    "No": st.column_config.NumberColumn("No", disabled=True, width="small"),
                    "nama_layanan": st.column_config.TextColumn("Layanan", disabled=True),
                    "qty": st.column_config.NumberColumn("Qty (kg/pcs)", min_value=1, max_value=100, step=1),
                    "harga_satuan": st.column_config.NumberColumn("Harga", format="Rp%d", disabled=True),
                    "subtotal": st.column_config.NumberColumn("Subtotal", format="Rp%d", disabled=True),
                },
                hide_index=True,
                use_container_width=True,
                key="editor_keranjang"
            )

            # Sinkronisasi perubahan qty jika kasir mengedit angka di tabel
            for i in range(len(st.session_state.keranjang)):
                qty_baru = int(edited_cart.loc[i, "qty"])
                st.session_state.keranjang[i]["qty"] = qty_baru
                st.session_state.keranjang[i]["subtotal"] = qty_baru * st.session_state.keranjang[i]["harga_satuan"]

            total_belanja = sum(item["subtotal"] for item in st.session_state.keranjang)

        # Perhitungan Diskon & Grand Total
        col_tot1, col_tot2 = st.columns([1.2, 1])
        with col_tot1:
            st.write("**Total Belanja**")
            diskon_persen = st.number_input("Diskon (%)", min_value=0, max_value=100, value=0, step=5)
        with col_tot2:
            nominal_diskon = int(total_belanja * (diskon_persen / 100))
            grand_total = total_belanja - nominal_diskon
            st.write(f"### {format_rp(total_belanja)}")
            st.write(f"Potongan Diskon: **-{format_rp(nominal_diskon)}**")

        st.markdown(f"""
        <div class="grand-total-box">
            <span>Grand Total</span>
            <span>{format_rp(grand_total)}</span>
        </div>
        """, unsafe_allow_html=True)

        # 3 Tombol Aksi Bawah (Cetak Struk, Bayar, Reset) sesuai mockup UI
        btn1, btn2, btn3 = st.columns(3)

        with btn1:
            if st.button("🖨️ Cetak Struk", use_container_width=True):
                if len(st.session_state.keranjang) == 0:
                    st.warning("Keranjang masih kosong!")
                else:
                    struk_teks = f"""
========================================
        {APP_NAME.upper()}
  Bersihnya Terjaga, Pelayanannya Cepat!
========================================
Tanggal   : {datetime.now().strftime('%Y-%m-%d %H:%M')}
Kasir     : {kasir_aktif}
Pelanggan : {nama_pelanggan if nama_pelanggan else 'Pelanggan Umum'}
No. HP    : {no_hp if no_hp else '-'}
----------------------------------------
"""
                    for it in st.session_state.keranjang:
                        struk_teks += f"{it['nama_layanan']} ({it['qty']} {it['satuan']}) : {format_rp(it['subtotal'])}\n"
                    struk_teks += f"""----------------------------------------
Total Belanja : {format_rp(total_belanja)}
Diskon ({diskon_persen}%)   : -{format_rp(nominal_diskon)}
GRAND TOTAL   : {format_rp(grand_total)}
Status Cucian : {status_awal}
========================================
   Terima kasih telah mencuci di sini!
"""
                    st.code(struk_teks, language="text")

        with btn2:
            if st.button("💵 Bayar & Simpan", type="primary", use_container_width=True):
                if len(st.session_state.keranjang) == 0:
                    st.error("Pilih minimal 1 layanan terlebih dahulu!")
                else:
                    pelanggan_final = nama_pelanggan.strip() if nama_pelanggan.strip() else "Pelanggan Umum"
                    tgl_skrg = datetime.now().strftime("%Y-%m-%d")
                    jam_skrg = datetime.now().strftime("%H:%M")

                    baris_baru = []
                    nomor_urut = len(df_transaksi) + 1
                    for it in st.session_state.keranjang:
                        bayar_item = int(it["subtotal"] * (1 - diskon_persen / 100))
                        baris_baru.append({
                            "id_transaksi": f"TRX-{datetime.now().strftime('%Y%m%d')}-{nomor_urut:03d}",
                            "tanggal": tgl_skrg,
                            "waktu": jam_skrg,
                            "pelanggan": pelanggan_final,
                            "no_hp": no_hp if no_hp else "-",
                            "id_layanan": it["id_layanan"],
                            "nama_layanan": it["nama_layanan"],
                            "qty": it["qty"],
                            "harga_satuan": it["harga_satuan"],
                            "diskon_persen": diskon_persen,
                            "total_bayar": bayar_item,
                            "status_cucian": status_awal,
                            "kasir": kasir_aktif
                        })
                        nomor_urut += 1

                    # Simpan ke transaksi.csv dan potong stok bahan baku sesuai BOM
                    df_trx_update = pd.concat([df_transaksi, pd.DataFrame(baris_baru)], ignore_index=True)
                    simpan_csv(df_trx_update, "transaksi.csv")
                    potong_stok_otomatis(st.session_state.keranjang, df_resep, df_bahan, df_stok)

                    st.session_state.keranjang = []
                    st.success("✅ Transaksi berhasil disimpan & stok bahan baku otomatis terpotong (FEFO/FIFO)!")
                    st.rerun()

        with btn3:
            if st.button("🔄 Reset", use_container_width=True):
                st.session_state.keranjang = []
                st.rerun()

    # Tabel Riwayat Transaksi Terbaru & Update Status Cucian di bagian bawah PoS
    st.divider()
    st.subheader("📋 Daftar Transaksi & Pembaruan Status Cucian")
    df_trx_tampil = df_transaksi.sort_values(by=["tanggal", "waktu"], ascending=False).reset_index(drop=True)
    st.dataframe(df_trx_tampil, use_container_width=True, hide_index=True)


# ==================== HALAMAN 2: DASHBOARD OWNER (6 KPI & COGS) ====================
elif menu == "📊 Dashboard Owner (KPI & COGS)":
    st.subheader("📊 Dashboard Owner Real-Time — Analisis HPP (COGS) & 6 KPI Operasional")

    # Pengaturan batas ambang Cost % oleh Owner
    with st.expander("⚙️ Pengaturan Batas Ambang (Threshold) Cost %", expanded=False):
        col_th1, col_th2 = st.columns(2)
        with col_th1:
            batas_ideal = st.slider("Batas Ideal Cost % (Hijau / Aman)", 10, 30, 25)
        with col_th2:
            batas_atas = st.slider("Batas Atas Cost % (Merah / Peringatan)", 25, 60, 35)

    # Langkah 11a: Hitung HPP (COGS) per layanan/paket laundry
    df_hpp, df_resep_detail = hitung_hpp_layanan(df_resep, df_bahan)

    # Langkah 11b: Merge HPP dengan transaksi.csv untuk menghitung Total HPP & Total Penjualan
    df_trx_hpp = pd.merge(
        df_transaksi,
        df_hpp[["id_layanan", "hpp_per_unit"]],
        on="id_layanan",
        how="left"
    )
    df_trx_hpp["total_hpp_trx"] = df_trx_hpp["qty"] * df_trx_hpp["hpp_per_unit"]

    total_penjualan = df_trx_hpp["total_bayar"].sum()
    total_hpp = df_trx_hpp["total_hpp_trx"].sum()
    cogs_cost_persen = (total_hpp / total_penjualan * 100) if total_penjualan > 0 else 0

    # Hitung 5 KPI lainnya dari data stok, bahan_baku, dan supplier
    df_stok_kpi = pd.merge(df_stok, df_bahan[["id_bahan", "nama_bahan", "harga_per_satuan", "stok_minimum"]], on="id_bahan", how="left")
    df_stok_kpi["tgl_kadaluarsa_dt"] = pd.to_datetime(df_stok_kpi["tgl_kadaluarsa"])
    df_stok_kpi["sisa_hari"] = (df_stok_kpi["tgl_kadaluarsa_dt"] - pd.Timestamp(date.today())).dt.days

    # KPI 2: Waste / Reject %
    total_awal = df_stok_kpi["jumlah_awal"].sum()
    total_waste = df_stok_kpi["jumlah_waste"].sum()
    waste_persen = (total_waste / total_awal * 100) if total_awal > 0 else 0

    # KPI 3: Stockout Frequency (jumlah bahan baku yang total stok tersedianya <= stok_minimum)
    stok_per_bahan = df_stok_kpi.groupby(["id_bahan", "nama_bahan", "stok_minimum"], as_index=False)["jumlah_tersedia"].sum()
    jumlah_stockout = len(stok_per_bahan[stok_per_bahan["jumlah_tersedia"] <= stok_per_bahan["stok_minimum"]])

    # KPI 4: Inventory Turnover (Total HPP / Rata-rata Nilai Persediaan)
    nilai_persediaan = (df_stok_kpi["jumlah_tersedia"] * df_stok_kpi["harga_per_satuan"]).sum()
    inv_turnover = (total_hpp / nilai_persediaan) if nilai_persediaan > 0 else 0

    # KPI 5: Lead Time Supplier (rata-rata waktu kirim pemasok dalam hari)
    avg_lead_time = df_supplier["lead_time_hari"].mean()

    # KPI 6: Dead Stock & Slow-Moving / Near Expired (sisa_hari < 15 hari atau batch slow moving)
    near_expired_count = len(df_stok_kpi[df_stok_kpi["sisa_hari"] < 15])

    # Langkah 11d: Peringatan otomatis berdasarkan ambang batas Cost %
    if cogs_cost_persen > batas_atas:
        st.error(f"🚨 Biaya Bahan Tinggi! ({cogs_cost_persen:.2f}% > {batas_atas}%) — Cek harga supplier atau evaluasi takaran pemakaian!")
    elif cogs_cost_persen < batas_ideal:
        st.success(f"✅ Efisiensi Biaya Bahan Sangat Baik! ({cogs_cost_persen:.2f}% < {batas_ideal}%) — Margin keuntungan terjaga optimal.")
    else:
        st.warning(f"⚠️ Biaya Bahan dalam Batas Wajar ({cogs_cost_persen:.2f}%). Tetap pantau takaran parfum dan deterjen.")

    # Langkah 11c: Tampilkan 6 KPI Cards dalam 2 baris x 3 kolom
    r1c1, r1c2, r1c3 = st.columns(3)
    with r1c1:
        st.markdown(f"""
        <div class="kpi-card" style="border-left-color:#1565C0;">
            <div class="kpi-title">1. Bahan / COGS Cost %</div>
            <div class="kpi-value">{cogs_cost_persen:.2f}%</div>
            <div class="kpi-sub">Total HPP {format_rp(total_hpp)} / Omzet {format_rp(total_penjualan)}</div>
        </div>
        """, unsafe_allow_html=True)

    with r1c2:
        st.markdown(f"""
        <div class="kpi-card" style="border-left-color:#E53935;">
            <div class="kpi-title">2. Waste / Reject %</div>
            <div class="kpi-value">{waste_persen:.2f}%</div>
            <div class="kpi-sub">Total Bahan Terbuang/Rusak: {int(total_waste):,} unit</div>
        </div>
        """, unsafe_allow_html=True)

    with r1c3:
        st.markdown(f"""
        <div class="kpi-card" style="border-left-color:#FB8C00;">
            <div class="kpi-title">3. Stockout / Kritis Frequency</div>
            <div class="kpi-value">{jumlah_stockout} Item</div>
            <div class="kpi-sub">Bahan di bawah batas stok minimum</div>
        </div>
        """, unsafe_allow_html=True)

    r2c1, r2c2, r2c3 = st.columns(3)
    with r2c1:
        st.markdown(f"""
        <div class="kpi-card" style="border-left-color:#2E7D32;">
            <div class="kpi-title">4. Inventory Turnover</div>
            <div class="kpi-value">{inv_turnover:.2f}x</div>
            <div class="kpi-sub">Nilai Stok Gudang Saat Ini: {format_rp(nilai_persediaan)}</div>
        </div>
        """, unsafe_allow_html=True)

    with r2c2:
        st.markdown(f"""
        <div class="kpi-card" style="border-left-color:#00838F;">
            <div class="kpi-title">5. Rata-Rata Lead Time Supplier</div>
            <div class="kpi-value">{avg_lead_time:.1f} Hari</div>
            <div class="kpi-sub">Dari {len(df_supplier)} pemasok aktif terdaftar</div>
        </div>
        """, unsafe_allow_html=True)

    with r2c3:
        st.markdown(f"""
        <div class="kpi-card" style="border-left-color:#6A1B9A;">
            <div class="kpi-title">6. Dead Stock & Near Expired</div>
            <div class="kpi-value">{near_expired_count} Batch</div>
            <div class="kpi-sub">Batch kadaluarsa &lt; 15 hari / slow-moving</div>
        </div>
        """, unsafe_allow_html=True)

    st.divider()

    # Langkah 11e: Visualisasi Grafik (Bar Chart Cost % per Layanan & Line Chart Trend Cost % 7 Hari)
    g_col1, g_col2 = st.columns(2)

    with g_col1:
        st.markdown("#### 📊 Cost % per Layanan / Paket Laundry")
        fig_bar = px.bar(
            df_hpp.sort_values(by="cost_persen_katalog", ascending=False),
            x="nama_layanan",
            y="cost_persen_katalog",
            color="cost_persen_katalog",
            color_continuous_scale=["#2E7D32", "#FBC02D", "#D32F2F"],
            labels={"nama_layanan": "Paket Layanan", "cost_persen_katalog": "Cost % (HPP/Harga)"},
            text_auto=".1f"
        )
        fig_bar.add_hline(y=batas_atas, line_dash="dash", line_color="red", annotation_text=f"Batas Atas ({batas_atas}%)")
        fig_bar.update_layout(height=380, showlegend=False)
        st.plotly_chart(fig_bar, use_container_width=True)

    with g_col2:
        st.markdown("#### 📈 Tren Cost % Harian (7 Hari Terakhir)")
        df_harian = df_trx_hpp.groupby("tanggal", as_index=False).agg(
            pendapatan_harian=("total_bayar", "sum"),
            hpp_harian=("total_hpp_trx", "sum")
        ).sort_values(by="tanggal").tail(7)
        df_harian["cost_persen_harian"] = (df_harian["hpp_harian"] / df_harian["pendapatan_harian"]) * 100

        fig_line = px.line(
            df_harian,
            x="tanggal",
            y="cost_persen_harian",
            markers=True,
            labels={"tanggal": "Tanggal", "cost_persen_harian": "Cost % Harian"}
        )
        fig_line.add_hline(y=batas_atas, line_dash="dash", line_color="red", annotation_text="Batas Atas")
        fig_line.add_hline(y=batas_ideal, line_dash="dot", line_color="green", annotation_text="Batas Ideal")
        fig_line.update_traces(line_color="#1565C0", line_width=3, marker_size=9)
        fig_line.update_layout(height=380)
        st.plotly_chart(fig_line, use_container_width=True)

    # Langkah 11f: Tabel Rekomendasi Layanan dengan Cost % Tertinggi & Saran Aksi
    st.markdown("#### 💡 Tabel Rekomendasi Optimasi Layanan (Cost % Tertinggi)")
    df_rekom = df_hpp.sort_values(by="cost_persen_katalog", ascending=False).copy()

    def buat_saran(row):
        if row["cost_persen_katalog"] > batas_atas:
            return "🚨 KRITIS: Evaluasi takaran parfum/deterjen atau naikkan harga jual paket."
        elif row["cost_persen_katalog"] >= batas_ideal:
            return "⚠️ PANTAU: Negosiasi harga grosir ke supplier agar margin lebih tebal."
        else:
            return "✅ OPTIMAL: Pertahankan resep BOM dan jadikan paket promo unggulan."

    df_rekom["Saran Aksi Manajemen"] = df_rekom.apply(buat_saran, axis=1)
    df_rekom_tampil = df_rekom[["id_layanan", "nama_layanan", "kategori_layanan", "harga_jual", "hpp_per_unit", "cost_persen_katalog", "Saran Aksi Manajemen"]].copy()
    df_rekom_tampil.columns = ["ID", "Nama Layanan", "Kategori", "Harga Jual (Rp)", "HPP/Unit (Rp)", "Cost (%)", "Saran Aksi Manajemen"]
    df_rekom_tampil["Cost (%)"] = df_rekom_tampil["Cost (%)"].round(2)

    st.dataframe(df_rekom_tampil, use_container_width=True, hide_index=True)


# ==================== HALAMAN 3: MANAJEMEN INVENTORY (FEFO & FIFO) ====================
elif menu == "📦 Manajemen Inventory (FEFO/FIFO)":
    st.subheader("📦 Manajemen Stok Bahan Baku — Prioritas FEFO & FIFO")
    st.caption("Bahan sensitif (Parfum, Pelembut, Pemutih) otomatis diurutkan menggunakan **FEFO (First Expired, First Out)** berdasarkan tanggal kadaluarsa terdekat. Bahan non-sensitif menggunakan **FIFO (First In, First Out)**.")

    # Gabungkan stok.csv dengan master bahan_baku.csv
    df_inv = pd.merge(
        df_stok,
        df_bahan[["id_bahan", "nama_bahan", "kategori", "satuan", "stok_minimum", "sensitif_kadaluarsa"]],
        on="id_bahan",
        how="left"
    )

    hari_ini = pd.Timestamp(date.today())
    df_inv["tgl_kadaluarsa_dt"] = pd.to_datetime(df_inv["tgl_kadaluarsa"])
    df_inv["tgl_masuk_dt"] = pd.to_datetime(df_inv["tgl_masuk"])
    df_inv["sisa_hari"] = (df_inv["tgl_kadaluarsa_dt"] - hari_ini).dt.days

    # Hitung total stok tersedia per bahan untuk mengecek kondisi stok kritis
    total_per_bahan = df_inv.groupby("id_bahan")["jumlah_tersedia"].transform("sum")
    df_inv["stok_kritis"] = total_per_bahan <= df_inv["stok_minimum"]

    # Urutkan prioritas pemakaian: bahan sensitif berdasarkan tgl_kadaluarsa ascending, lainnya tgl_masuk ascending
    df_inv["kunci_urut_tgl"] = np.where(
        df_inv["sensitif_kadaluarsa"],
        df_inv["tgl_kadaluarsa_dt"],
        df_inv["tgl_masuk_dt"]
    )
    df_inv = df_inv.sort_values(by=["sisa_hari", "kunci_urut_tgl"], ascending=[True, True]).reset_index(drop=True)

    # Tampilkan notifikasi st.error merah jika ada batch dengan sisa_hari < 2 atau stok kritis
    batch_merah = df_inv[(df_inv["sisa_hari"] < 2) | (df_inv["stok_kritis"])]
    batch_kuning = df_inv[(df_inv["sisa_hari"] >= 2) & (df_inv["sisa_hari"] < 5) & (~df_inv["stok_kritis"])]

    if not batch_merah.empty:
        daftar_merah = ", ".join(batch_merah["nama_bahan"].unique())
        st.error(f"🚨 HARUS DIPAKAI / DI-RESTOCK SEGERA! Bahan kritis (< 2 hari kadaluarsa atau stok menipis): **{daftar_merah}**")

    if not batch_kuning.empty:
        daftar_kuning = ", ".join(batch_kuning["nama_bahan"].unique())
        st.warning(f"⚠️ PERHATIAN (< 5 Hari Kadaluarsa): Prioritaskan pemakaian batch untuk **{daftar_kuning}**.")

    # Tentukan label status warna untuk tiap baris
    def tentukan_status(row):
        if row["sisa_hari"] < 2 or row["stok_kritis"]:
            return "🔴 MERAH - HARUS DIPAKAI / DI-RESTOCK SEGERA"
        elif row["sisa_hari"] < 5:
            return "🟡 KUNING - PRIORITAS PAKAI (< 5 HARI)"
        else:
            return "🟢 HIJAU - AMAN"

    df_inv["Status Prioritas"] = df_inv.apply(tentukan_status, axis=1)

    # Fungsi pewarnaan baris tabel (merah jika sisa_hari < 2 atau stok kritis, kuning jika < 5 hari)
    def warnai_baris(row):
        if row["sisa_hari"] < 2 or row["stok_kritis"]:
            return ["background-color: #FFCDD2; color: #B71C1C; font-weight: bold;"] * len(row)
        elif row["sisa_hari"] < 5:
            return ["background-color: #FFF9C4; color: #F57F17; font-weight: bold;"] * len(row)
        return [""] * len(row)

    kolom_tampil = [
        "id_batch", "nama_bahan", "kategori", "metode_prioritas",
        "tgl_masuk", "tgl_kadaluarsa", "sisa_hari",
        "jumlah_tersedia", "satuan", "stok_kritis", "Status Prioritas"
    ]
    st.dataframe(
        df_inv[kolom_tampil].style.apply(warnai_baris, axis=1),
        use_container_width=True,
        hide_index=True
    )

    # Form Tambah Batch Stok Masuk / Restock dari Supplier
    st.divider()
    with st.expander("➕ Input Batch Stok Masuk Baru (Restock dari Supplier)"):
        with st.form("form_tambah_stok"):
            c1, c2, c3 = st.columns(3)
            with c1:
                pilih_bhn = st.selectbox(
                    "Pilih Bahan Baku",
                    df_bahan["id_bahan"] + " - " + df_bahan["nama_bahan"]
                )
                id_bhn_pilih = pilih_bhn.split(" - ")[0]
            with c2:
                tgl_masuk_baru = st.date_input("Tanggal Masuk", value=date.today())
                tgl_exp_baru = st.date_input("Tanggal Kadaluarsa", value=date.today())
            with c3:
                qty_masuk = st.number_input("Jumlah Masuk (ml / pcs)", min_value=1, value=1000)
                metode_pilih = st.selectbox("Metode Prioritas", ["FEFO", "FIFO"])

            if st.form_submit_button("Simpan Batch Stok Baru"):
                id_batch_baru = f"BCH-{len(df_stok) + 1:03d}"
                baris_stok = pd.DataFrame([{
                    "id_batch": id_batch_baru,
                    "id_bahan": id_bhn_pilih,
                    "tgl_masuk": tgl_masuk_baru.strftime("%Y-%m-%d"),
                    "tgl_kadaluarsa": tgl_exp_baru.strftime("%Y-%m-%d"),
                    "jumlah_awal": qty_masuk,
                    "jumlah_tersedia": qty_masuk,
                    "jumlah_waste": 0,
                    "metode_prioritas": metode_pilih
                }])
                df_stok_gabung = pd.concat([df_stok, baris_stok], ignore_index=True)
                simpan_csv(df_stok_gabung, "stok.csv")
                st.success(f"✅ Batch {id_batch_baru} berhasil ditambahkan ke gudang!")
                st.rerun()


# ==================== HALAMAN 4: PEMASOK & RESEP BOM ====================
elif menu == "🚚 Pemasok & Resep BOM":
    st.subheader("🚚 Manajemen Pemasok (Supplier) & Resep Takaran Bahan (BOM)")

    tab1, tab2, tab3 = st.tabs(["🏢 Daftar Supplier", "🧪 Master Bahan Baku", "📐 Resep BOM per Layanan"])

    with tab1:
        st.dataframe(df_supplier, use_container_width=True, hide_index=True)
        with st.form("form_supplier"):
            st.markdown("**Tambah Supplier Baru**")
            sc1, sc2, sc3 = st.columns(3)
            with sc1:
                nama_sup = st.text_input("Nama Supplier")
                kat_sup = st.selectbox("Kategori", ["Deterjen & Pemutih", "Parfum & Pelembut", "Kemasan & Label"])
            with sc2:
                kontak_sup = st.text_input("No. Telepon / WA")
                email_sup = st.text_input("Email Supplier")
            with sc3:
                lead_sup = st.number_input("Lead Time Pengiriman (Hari)", min_value=1, max_value=30, value=2)
                rating_sup = st.slider("Rating Performa", 1.0, 5.0, 4.5, 0.1)

            if st.form_submit_button("Simpan Data Supplier"):
                if nama_sup.strip():
                    id_sup_baru = f"SUP-{len(df_supplier) + 1:03d}"
                    df_sup_baru = pd.concat([df_supplier, pd.DataFrame([{
                        "id_supplier": id_sup_baru,
                        "nama_supplier": nama_sup,
                        "kategori": kat_sup,
                        "kontak": kontak_sup,
                        "email": email_sup,
                        "lead_time_hari": lead_sup,
                        "rating": rating_sup
                    }])], ignore_index=True)
                    simpan_csv(df_sup_baru, "supplier.csv")
                    st.success("✅ Supplier baru berhasil disimpan!")
                    st.rerun()

    with tab2:
        st.dataframe(df_bahan, use_container_width=True, hide_index=True)

    with tab3:
        _, df_resep_lengkap = hitung_hpp_layanan(df_resep, df_bahan)
        st.dataframe(
            df_resep_lengkap[["id_resep", "nama_layanan", "kategori_layanan", "nama_bahan", "jumlah_kebutuhan", "satuan", "harga_per_satuan", "biaya_bahan"]],
            use_container_width=True,
            hide_index=True
        )


# ==================== HALAMAN 5: PORTAL PELANGGAN (CEK STATUS CUCIAN) ====================
elif menu == "👕 Cek Status Cucian Pelanggan":
    st.subheader("👕 Portal Pelanggan — Lacak Status Cucian Anda")
    st.write("Masukkan **Nama Pelanggan**, **Nomor HP**, atau **ID Transaksi** untuk melihat progres pengerjaan cucian Anda secara real-time.")

    kata_kunci = st.text_input("🔍 Cari Transaksi / Nama / No. HP:", placeholder="Contoh: Budi Santoso atau TRX-20261215")

    if kata_kunci.strip():
        hasil = df_transaksi[
            df_transaksi["pelanggan"].str.contains(kata_kunci, case=False, na=False) |
            df_transaksi["no_hp"].astype(str).str.contains(kata_kunci, case=False, na=False) |
            df_transaksi["id_transaksi"].str.contains(kata_kunci, case=False, na=False)
        ]
    else:
        hasil = df_transaksi.tail(10)

    if hasil.empty:
        st.warning("Data cucian tidak ditemukan. Periksa kembali penulisan nama atau nomor transaksi.")
    else:
        st.dataframe(
            hasil[["id_transaksi", "tanggal", "waktu", "pelanggan", "nama_layanan", "qty", "total_bayar", "status_cucian"]],
            use_container_width=True,
            hide_index=True
        )

        # Fitur update status cepat untuk petugas laundry
        st.divider()
        st.markdown("#### 🔄 Perbarui Status Pengerjaan Cucian (Petugas)")
        col_u1, col_u2, col_u3 = st.columns([1.5, 1.5, 1])
        with col_u1:
            id_trx_pilih = st.selectbox("Pilih ID Transaksi:", hasil["id_transaksi"].tolist())
        with col_u2:
            status_baru = st.selectbox("Ubah Status Menjadi:", ["Antrian", "Dicuci", "Disetrika", "Siap Diambil", "Selesai"])
        with col_u3:
            st.markdown("<br>", unsafe_allow_html=True)
            if st.button("Update Status", use_container_width=True):
                df_transaksi.loc[df_transaksi["id_transaksi"] == id_trx_pilih, "status_cucian"] = status_baru
                simpan_csv(df_transaksi, "transaksi.csv")
                st.success(f"✅ Status {id_trx_pilih} diperbarui menjadi **{status_baru}**!")
                st.rerun()
