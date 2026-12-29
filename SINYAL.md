# Cara menjalankan sinyal

1. Daftar di twelvedata.com dan salin API key.
2. Di Telegram, chat @BotFather, kirim /newbot, salin token.
3. Kirim satu pesan ke bot Anda, lalu buka
   https://api.telegram.org/bot<TOKEN>/getUpdates dan salin angka chat id.
4. Di GitHub: Settings > Secrets and variables > Actions. Buat
   TWELVE_DATA_API_KEY, TELEGRAM_TOKEN, TELEGRAM_CHAT_ID.
5. Actions > Sinyal XAUUSD > Run workflow (tes dicentang).
6. Isi data/jadwal_news.csv dengan jam news penting (UTC), contoh format:
   2027-01-15 13:30,CPI
   Sinyal ditahan 60 menit sebelum dan sesudahnya.

Aturan: tren H1 (EMA50 vs EMA200), M15 menembus EMA20, filter RSI,
SL 1,5 ATR, TP 3 ATR (1:2).

Catatan: jadwal GitHub bisa terlambat atau terlewat. Repo privat punya
batas menit gratis yang bisa habis dengan jadwal ini.
