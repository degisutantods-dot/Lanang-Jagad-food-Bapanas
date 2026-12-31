import json
import sqlite3
from datetime import date, datetime, timedelta
from pathlib import Path

import streamlit as st

APP_DIR = Path(__file__).parent
DB_PATH = APP_DIR / "lanang_jagad_food.db"
UPLOAD_DIR = APP_DIR / "uploads"
UPLOAD_DIR.mkdir(exist_ok=True)

COMMISSION_RATE = 0.30
DELIVERY_FEE = 10_000
COUNTED_STATUSES = ("Terverifikasi", "Sedang disiapkan", "Dalam pengantaran", "Selesai")
ORDER_STATUSES = ("Menunggu verifikasi", "Terverifikasi", "Sedang disiapkan",
                  "Dalam pengantaran", "Selesai", "Ditolak")

st.set_page_config(page_title="Lanang Jagad Food", page_icon="🍱", layout="wide")


def connect():
    con = sqlite3.connect(DB_PATH, check_same_thread=False)
    con.row_factory = sqlite3.Row
    return con


def rupiah(value):
    return "Rp" + f"{int(value or 0):,}".replace(",", ".")


def selling_price(cost):
    """Harga jual = harga modal + 30% dari harga modal."""
    return int(round(int(cost or 0) * (1 + COMMISSION_RATE)))


def init_db():
    con = connect()
    con.execute("""
        CREATE TABLE IF NOT EXISTS products(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT UNIQUE, category TEXT, price INTEGER,
            cost_price INTEGER DEFAULT 0, description TEXT,
            stock INTEGER DEFAULT 0, active INTEGER DEFAULT 1,
            image_path TEXT DEFAULT ''
        )
    """)
    con.execute("""
        CREATE TABLE IF NOT EXISTS orders(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            created_at TEXT, buyer TEXT, unit TEXT, phone TEXT,
            delivery_date TEXT, delivery_slot TEXT, items TEXT,
            total INTEGER, payment_note TEXT, proof_name TEXT,
            status TEXT DEFAULT 'Menunggu verifikasi'
        )
    """)
    con.execute("CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY,value TEXT)")
    # Migrasi kolom tanpa menghapus data pesanan lama.
    product_cols = {r["name"] for r in con.execute("PRAGMA table_info(products)")}
    if "cost_price" not in product_cols:
        con.execute("ALTER TABLE products ADD COLUMN cost_price INTEGER DEFAULT 0")
    if "image_path" not in product_cols:
        con.execute("ALTER TABLE products ADD COLUMN image_path TEXT DEFAULT ''")

    order_cols = {r["name"] for r in con.execute("PRAGMA table_info(orders)")}
    if "shipping_fee" not in order_cols:
        con.execute("ALTER TABLE orders ADD COLUMN shipping_fee INTEGER DEFAULT 0")

    count = con.execute("SELECT COUNT(*) FROM products").fetchone()[0]
    if count == 0:
        defaults = [
            ("Roti Cokelat", "Bakery & Pastry", 8000, 20, "Roti lembut isi cokelat"),
            ("Donat Gula", "Donat", 7000, 20, "Donat tabur gula"),
            ("Brownies", "Kue", 12000, 15, "Brownies potong"),
            ("Risoles Mayo", "Gorengan & Snack", 8000, 20, "Risoles mayo"),
            ("Nasi Ayam", "Makanan", 18000, 15, "Nasi dengan lauk ayam"),
            ("Es Teh", "Minuman", 5000, 30, "Minuman teh dingin"),
        ]
        for name, category, cost, stock, desc in defaults:
            con.execute(
                """INSERT INTO products(name,category,price,cost_price,description,stock)
                   VALUES(?,?,?,?,?,?)""",
                (name, category, selling_price(cost), cost, desc, stock)
            )
    # Normalisasi harga jual dari harga modal untuk produk yang sudah memiliki HPP.
    con.execute("""
        UPDATE products SET price = CAST(ROUND(cost_price * 1.30) AS INTEGER)
        WHERE cost_price > 0
    """)
    con.commit()
    con.close()


def get_products(active_only=True):
    con = connect()
    sql = "SELECT * FROM products"
    if active_only:
        sql += " WHERE active=1"
    sql += " ORDER BY category,name"
    rows = con.execute(sql).fetchall()
    con.close()
    return rows


def save_upload(uploaded, prefix):
    if uploaded is None:
        return ""
    suffix = Path(uploaded.name).suffix.lower()
    safe_name = f"{prefix}_{datetime.now().strftime('%Y%m%d%H%M%S%f')}{suffix}"
    path = UPLOAD_DIR / safe_name
    path.write_bytes(uploaded.getbuffer())
    return str(path)


def get_setting(key, default=""):
    con = connect()
    row = con.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
    con.close()
    return row["value"] if row else default


def workdays_from(today, count=30):
    # Sabtu dan Minggu tidak ditawarkan. Hari libur/cuti bersama dapat ditutup
    # admin secara operasional dengan menghubungi pemesan sebelum pesanan diterima.
    result, day = [], today
    while len(result) < count:
        day += timedelta(days=1)
        if day.weekday() < 5:
            result.append(day)
    return result


def order_items(order):
    try:
        return json.loads(order["items"] or "[]")
    except (TypeError, json.JSONDecodeError):
        return []


init_db()
if "cart" not in st.session_state:
    st.session_state.cart = {}
if "cart_notes" not in st.session_state:
    st.session_state.cart_notes = {}
if "cart_version" not in st.session_state:
    st.session_state.cart_version = 0

st.markdown("""
<style>
.block-container {max-width: 1150px; padding-top: 1.4rem;}
.brand {font-size:2.1rem;font-weight:850;letter-spacing:.4px;}
div[data-testid="stMetric"] {background:#fff8ef;border:1px solid #eadfce;
padding:14px;border-radius:12px;}
</style>
""", unsafe_allow_html=True)

with st.sidebar:
    st.markdown("## 🍱 Lanang Jagad Food")
    st.caption("Pesan Hari Ini, Nikmati Esok Hari")
    page = st.radio("Menu", ["Beranda & Menu", "Keranjang & Checkout", "Pesanan Saya", "Admin"])
    st.divider()
    st.caption("Khusus pemesanan karyawan Gedung E Badan Pangan Nasional.")

if page == "Beranda & Menu":
    st.markdown('<div class="brand">🍱 LANANG JAGAD FOOD</div>'
                '<div>Food marketplace untuk karyawan Gedung E Badan Pangan Nasional</div>',
                unsafe_allow_html=True)
    st.info("Pilih produk dan lakukan pembayaran QRIS manual. Pengantaran dijadwalkan pada hari kerja.")
    products = get_products()
    if products:
        categories = ["Semua"] + sorted({p["category"] for p in products})
        category = st.selectbox("Kategori", categories)
        search = st.text_input("Cari makanan atau minuman")
        filtered = [p for p in products
                    if (category == "Semua" or p["category"] == category)
                    and search.lower() in p["name"].lower()]
        cols = st.columns(3)
        for i, p in enumerate(filtered):
            with cols[i % 3]:
                with st.container(border=True):
                    image_path = p["image_path"] or ""
                    if image_path and Path(image_path).exists():
                        st.image(image_path, use_container_width=True)
                    st.subheader(p["name"])
                    st.caption(p["category"])
                    st.write(p["description"] or "")
                    st.markdown(f"### {rupiah(p['price'])}")
                    st.caption(f"Stok tersedia: {p['stock']}")
                    qty = st.number_input("Jumlah", min_value=1,
                        max_value=max(1, int(p["stock"])), value=1,
                        key=f"qty_{p['id']}", disabled=int(p["stock"]) <= 0)
                    if st.button("＋ Tambah ke keranjang", key=f"add_{p['id']}",
                                 disabled=int(p["stock"]) <= 0, use_container_width=True):
                        st.session_state.cart[p["id"]] = (
                            st.session_state.cart.get(p["id"], 0) + int(qty)
                        )
                        st.session_state.cart_notes.setdefault(p["id"], "")
                        st.success("Produk ditambahkan ke keranjang.")
    else:
        st.info("Belum ada produk aktif. Admin dapat menambahkan produk melalui menu Admin.")

elif page == "Keranjang & Checkout":
    st.title("🛒 Keranjang & Checkout")
    active_products = {p["id"]: p for p in get_products()}
    cart = st.session_state.cart
    # Hapus item yang sudah tidak aktif.
    for pid in list(cart):
        if pid not in active_products:
            del cart[pid]

    if not cart:
        st.info("Keranjang masih kosong. Silakan pilih produk dari menu.")
    else:
        subtotal = 0
        for pid in list(cart):
            p = active_products[pid]
            c1, c2, c3, c4 = st.columns([3, 1, 2, 1])
            c1.write(p["name"])
            qty = c2.number_input("Qty", min_value=0, max_value=max(0, int(p["stock"])),
                value=min(int(cart[pid]), int(p["stock"])), key=f"cart_{pid}")
            cart[pid] = int(qty)
            line_total = int(p["price"]) * int(qty)
            subtotal += line_total
            c3.write(rupiah(line_total))
            if c4.button("Hapus", key=f"remove_{pid}"):
                cart[pid] = 0
                st.session_state.cart_notes.pop(pid, None)
            note = st.text_area(
                f"Catatan untuk {p['name']}",
                value=st.session_state.cart_notes.get(pid, ""),
                placeholder="Contoh: tidak pedas, saus dipisah, tanpa sendok...",
                key=f"cart_note_{st.session_state.cart_version}_{pid}",
                help="Catatan ini hanya berlaku untuk produk tersebut."
            )
            st.session_state.cart_notes[pid] = note
        cart = {pid: qty for pid, qty in cart.items() if qty > 0}
        st.session_state.cart_notes = {
            pid: st.session_state.cart_notes.get(pid, "") for pid in cart
        }
        st.session_state.cart = cart
        subtotal = sum(int(active_products[pid]["price"]) * qty for pid, qty in cart.items())
        # Ongkir: Rp10.000 untuk produk pertama, lalu +Rp1.000
        # untuk setiap jenis produk berbeda berikutnya (bukan per jumlah/qty).
        ongkir_dasar = DELIVERY_FEE if subtotal > 0 else 0
        tambahan_ongkir = max(0, len(cart) - 1) * 1_000 if subtotal > 0 else 0
        shipping_fee = ongkir_dasar + tambahan_ongkir
        st.markdown(f"**Subtotal produk: {rupiah(subtotal)}**")
        st.markdown(f"**Ongkir dasar: {rupiah(ongkir_dasar)}**")
        if tambahan_ongkir > 0:
            st.markdown(f"**Tambahan ongkir ({len(cart) - 1} jenis produk berikutnya): {rupiah(tambahan_ongkir)}**")
        st.markdown(f"**Total ongkos kirim: {rupiah(shipping_fee)}**")
        grand_total = subtotal + shipping_fee
        st.markdown(f"## Total pembayaran: {rupiah(grand_total)}")
        st.divider()
        st.subheader("Data pemesan")
        with st.form("checkout_form"):
            buyer = st.text_input("Nama pemesan *")
            floor = st.text_input("Nomor lantai *", placeholder="Contoh: 5")
            room = st.text_input("Nama ruang / unit kerja *")
            phone = st.text_input("Nomor HP (opsional)")
            dates = workdays_from(date.today())
            delivery = st.selectbox("Tanggal pengantaran", dates,
                format_func=lambda d: d.strftime("%A, %d-%m-%Y"))
            slot = st.selectbox("Jam pengantaran",
                ["09.00–10.00", "10.00–11.00", "11.00–12.00"])
            st.markdown("**Pembayaran QRIS (manual)**")
            qris_path = get_setting("qris_path")
            if qris_path and Path(qris_path).exists():
                st.image(qris_path, caption="Scan QRIS dan bayar sesuai total pembayaran.")
            else:
                st.warning("QRIS belum dipasang admin.")
            st.caption("Pesanan diproses setelah admin memverifikasi pembayaran.")
            proof = st.file_uploader("Bukti pembayaran (JPG/PNG/PDF)",
                                     type=["jpg", "jpeg", "png", "pdf"])
            submitted = st.form_submit_button("Kirim Pesanan", type="primary",
                                               use_container_width=True)
        if submitted:
            if not buyer.strip() or not floor.strip() or not room.strip():
                st.error("Nama, nomor lantai, dan nama ruang wajib diisi.")
            elif subtotal <= 0:
                st.error("Keranjang kosong.")
            elif proof is None:
                st.error("Unggah bukti pembayaran terlebih dahulu.")
            else:
                # Validasi ulang stok dan ambil snapshot harga/modal saat checkout.
                con = connect()
                snapshots = []
                valid = True
                for pid, qty in cart.items():
                    product = con.execute("SELECT * FROM products WHERE id=? AND active=1",
                                          (pid,)).fetchone()
                    if not product or int(qty) > int(product["stock"]):
                        valid = False
                        break
                    snapshots.append({
                        "id": pid, "name": product["name"], "qty": int(qty),
                        "price": int(product["price"]),
                        "cost_price": int(product["cost_price"] or 0),
                        "note": st.session_state.cart_notes.get(pid, "").strip()
                    })
                if not valid:
                    con.close()
                    st.error("Stok berubah atau produk tidak tersedia. Periksa kembali keranjang.")
                else:
                    proof_path = save_upload(proof, "proof")
                    full_unit = f"Lantai {floor.strip()} - {room.strip()}"
                    con.execute("""
                        INSERT INTO orders(created_at,buyer,unit,phone,delivery_date,
                            delivery_slot,items,total,proof_name,shipping_fee)
                        VALUES(?,?,?,?,?,?,?,?,?,?)
                    """, (datetime.now().isoformat(timespec="seconds"), buyer.strip(),
                          full_unit, phone.strip(), delivery.isoformat(), slot,
                          json.dumps(snapshots, ensure_ascii=False),
                          grand_total, proof_path, shipping_fee))
                    order_id = con.execute("SELECT last_insert_rowid()").fetchone()[0]
                    con.commit()
                    con.close()
                    st.session_state.cart = {}
                    st.session_state.cart_notes = {}
                    st.session_state.cart_version += 1
                    st.success(f"Pesanan #{order_id} berhasil dikirim dan menunggu verifikasi admin.")
                    st.info("Simpan nomor pesanan untuk mengecek status.")

elif page == "Pesanan Saya":
    st.title("📦 Pesanan Saya")
    order_id = st.number_input("Masukkan nomor pesanan", min_value=1, step=1)
    if st.button("Cek Status"):
        con = connect()
        row = con.execute("SELECT * FROM orders WHERE id=?", (int(order_id),)).fetchone()
        con.close()
        if row:
            st.success(f"Status: {row['status']}")
            st.write(f"Nama: {row['buyer']} · Lokasi: {row['unit']}")
            st.write(f"Pengantaran: {row['delivery_date']} · {row['delivery_slot']}")
            st.write(f"Total: {rupiah(row['total'])}")
            for item in order_items(row):
                st.write(f"- {item['name']} × {item['qty']}")
                if item.get("note"):
                    st.caption(f"  Catatan: {item['note']}")

else:
    st.title("🔐 Dashboard Admin")
    password = st.text_input("Kata sandi admin", type="password")
    expected_password = st.secrets.get("ADMIN_PASSWORD", "ljf-admin-ganti")
    if password != expected_password:
        st.info("Masukkan kata sandi admin untuk membuka dashboard.")
        st.caption("Sebelum digunakan, atur ADMIN_PASSWORD pada Streamlit Secrets.")
    else:
        tab_summary, tab_products, tab_qris = st.tabs(
            ["Ringkasan & Pesanan", "Kelola Produk", "Pengaturan QRIS"]
        )
        with tab_summary:
            con = connect()
            orders = con.execute("SELECT * FROM orders ORDER BY id DESC").fetchall()
            con.close()
            months = sorted({o["created_at"][:7] for o in orders if o["created_at"]},
                            reverse=True)
            current_month = date.today().strftime("%Y-%m")
            if current_month not in months:
                months.insert(0, current_month)
            selected_month = st.selectbox("Periode laporan", months,
                format_func=lambda x: datetime.strptime(x, "%Y-%m").strftime("%B %Y"))
            month_orders = [o for o in orders if o["created_at"]
                            and o["created_at"][:7] == selected_month
                            and o["status"] in COUNTED_STATUSES]

            def product_revenue(order):
                return sum(int(x.get("price", 0)) * int(x.get("qty", 0))
                           for x in order_items(order))

            def product_cost(order):
                return sum(int(x.get("cost_price", 0)) * int(x.get("qty", 0))
                           for x in order_items(order))

            monthly_sales = sum(product_revenue(o) for o in month_orders)
            monthly_cogs = sum(product_cost(o) for o in month_orders)
            monthly_shipping = sum(int(o["shipping_fee"] or 0) for o in month_orders)
            monthly_gross_profit = monthly_sales - monthly_cogs

            today_orders = [o for o in month_orders
                            if o["created_at"][:10] == date.today().isoformat()]
            today_sales = sum(product_revenue(o) for o in today_orders)
            st.subheader("Laporan keuangan")
            m1, m2 = st.columns(2)
            m1.metric("Omzet produk hari ini", rupiah(today_sales))
            m2.metric("Pesanan hari ini", len(today_orders))
            a, b, c, d = st.columns(4)
            a.metric("Omzet produk bulanan", rupiah(monthly_sales))
            b.metric("HPP produk terjual", rupiah(monthly_cogs))
            c.metric("Keuntungan kotor", rupiah(monthly_gross_profit))
            d.metric("Pesanan dihitung", len(month_orders))
            st.metric("Ongkir terkumpul", rupiah(monthly_shipping))
            st.caption("Omzet dan keuntungan kotor dihitung dari produk saja. Ongkir ditampilkan terpisah "
                       "agar tidak dianggap sebagai keuntungan produk. Keuntungan kotor = omzet produk − HPP, "
                       "belum dikurangi biaya operasional.")
            st.metric("Menunggu verifikasi", sum(o["status"] == "Menunggu verifikasi" for o in orders))

            summary = {}
            for order in month_orders:
                for item in order_items(order):
                    name = item.get("name", "Produk")
                    qty = int(item.get("qty", 0))
                    price = int(item.get("price", 0))
                    cost = int(item.get("cost_price", 0))
                    row = summary.setdefault(name, {"qty": 0, "sales": 0, "cost": 0})
                    row["qty"] += qty
                    row["sales"] += price * qty
                    row["cost"] += cost * qty
            if summary:
                st.subheader("Rincian penjualan per produk")
                st.dataframe([{
                    "Produk": name, "Terjual": v["qty"],
                    "Omzet": rupiah(v["sales"]), "HPP": rupiah(v["cost"]),
                    "Keuntungan kotor": rupiah(v["sales"] - v["cost"])
                } for name, v in sorted(summary.items())],
                    use_container_width=True, hide_index=True)

            st.subheader("Daftar pesanan")
            for order in orders:
                with st.expander(f"Pesanan #{order['id']} — {order['buyer']} — "
                                 f"{order['delivery_date']} — {rupiah(order['total'])}"):
                    st.write(f"Lokasi: {order['unit']} | HP: {order['phone']}")
                    st.write(f"Slot: {order['delivery_slot']} | Status: {order['status']}")
                    for item in order_items(order):
                        st.write(f"- {item['name']} × {item['qty']} @ {rupiah(item['price'])}")
                    proof_path = order["proof_name"] or ""
                    if proof_path and Path(proof_path).exists():
                        if Path(proof_path).suffix.lower() == ".pdf":
                            st.write(f"Bukti pembayaran tersimpan: {Path(proof_path).name}")
                        else:
                            st.image(proof_path, width=260)
                    current = order["status"] if order["status"] in ORDER_STATUSES else ORDER_STATUSES[0]
                    new_status = st.selectbox("Ubah status", ORDER_STATUSES,
                        index=ORDER_STATUSES.index(current), key=f"status_{order['id']}")
                    if st.button("Simpan status", key=f"save_{order['id']}"):
                        con = connect()
                        con.execute("UPDATE orders SET status=? WHERE id=?",
                                    (new_status, order["id"]))
                        con.commit()
                        con.close()
                        st.success("Status diperbarui. Muat ulang halaman untuk melihat perubahan.")

        with tab_products:
            st.subheader("Tambah produk")
            with st.form("add_product"):
                name = st.text_input("Nama produk")
                category = st.selectbox("Kategori", ["Bakery & Pastry", "Roti", "Kue",
                    "Donat", "Makanan", "Minuman", "Gorengan & Snack", "Lainnya"])
                cost = st.number_input("Harga modal / HPP per produk (Rp)",
                                       min_value=0, step=500)
                st.info(f"Harga jual otomatis (modal + 30%): {rupiah(selling_price(cost))}")
                description = st.text_input("Deskripsi")
                stock = st.number_input("Stok", min_value=0, step=1)
                active = st.checkbox("Produk aktif", value=True)
                photo = st.file_uploader("Foto produk (opsional)",
                                         type=["png", "jpg", "jpeg"], key="new_photo")
                add = st.form_submit_button("Tambah produk")
            if add:
                if not name.strip():
                    st.error("Nama produk wajib diisi.")
                elif int(cost) <= 0:
                    st.error("Harga modal harus lebih dari nol.")
                else:
                    photo_path = save_upload(photo, "product") if photo else ""
                    con = connect()
                    try:
                        con.execute("""INSERT INTO products
                            (name,category,price,cost_price,description,stock,active,image_path)
                            VALUES(?,?,?,?,?,?,?,?)""",
                            (name.strip(), category, selling_price(cost), int(cost),
                             description, int(stock), int(active), photo_path))
                        con.commit()
                        st.success("Produk ditambahkan.")
                    except sqlite3.IntegrityError:
                        st.error("Nama produk sudah digunakan.")
                    finally:
                        con.close()

            st.subheader("Daftar produk")
            for p in get_products(active_only=False):
                with st.expander(f"{p['name']} — Jual {rupiah(p['price'])} | Modal {rupiah(p['cost_price'])}"):
                    if p["image_path"] and Path(p["image_path"]).exists():
                        st.image(p["image_path"], width=220)
                    with st.form(f"edit_{p['id']}"):
                        en = st.text_input("Nama", p["name"])
                        ec = st.text_input("Kategori", p["category"] or "")
                        ecp = st.number_input("Harga modal / HPP (Rp)", min_value=0,
                            value=int(p["cost_price"] or 0), step=500)
                        st.write(f"Harga jual otomatis: **{rupiah(selling_price(ecp))}**")
                        ed = st.text_input("Deskripsi", p["description"] or "")
                        es = st.number_input("Stok", min_value=0, value=int(p["stock"]), step=1)
                        ea = st.checkbox("Produk aktif", value=bool(p["active"]))
                        replacement = st.file_uploader("Ganti foto (kosongkan jika tetap)",
                            type=["png", "jpg", "jpeg"], key=f"replace_{p['id']}")
                        save = st.form_submit_button("Simpan perubahan")
                    if save:
                        image_path = p["image_path"] or ""
                        if replacement is not None:
                            image_path = save_upload(replacement, f"product_{p['id']}")
                        con = connect()
                        con.execute("""UPDATE products SET name=?,category=?,price=?,cost_price=?,
                            description=?,stock=?,active=?,image_path=? WHERE id=?""",
                            (en.strip(), ec.strip(), selling_price(ecp), int(ecp), ed,
                             int(es), int(ea), image_path, p["id"]))
                        con.commit()
                        con.close()
                        st.success("Produk diperbarui.")

        with tab_qris:
            st.subheader("Pengaturan QRIS")
            st.caption("Unggah gambar QRIS merchant resmi usaha. Pembayaran diverifikasi manual oleh admin.")
            qris = st.file_uploader("Gambar QRIS", type=["png", "jpg", "jpeg"], key="qris_upload")
            if st.button("Simpan QRIS"):
                if qris is None:
                    st.error("Pilih gambar QRIS terlebih dahulu.")
                else:
                    qpath = save_upload(qris, "qris")
                    con = connect()
                    con.execute("INSERT OR REPLACE INTO settings(key,value) VALUES('qris_path',?)",
                                (qpath,))
                    con.commit()
                    con.close()
                    st.success("QRIS tersimpan.")
            current_qris = get_setting("qris_path")
            if current_qris and Path(current_qris).exists():
                st.image(current_qris, width=260)

st.divider()
st.caption("LANANG JAGAD FOOD • Pembayaran QRIS manual, bukan payment gateway otomatis.")
