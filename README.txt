LANANG JAGAD FOOD — FINAL BUILD

Isi:
- app.py: aplikasi Streamlit
- requirements.txt: dependensi

Fitur tambahan versi final:
1. Kelola Produk memiliki Harga Jual dan Harga Modal/HPP per unit.
2. Saat checkout, harga modal disimpan sebagai snapshot pada detail pesanan.
3. Dashboard Admin memiliki pemilih periode bulanan dan menampilkan:
   - Omzet bulanan
   - HPP produk terjual
   - Keuntungan kotor (omzet dikurangi HPP)
   - Jumlah pesanan yang dihitung
4. Pesanan menunggu verifikasi dan ditolak tidak dihitung ke omzet/laba.
5. Status Terverifikasi, Sedang disiapkan, Dalam pengantaran, dan Selesai dihitung.

Jalankan lokal:
  pip install -r requirements.txt
  streamlit run app.py

Catatan penting:
- Database SQLite dibuat otomatis di folder aplikasi.
- Database lama dimigrasikan otomatis dengan kolom cost_price; data produk/pesanan lama tetap dipertahankan.
- Isi harga modal untuk setiap produk di Admin > Kelola Produk. Harga modal default produk lama adalah Rp0 sampai admin mengisinya.
- Detail pesanan baru menyimpan harga modal pada saat checkout. Pesanan sebelum fitur ini tidak memiliki snapshot HPP, sehingga laba kotor historis untuk pesanan lama belum akurat.
- Pembayaran tetap QRIS statis/manual: pembeli unggah bukti, admin memverifikasi.
- Sebelum dipakai operasional, atur ADMIN_PASSWORD melalui Streamlit secrets. Jangan memakai password contoh.
- Untuk hosting Streamlit, gunakan penyimpanan persisten untuk database dan folder uploads/product_photos; filesystem sementara dapat hilang saat aplikasi restart/deploy.
