# Market News XAUUSD

Statistik reaksi emas setelah rilis news. Bukan sinyal atau jaminan arah.

## Cara pakai
1. Buat akun di github.com, lalu New repository.
2. Ekstrak ZIP, lalu unggah isinya (Add file > Upload files).
   Folder `.github` tersembunyi di sebagian komputer. Jika tidak ikut terunggah,
   pilih Add file > Create new file, beri nama `.github/workflows/laporan.yml`,
   lalu tempel isinya.
3. Ganti data contoh:
   - `data/news.csv`: waktu_utc,event,aktual,forecast
   - `data/harga.csv`: waktu_utc,open (candle M1)
4. Buka tab Actions > Laporan news > Run workflow.
5. Baca `reports/laporan.md`.

## Penting
- Semua waktu harus UTC. WITA = UTC+8. Jam server MT5 sering bukan UTC.
- Ubah nama kolom hasil ekspor MT5 agar sama seperti di atas.
- File di atas 25 MB tidak bisa diunggah lewat web, jadi simpan hanya
  candle di sekitar jam news.
- Jadwal bulanan hanya menghitung ulang; data baru tetap Anda tambahkan sendiri.
