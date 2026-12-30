"""Notif otomatis setiap news HIGH USD: 60 menit sebelum dan 15 menit sesudah."""
import os
import re
import pandas as pd
import requests
from sinyal import ambil, ema, kirim

KALENDER = "https://nfs.faireconomy.media/ff_calendar_thisweek.json"
# angka lebih tinggi = dolar cenderung kuat
NAIK_KUATKAN_USD = ["cpi", "ppi", "pce", "non-farm", "gdp", "retail sales", "pmi",
                    "jolts", "consumer confidence", "consumer sentiment",
                    "average hourly", "durable goods", "federal funds rate"]
# angka lebih tinggi = dolar cenderung lemah
NAIK_LEMAHKAN_USD = ["unemployment claims", "unemployment rate"]

# (kode FRED, nama, arah: +1 = jika naik dolar menguat, cara hitung)
CPI = ("CPIAUCSL", "Inflasi CPI tahunan", 1, "yoy")
PCE = ("PCEPILFE", "Inflasi inti PCE tahunan", 1, "yoy")
NFP = ("PAYEMS", "Tambahan tenaga kerja", 1, "diff")
UNR = ("UNRATE", "Tingkat pengangguran", -1, "level")
CLM = ("ICSA", "Klaim pengangguran", -1, "level")
Y2 = ("DGS2", "Yield 2 tahun", 1, "harian")
Y10 = ("DGS10", "Yield 10 tahun", 1, "harian")
DXY = ("DTWEXBGS", "Indeks dolar", 1, "harian")
OIL = ("DCOILWTICO", "Harga minyak", 1, "harian")
PPI = ("PPIFIS", "Inflasi produsen tahunan", 1, "yoy")
RET = ("RSAFS", "Penjualan ritel bulanan", 1, "diff")

# bobot: 3 = paling berpengaruh
BOBOT = {"PCEPILFE": 3, "CPIAUCSL": 3, "PAYEMS": 3, "DGS2": 3,
         "UNRATE": 2, "DTWEXBGS": 2, "DGS10": 2,
         "ICSA": 1, "PPIFIS": 1, "RSAFS": 1, "DCOILWTICO": 1}

def ambil_news():
    r = requests.get(KALENDER, timeout=30, headers={"User-Agent": "Mozilla/5.0"})
    if not r.ok:
        print(f"Kalender gagal diambil: {r.status_code}")
        return []
    return [n for n in r.json() if n["country"] == "USD" and n["impact"] == "High"]

def angka(x):
    cocok = re.search(r"-?\d+(\.\d+)?", x or "")
    return float(cocok.group()) if cocok else None

def fundamental(n):
    j = n["title"].lower()
    f, p = angka(n.get("forecast")), angka(n.get("previous"))
    if f is None or p is None or f == p:
        return 0, "Netral: tidak ada angka pembanding (atau sama)."
    if any(k in j for k in NAIK_LEMAHKAN_USD):
        usd = -1 if f > p else 1
    elif any(k in j for k in NAIK_KUATKAN_USD):
        usd = 1 if f > p else -1
    else:
        return 0, "Netral: jenis news ini tidak dinilai otomatis."
    ket = "menguat, menekan emas" if usd > 0 else "melemah, mendukung emas"
    return -usd, f"Perkiraan vs sebelumnya condong dolar {ket}."

def teknikal():
    m, h1 = ambil("15min", 15), ambil("1h", 60)
    c = h1.close.iloc[-1]
    e50, e200 = ema(h1.close, 50).iloc[-1], ema(h1.close, 200).iloc[-1]
    arah = 1 if c > e50 > e200 else -1 if c < e50 < e200 else 0
    d = m.close.diff()
    naik = d.clip(lower=0).ewm(alpha=1/14, adjust=False).mean()
    turun = (-d.clip(upper=0)).ewm(alpha=1/14, adjust=False).mean()
    rsi = (100 * naik / (naik + turun)).iloc[-1]
    tren = {1: "naik", -1: "turun", 0: "tidak jelas"}[arah]
    atas, bawah = m.high.iloc[-4:].max(), m.low.iloc[-4:].min()
    teks = (f"Harga {m.close.iloc[-1]:.2f}, tren H1 {tren}, RSI M15 {rsi:.0f}\n"
            f"Rentang 1 jam: {bawah:.2f} - {atas:.2f}")
    return arah, rsi, m, teks

def daftar_data(judul):
    j = judul.lower()
    if "fomc" in j or "fed" in j:
        return [CPI, PCE, NFP, UNR, Y2, Y10, DXY]
    if "non-farm" in j or "unemployment" in j or "jolts" in j:
        return [NFP, UNR, CLM, Y2, DXY]
    if "cpi" in j or "ppi" in j or "pce" in j:
        return [CPI, PCE, PPI, OIL, Y2, DXY]
    return [RET, NFP, Y2, Y10, DXY]

def makro(judul):
    buy, sell, baris = 0, 0, []
    for kode, nama, arah, cara in daftar_data(judul):
        try:
            url = f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={kode}"
            s = pd.to_numeric(pd.read_csv(url).iloc[:, 1], errors="coerce").dropna()
            if cara == "yoy":
                s = s.pct_change(12).dropna()
            elif cara == "diff":
                s = s.diff().dropna()
            beda = s.iloc[-1] - s.iloc[-6 if cara == "harian" else -2]
            efek = 0 if beda == 0 else arah if beda > 0 else -arah  # +1 dolar kuat
            b = BOBOT[kode]
            if efek < 0:
                buy += b
            elif efek > 0:
                sell += b
            gerak = "naik" if beda > 0 else "turun" if beda < 0 else "tetap"
            label = "SELL" if efek > 0 else "BUY" if efek < 0 else "netral"
            baris.append(f"- {nama} {gerak}: {label} (bobot {b})")
        except Exception:
            baris.append(f"- {nama}: data gagal diambil")
    selisih = (buy - sell) / (buy + sell) if buy + sell else 0
    kuat = 2 if abs(selisih) >= 0.5 else 1 if abs(selisih) >= 0.2 else 0
    skor = kuat if selisih > 0 else -kuat
    baris.append(f"Bobot BUY {buy}, SELL {sell}")
    return skor, "\n".join(baris)

def sebelum(n, waktu):
    skor_f, ket = fundamental(n)
    skor_t, rsi, m, teks = teknikal()
    skor_m, ket_m = makro(n["title"])
    total = skor_f + skor_t + skor_m
    saran = "BUY" if total >= 2 else "SELL" if total <= -2 else "TUNGGU"
    if (saran == "SELL" and rsi < 30) or (saran == "BUY" and rsi > 70):
        saran = "TUNGGU"
    pesan = (f"NEWS HIGH USD: {n['title']}\n"
             f"Jam: {waktu.tz_convert('Asia/Makassar'):%d-%m %H:%M} WITA\n"
             f"Perkiraan: {n.get('forecast') or '-'} | Sebelumnya: {n.get('previous') or '-'}\n\n"
             f"Fundamental: {ket}\nData pendukung:\n{ket_m}\nTeknikal: {teks}\n\n"
             f"Skor news {skor_f:+d}, chart {skor_t:+d}, data {skor_m:+d} = {total:+d}\n"
             f"KESIMPULAN SEBELUM NEWS: {saran} (spekulatif)")
    if saran != "TUNGGU":
        s, c = (1 if saran == "BUY" else -1), m.close.iloc[-1]
        pesan += (f"\nEntry: sekitar {c:.2f}\nSL: {c - s*12:.2f}\nTP: {c + s*18:.2f}"
                  "\nSL 120 pips, pakai lot kecil.")
    return pesan

def sesudah(n, waktu):
    _, _, m, teks = teknikal()
    pra = m[(m.index >= waktu - pd.Timedelta(hours=1)) & (m.index < waktu)]
    if pra.empty:
        return f"{n['title']}: data belum cukup.\n{teks}"
    c, atas, bawah = m.close.iloc[-1], pra.high.max(), pra.low.min()
    hasil = ("tembus ke atas, condong BUY" if c > atas else
             "tembus ke bawah, condong SELL" if c < bawah else
             "masih dalam rentang, TIDAK ENTRY")
    return (f"SETELAH NEWS: {n['title']}\nHarga {c:.2f}, {hasil}.\n"
            f"Rentang sebelum news: {bawah:.2f} - {atas:.2f}")

def main():
    tes = os.environ.get("TES") == "true"
    now = pd.Timestamp.now(tz="UTC")
    sudah = set()  # news di jam yang sama cukup satu notif sesudahnya
    for n in ambil_news():
        waktu = pd.Timestamp(n["date"]).tz_convert("UTC")
        menit = (now - waktu).total_seconds() / 60
        if tes:
            if menit < 0:
                return kirim(sebelum(n, waktu))
        elif -60 <= menit < -55:
            kirim(sebelum(n, waktu))
        elif 15 <= menit < 20 and waktu not in sudah:
            sudah.add(waktu)
            kirim(sesudah(n, waktu))
    if tes:
        kirim("Tidak ada news HIGH USD tersisa minggu ini.")

if __name__ == "__main__":
    main()
