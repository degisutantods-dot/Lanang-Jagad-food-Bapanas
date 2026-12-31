import streamlit as st
import sqlite3
import json
import os
from datetime import date, datetime, timedelta
from pathlib import Path

APP_DIR = Path(__file__).parent
DB_PATH = APP_DIR / "lanang_jagad_food.db"
UPLOAD_DIR = APP_DIR / "uploads"
ASSET_DIR = APP_DIR / "product_photos"
UPLOAD_DIR.mkdir(exist_ok=True)
ASSET_DIR.mkdir(exist_ok=True)

st.set_page_config(page_title="Lanang Jagad Food", page_icon="🍱", layout="wide")

DEFAULT_PRODUCTS = [
    ("Roti Cokelat", "Bakery & Pastry", 8000, "Roti lembut isi cokelat", 20),
    ("Donat Gula", "Donat", 7000, "Donat tabur gula", 20),
    ("Brownies", "Kue", 12000, "Brownies potong", 15),
    ("Risoles Mayo", "Gorengan & Snack", 8000, "Risoles mayo", 20),
    ("Nasi Ayam", "Makanan", 18000, "Nasi dengan lauk ayam", 15),
    ("Es Teh", "Minuman", 5000, "Minuman teh dingin", 30),
]

def connect():
    con = sqlite3.connect(DB_PATH, check_same_thread=False)
    con.row_factory = sqlite3.Row
    return con

def init_db():
    con = connect()
    con.execute("""CREATE TABLE IF NOT EXISTS products(
        id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT UNIQUE, category TEXT,
        price INTEGER, cost_price INTEGER DEFAULT 0, description TEXT, stock INTEGER, active INTEGER DEFAULT 1, image_path TEXT DEFAULT '', partner_address TEXT DEFAULT '')""")
    con.execute("""CREATE TABLE IF NOT EXISTS orders(
        id INTEGER PRIMARY KEY AUTOINCREMENT, created_at TEXT, buyer TEXT, unit TEXT,
        phone TEXT, delivery_date TEXT, delivery_slot TEXT, items TEXT,
        total INTEGER, payment_note TEXT, proof_name TEXT, status TEXT DEFAULT 'Menunggu verifikasi',
        company TEXT DEFAULT '', company_address TEXT DEFAULT '', payment_method TEXT DEFAULT '')""")
    # Migrasi aman untuk database prototipe yang sudah ada.
    columns = [r[1] for r in con.execute("PRAGMA table_info(products)").fetchall()]
    if "image_path" not in columns:
        con.execute("ALTER TABLE products ADD COLUMN image_path TEXT DEFAULT ''")
    if "cost_price" not in columns:
        con.execute("ALTER TABLE products ADD COLUMN cost_price INTEGER DEFAULT 0")
    if "partner_address" not in columns:
        con.execute("ALTER TABLE products ADD COLUMN partner_address TEXT DEFAULT ''")
    order_columns = [r[1] for r in con.execute("PRAGMA table_info(orders)").fetchall()]
    for col, definition in [
        ("company", "TEXT DEFAULT ''"),
        ("company_address", "TEXT DEFAULT ''"),
        ("payment_method", "TEXT DEFAULT ''"),
    ]:
        if col not in order_columns:
            con.execute(f"ALTER TABLE orders ADD COLUMN {col} {definition}")
    count = con.execute("SELECT COUNT(*) FROM products").fetchone()[0]
    if count == 0:
        con.executemany("INSERT INTO products(name,category,price,description,stock) VALUES(?,?,?,?,?)", DEFAULT_PRODUCTS)
    # Pasang foto contoh otomatis pada enam produk awal jika belum memiliki foto.
    photo_map = {
        "Roti Cokelat": "roti_cokelat.jpg", "Donat Gula": "donat_gula.jpg",
        "Brownies": "brownies.jpg", "Risoles Mayo": "risoles_mayo.jpg",
        "Nasi Ayam": "nasi_ayam.jpg", "Es Teh": "es_teh.jpg"
    }
    for product_name, filename in photo_map.items():
        photo = ASSET_DIR / filename
        if photo.exists():
            con.execute("UPDATE products SET image_path=? WHERE name=? AND (image_path IS NULL OR image_path='')", (str(photo), product_name))
    con.commit()
    con.close()

def rupiah(n):
    return "Rp" + f"{int(n):,}".replace(",", ".")

def selling_price(cost_price):
    # Harga jual otomatis: harga modal + komisi 30%.
    return int(round(int(cost_price or 0) * 1.30))

def next_workday(d):
    x = d + timedelta(days=1)
    while x.weekday() >= 5:
        x += timedelta(days=1)
    return x

def workdays_from(today, count=20):
    out, d = [], today
    while len(out) < count:
        d += timedelta(days=1)
        if d.weekday() < 5:
            out.append(d)
    return out

init_db()
if "cart" not in st.session_state:
    st.session_state.cart = {}

def get_products(active_only=True):
    con = connect()
    q = "SELECT * FROM products" + (" WHERE active=1" if active_only else "") + " ORDER BY category,name"
    rows = con.execute(q).fetchall()
    con.close()
    return rows

def save_upload(uploaded, filename):
    if uploaded is None:
        return ""
    path = UPLOAD_DIR / filename
    path.write_bytes(uploaded.getbuffer())
    return str(path)

st.markdown("""
<style>
.block-container {padding-top: 1.6rem; max-width: 1150px;}
.brand {font-size: 2.2rem; font-weight: 800; letter-spacing: .5px;}
.tagline {color: #777; margin-top: -10px;}
div[data-testid="stMetric"] {
    background: #fff8ef !important;
    border: 1px solid #eadfce;
    padding: 16px 14px;
    border-radius: 12px;
}
div[data-testid="stMetric"] label,
div[data-testid="stMetric"] label p,
div[data-testid="stMetric"] [data-testid="stMetricLabel"] {
    color: #514536 !important;
    opacity: 1 !important;
    font-weight: 650 !important;
}
div[data-testid="stMetric"] [data-testid="stMetricValue"],
div[data-testid="stMetric"] [data-testid="stMetricValue"] div {
    color: #211b16 !important;
    opacity: 1 !important;
    font-weight: 800 !important;
}
div[data-testid="stMetric"] [data-testid="stMetricDelta"] {color: #514536 !important;}
</style>
""", unsafe_allow_html=True)

with st.sidebar:
    st.markdown("## 🍱 Lanang Jagad Food")
    st.caption("Pesan Hari Ini, Nikmati Esok Hari")
    page = st.radio("Menu", ["Beranda & Menu", "Keranjang & Checkout", "Pesanan Saya", "Admin"])
    st.divider()
    st.caption("Layanan pemesanan makanan untuk karyawan berbagai perusahaan di wilayah Jakarta.")

if page == "Beranda & Menu":
    st.markdown('<div class="brand">🍱 LANANG JAGAD FOOD</div><div class="tagline">Food marketplace untuk karyawan perusahaan di Jakarta</div>', unsafe_allow_html=True)
    st.info("Pilih produk, masukkan ke keranjang, tentukan jadwal pengantaran, lalu bayar dengan metode yang ditampilkan saat checkout.")
    products = get_products()
    cats = ["Semua"] + sorted(set(p["category"] for p in products))
    category = st.selectbox("Kategori", cats)
    search = st.text_input("Cari makanan atau minuman", placeholder="Contoh: roti, nasi, donat...")
    filtered = [p for p in products if (category == "Semua" or p["category"] == category) and search.lower() in p["name"].lower()]
    if not filtered:
        st.warning("Produk tidak ditemukan.")
    cols = st.columns(3)
    for i, p in enumerate(filtered):
        with cols[i % 3]:
            with st.container(border=True):
                if p["image_path"] and Path(p["image_path"]).exists():
                    st.image(p["image_path"], use_container_width=True)
                else:
                    st.image("https://placehold.co/640x420/f5eee5/7a5b43?text=Foto+Produk", use_container_width=True)
                st.subheader(p["name"])
                st.caption(p["category"])
                st.write(p["description"] or "")
                st.markdown(f"### {rupiah(p['price'])}")
                st.caption(f"Stok tersedia: {p['stock']}")
                qty = st.number_input("Jumlah", min_value=1, max_value=max(1, int(p["stock"])), value=1, key=f"qty_{p['id']}", disabled=p["stock"] <= 0)
                if st.button("＋ Tambah ke keranjang", key=f"add_{p['id']}", disabled=p["stock"] <= 0, use_container_width=True):
                    st.session_state.cart[p["id"]] = st.session_state.cart.get(p["id"], 0) + int(qty)
                    st.success(f"{p['name']} ditambahkan.")
    st.caption("Foto contoh dapat diganti admin dengan foto produk asli melalui menu Admin → Kelola Produk.")

elif page == "Keranjang & Checkout":
    st.title("🛒 Keranjang & Checkout")
    products = {p["id"]: p for p in get_products()}
    cart = st.session_state.cart
    if not cart:
        st.info("Keranjang masih kosong. Silakan pilih produk dari menu.")
    else:
        subtotal = 0
        distinct_products = 0
        item_notes = {}
        for pid in list(cart):
            p = products.get(pid)
            if not p:
                del cart[pid]
                continue
            c1, c2, c3, c4 = st.columns([3,1,2,1])
            c1.write(p["name"])
            new_qty = c2.number_input("Qty", min_value=0, max_value=max(0, int(p["stock"])), value=min(cart[pid], int(p["stock"])), key=f"cart_{pid}")
            cart[pid] = int(new_qty)
            line = p["price"] * cart[pid]
            c3.write(rupiah(line))
            if c4.button("Hapus", key=f"del_{pid}"):
                cart[pid] = 0
            if cart[pid] > 0:
                distinct_products += 1
                subtotal += line
                item_notes[pid] = st.text_input(
                    f"Catatan untuk {p['name']}", key=f"note_{pid}",
                    placeholder="Contoh: tanpa sambal, saus dipisah, dll."
                )
        if distinct_products == 0:
            st.warning("Keranjang kosong. Silakan atur jumlah produk.")
        else:
            # Ongkir minimal Rp10.000; tambahan Rp1.000 untuk setiap jenis produk berbeda setelah jenis pertama.
            shipping = 10000 + max(0, distinct_products - 1) * 1000
            total = subtotal + shipping
            st.markdown(f"**Subtotal produk:** {rupiah(subtotal)}")
            st.markdown(f"**Ongkos kirim:** {rupiah(shipping)}")
            st.markdown(f"## Total pembayaran: {rupiah(total)}")
            st.divider()
            st.subheader("Jadwal dan pembayaran")
            dates = [date.today()] + workdays_from(date.today())
            delivery = st.selectbox(
                "Tanggal pengantaran", dates,
                format_func=lambda d: d.strftime("%A, %d-%m-%Y"),
                key="checkout_delivery_date"
            )
            slot = st.selectbox(
                "Jam pengantaran",
                ["09.00–10.00", "10.00–11.00", "11.00–12.00"],
                key="checkout_delivery_slot"
            )

            # Metode pembayaran langsung berubah saat tanggal pengantaran dipilih.
            if delivery == date.today():
                payment_method = "Transfer Bank BCA"
                st.markdown("### Pembayaran transfer Bank BCA")
                st.info("Pengiriman hari yang sama dibayar melalui transfer Bank BCA.")
                st.markdown("**Bank:** BCA  \\\\n**Nomor rekening:** 5050314041  \\\\n**Atas nama:** Degi Sutanto")
            else:
                payment_method = "QRIS"
                st.markdown("### Pembayaran melalui QRIS")
                con = connect()
                con.execute("CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY,value TEXT)")
                setting = con.execute(
                    "SELECT value FROM settings WHERE key='qris_path'"
                ).fetchone()
                con.close()
                qris_path = setting["value"] if setting else ""
                if qris_path and Path(qris_path).is_file():
                    st.image(
                        qris_path,
                        caption=f"Scan QRIS dan bayar sesuai total {rupiah(total)}.",
                        width=300
                    )
                else:
                    st.error(
                        "Gambar QRIS belum tersedia. Admin harus masuk ke menu "
                        "Admin → Pengaturan QRIS, mengunggah gambar QRIS, lalu menekan Simpan QRIS."
                    )

            st.subheader("Data pemesan")
            with st.form("checkout_form"):
                buyer = st.text_input("Nama pemesan *")
                company = st.text_input("Nama perusahaan *")
                company_address = st.text_area("Alamat perusahaan *")
                unit = st.text_input("Nomor lantai / divisi / nama ruang (opsional)")
                phone = st.text_input("Nomor HP (opsional)")
                st.caption("Unggah bukti pembayaran. Pesanan diproses setelah admin memverifikasi pembayaran.")
                proof = st.file_uploader("Bukti pembayaran (JPG/PNG/PDF)", type=["jpg","jpeg","png","pdf"])
                submitted = st.form_submit_button("Kirim Pesanan", type="primary", use_container_width=True)
            if submitted:
                if not buyer.strip() or not company.strip() or not company_address.strip():
                    st.error("Nama pemesan, nama perusahaan, dan alamat perusahaan wajib diisi.")
                elif total <= 0:
                    st.error("Keranjang kosong.")
                elif proof is None:
                    st.error("Unggah bukti pembayaran terlebih dahulu.")
                else:
                    proof_name = f"proof_{datetime.now().strftime('%Y%m%d%H%M%S')}_{Path(proof.name).name.replace(' ','_')}"
                    proof_path = save_upload(proof, proof_name)
                    items = []
                    for pid, qty in cart.items():
                        if qty > 0 and pid in products:
                            p = products[pid]
                            items.append({
                                "id": pid, "name": p["name"], "qty": qty,
                                "price": p["price"], "cost_price": p["cost_price"],
                                "note": item_notes.get(pid, "")
                            })
                    con = connect()
                    con.execute("""INSERT INTO orders(
                        created_at,buyer,unit,phone,delivery_date,delivery_slot,items,total,proof_name,
                        company,company_address,payment_method
                    ) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)""",
                    (datetime.now().isoformat(timespec="seconds"), buyer.strip(), unit.strip(), phone.strip(),
                     delivery.isoformat(), slot, json.dumps(items, ensure_ascii=False), total, proof_path,
                     company.strip(), company_address.strip(), payment_method))
                    order_id = con.execute("SELECT last_insert_rowid()").fetchone()[0]
                    con.commit()
                    con.close()
                    st.session_state.cart = {}
                    st.success(f"Pesanan #{order_id} berhasil dikirim dan menunggu verifikasi admin.")
                    st.info("Simpan nomor pesanan Anda untuk mengecek status.")
                    st.stop()

elif page == "Pesanan Saya":
    st.title("📦 Pesanan Saya")
    order_id = st.number_input("Masukkan nomor pesanan", min_value=1, step=1)
    if st.button("Cek Status"):
        con = connect()
        row = con.execute("SELECT * FROM orders WHERE id=?", (int(order_id),)).fetchone()
        con.close()
        if row:
            st.success(f"Status: {row['status']}")
            st.write(f"Nama: {row['buyer']} · Perusahaan: {row['company']} · Unit: {row['unit']}")
            st.write(f"Alamat perusahaan: {row['company_address']}")
            st.write(f"Metode pembayaran: {row['payment_method']}")
            st.write(f"Pengantaran: {row['delivery_date']} · {row['delivery_slot']}")
            st.write(f"Total: {rupiah(row['total'])}")
            for item in json.loads(row["items"]):
                st.write(f"- {item['name']} × {item['qty']}")
        else:
            st.error("Nomor pesanan tidak ditemukan.")

elif page == "Admin":
    st.title("🔐 Dashboard Admin")
    st.warning("Mode prototipe: ganti kata sandi admin sebelum aplikasi dipakai sungguhan.")
    password = st.text_input("Kata sandi admin", type="password")
    if password != st.secrets.get("ADMIN_PASSWORD", "ljf-admin-ganti"):
        st.info("Masukkan kata sandi admin untuk membuka dashboard. Kata sandi awal prototipe: ljf-admin-ganti")
    else:
        tabs = st.tabs(["Ringkasan & Pesanan", "Kelola Produk", "Pengaturan QRIS"])
        with tabs[0]:
            con = connect()
            orders = con.execute("SELECT * FROM orders ORDER BY id DESC").fetchall()
            con.close()
            # Ringkasan keuangan: hanya pesanan yang telah diverifikasi/diproses/dikirim/selesai.
            counted_statuses = {"Terverifikasi", "Sedang disiapkan", "Dalam pengantaran", "Selesai"}
            month_options = sorted({o["created_at"][:7] for o in orders if o["created_at"]}, reverse=True)
            current_month = date.today().strftime("%Y-%m")
            if current_month not in month_options:
                month_options.insert(0, current_month)

            st.subheader("Laporan keuangan")
            selected_month = st.selectbox(
                "Periode laporan",
                month_options,
                index=0,
                format_func=lambda x: datetime.strptime(x, "%Y-%m").strftime("%B %Y")
            )
            month_orders = [
                o for o in orders
                if o["created_at"] and o["created_at"][:7] == selected_month
                and o["status"] in counted_statuses
            ]

            def order_cost(order):
                try:
                    items = json.loads(order["items"] or "[]")
                except (TypeError, json.JSONDecodeError):
                    items = []
                return sum(
                    int(item.get("cost_price", 0) or 0) * int(item.get("qty", 0) or 0)
                    for item in items
                )

            monthly_revenue = sum(int(o["total"] or 0) for o in month_orders)
            monthly_cogs = sum(order_cost(o) for o in month_orders)
            gross_profit = monthly_revenue - monthly_cogs

            today_key = date.today().isoformat()
            today_orders = [
                o for o in month_orders
                if o["created_at"] and o["created_at"][:10] == today_key
            ]
            daily_revenue = sum(int(o["total"] or 0) for o in today_orders)
            daily_cogs = sum(order_cost(o) for o in today_orders)

            m1, m2 = st.columns(2)
            m1.metric("Omzet hari ini", rupiah(daily_revenue))
            m2.metric("Pesanan hari ini", len(today_orders))
            a, b, c, d = st.columns(4)
            a.metric("Omzet bulanan", rupiah(monthly_revenue))
            b.metric("HPP terjual", rupiah(monthly_cogs))
            c.metric("Keuntungan kotor", rupiah(gross_profit))
            d.metric("Pesanan dihitung", len(month_orders))
            st.caption(
                "Hanya pesanan berstatus Terverifikasi, Sedang disiapkan, Dalam pengantaran, "
                "dan Selesai yang dihitung. Keuntungan kotor = omzet − HPP produk. "
                "Belum dikurangi biaya operasional. Pesanan menunggu verifikasi atau ditolak tidak dihitung."
            )
            waiting_count = sum(o["status"] == "Menunggu verifikasi" for o in orders)
            st.metric("Menunggu verifikasi", waiting_count)

            # Rincian penjualan per produk berdasarkan snapshot harga saat checkout.
            product_summary = {}
            for order in month_orders:
                try:
                    items = json.loads(order["items"] or "[]")
                except (TypeError, json.JSONDecodeError):
                    items = []
                for item in items:
                    name = item.get("name", "Produk")
                    qty = int(item.get("qty", 0) or 0)
                    price = int(item.get("price", 0) or 0)
                    cost = int(item.get("cost_price", 0) or 0)
                    row = product_summary.setdefault(name, {"qty": 0, "revenue": 0, "cogs": 0})
                    row["qty"] += qty
                    row["revenue"] += price * qty
                    row["cogs"] += cost * qty

            if product_summary:
                st.subheader("Rincian penjualan per produk")
                st.dataframe(
                    [
                        {
                            "Produk": name,
                            "Terjual": values["qty"],
                            "Omzet": rupiah(values["revenue"]),
                            "HPP": rupiah(values["cogs"]),
                            "Keuntungan kotor": rupiah(values["revenue"] - values["cogs"]),
                        }
                        for name, values in sorted(product_summary.items())
                    ],
                    use_container_width=True,
                    hide_index=True,
                )
            else:
                st.info("Belum ada pesanan terverifikasi pada periode ini.")

            for o in orders:
                with st.expander(f"Pesanan #{o['id']} — {o['buyer']} — {o['delivery_date']} — {rupiah(o['total'])}"):
                    st.write(f"Perusahaan: {o['company']} | Unit: {o['unit']} | HP: {o['phone']}")
                    st.write(f"Alamat: {o['company_address']}")
                    st.write(f"Slot: {o['delivery_slot']} | Metode: {o['payment_method']} | Status: {o['status']}")
                    for item in json.loads(o["items"]):
                        st.write(f"- {item['name']} × {item['qty']} @ {rupiah(item['price'])}")
                        if item.get("note"):
                            st.caption(f"Catatan: {item['note']}")
                    if o["proof_name"] and Path(o["proof_name"]).exists() and Path(o["proof_name"]).suffix.lower() != ".pdf":
                        st.image(o["proof_name"], width=260)
                    elif o["proof_name"]:
                        st.write(f"Bukti pembayaran tersimpan: {Path(o['proof_name']).name}")
                    new_status = st.selectbox("Ubah status", ["Menunggu verifikasi","Terverifikasi","Sedang disiapkan","Dalam pengantaran","Selesai","Ditolak"], index=["Menunggu verifikasi","Terverifikasi","Sedang disiapkan","Dalam pengantaran","Selesai","Ditolak"].index(o["status"]) if o["status"] in ["Menunggu verifikasi","Terverifikasi","Sedang disiapkan","Dalam pengantaran","Selesai","Ditolak"] else 0, key=f"status_{o['id']}")
                    if st.button("Simpan status", key=f"save_{o['id']}"):
                        con = connect()
                        con.execute("UPDATE orders SET status=? WHERE id=?", (new_status, o["id"]))
                        con.commit()
                        con.close()
                        st.success("Status diperbarui. Muat ulang halaman untuk melihat perubahan.")
        with tabs[1]:
            st.subheader("Tambah produk")
            with st.form("add_product"):
                name = st.text_input("Nama produk")
                category = st.selectbox("Kategori", ["Bakery & Pastry","Roti","Kue","Donat","Makanan","Minuman","Gorengan & Snack","Lainnya"])
                cost_price = st.number_input("Harga modal / HPP per produk (Rp)", min_value=0, step=500, help="Harga jual otomatis dihitung dari harga modal + komisi 30%.")
                price = selling_price(cost_price)
                st.info(f"Harga jual otomatis (modal + 30%): {rupiah(price)}")
                desc = st.text_input("Deskripsi")
                partner_address = st.text_area("Alamat mitra / lokasi pengambilan produk", help="Alamat ini hanya untuk kebutuhan admin dan tidak ditampilkan kepada pembeli.")
                stock = st.number_input("Stok", min_value=0, step=1)
                active = st.checkbox("Aktif", value=True)
                product_photo = st.file_uploader("Foto produk (opsional)", type=["png","jpg","jpeg"], key="new_product_photo")
                add = st.form_submit_button("Tambah produk")
            if add:
                if not name.strip():
                    st.error("Nama produk wajib diisi.")
                else:
                    con = connect()
                    try:
                        photo_path = ""
                        if product_photo is not None:
                            safe_name = f"product_{datetime.now().strftime('%Y%m%d%H%M%S%f')}_{Path(product_photo.name).name}"
                            photo_path = save_upload(product_photo, safe_name)
                        con.execute("INSERT INTO products(name,category,price,cost_price,description,stock,active,image_path,partner_address) VALUES(?,?,?,?,?,?,?,?,?)",
                                    (name.strip(), category, int(price), int(cost_price), desc, int(stock), int(active), photo_path, partner_address.strip()))
                        con.commit()
                        st.success("Produk ditambahkan.")
                    except sqlite3.IntegrityError:
                        st.error("Nama produk sudah ada.")
                    con.close()
            st.subheader("Daftar produk")
            for p in get_products(active_only=False):
                with st.expander(f"{p['name']} — Jual {rupiah(p['price'])} | Modal {rupiah(p['cost_price'])}"):
                    st.caption(f"Margin kotor per unit saat ini: {rupiah(int(p['price']) - int(p['cost_price']))}")
                    if p["image_path"] and Path(p["image_path"]).exists():
                        st.image(p["image_path"], width=220)
                    with st.form(f"edit_{p['id']}"):
                        en = st.text_input("Nama", p["name"])
                        ec = st.text_input("Kategori", p["category"])
                        ecp = st.number_input("Harga modal / HPP per produk (Rp)", min_value=0, value=int(p["cost_price"] or 0), step=500)
                        ep = selling_price(ecp)
                        st.caption(f"Harga jual otomatis (modal + 30%): {rupiah(ep)}")
                        ed = st.text_input("Deskripsi", p["description"] or "")
                        epa = st.text_area("Alamat mitra / lokasi pengambilan produk", p["partner_address"] or "", help="Alamat ini hanya untuk kebutuhan admin dan tidak ditampilkan kepada pembeli.")
                        es = st.number_input("Stok", min_value=0, value=int(p["stock"]), step=1)
                        ea = st.checkbox("Produk aktif", value=bool(p["active"]))
                        replacement_photo = st.file_uploader("Ganti foto produk (kosongkan jika tidak diganti)", type=["png","jpg","jpeg"], key=f"replace_photo_{p['id']}")
                        save = st.form_submit_button("Simpan perubahan")
                    if save:
                        con = connect()
                        image_path = p["image_path"] or ""
                        if replacement_photo is not None:
                            safe_name = f"product_{p['id']}_{datetime.now().strftime('%Y%m%d%H%M%S%f')}_{Path(replacement_photo.name).name}"
                            image_path = save_upload(replacement_photo, safe_name)
                        con.execute("UPDATE products SET name=?,category=?,price=?,cost_price=?,description=?,stock=?,active=?,image_path=?,partner_address=? WHERE id=?",
                                    (en,ec,int(ep),int(ecp),ed,int(es),int(ea),image_path,epa.strip(),p["id"]))
                        con.commit()
                        con.close()
                        st.success("Produk diperbarui.")
        with tabs[2]:
            st.subheader("Pasang QRIS usaha")
            st.caption("Unggah gambar QRIS merchant resmi milik usaha. Jangan gunakan QRIS pribadi tanpa persetujuan pemilik.")
            qris = st.file_uploader("Gambar QRIS", type=["png","jpg","jpeg"], key="qris_upload")
            if st.button("Simpan QRIS"):
                if qris is None:
                    st.error("Pilih gambar QRIS terlebih dahulu.")
                else:
                    qpath = save_upload(qris, "qris_merchant.png")
                    con = connect()
                    con.execute("CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY,value TEXT)")
                    con.execute("INSERT OR REPLACE INTO settings(key,value) VALUES('qris_path',?)", (qpath,))
                    con.commit()
                    con.close()
                    st.success("QRIS tersimpan.")
            con = connect()
            con.execute("CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY,value TEXT)")
            row = con.execute("SELECT value FROM settings WHERE key='qris_path'").fetchone()
            con.close()
            if row and Path(row["value"]).exists():
                st.image(row["value"], width=260)

st.divider()
st.caption("LANANG JAGAD FOOD • Prototipe aplikasi pemesanan internal. Belum terhubung ke payment gateway QRIS otomatis.")
