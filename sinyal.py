"""Sinyal XAUUSD M5: tren H1/M15, supply/demand, FVG, Fibonacci, koreksi."""
import os
from pathlib import Path
import pandas as pd
import requests

TF = 5        # timeframe entry dalam menit
PIP = 0.10    # 1 pip emas = 0.10 USD, cek di broker Anda

def ambil(interval, menit):
    r = requests.get("https://api.twelvedata.com/time_series", timeout=30, params={
        "symbol": "XAU/USD", "interval": interval, "outputsize": 800,
        "timezone": "UTC", "apikey": os.environ["TWELVE_DATA_API_KEY"]}).json()
    if "values" not in r:
        raise SystemExit(f"Gagal ambil data: {r.get('message', r)}")
    df = pd.DataFrame(r["values"])
    df["datetime"] = pd.to_datetime(df["datetime"], utc=True)
    df = df.set_index("datetime").sort_index()[["open", "high", "low", "close"]].astype(float)
    # buang candle yang belum tutup
    return df[df.index + pd.Timedelta(minutes=menit) <= pd.Timestamp.now(tz="UTC")]

def ema(s, n):
    return s.ewm(span=n, adjust=False).mean()

def hitung_rsi(close):
    d = close.diff()
    naik = d.clip(lower=0).ewm(alpha=1/14, adjust=False).mean()
    turun = (-d.clip(upper=0)).ewm(alpha=1/14, adjust=False).mean()
    return 100 * naik / (naik + turun)

def dekat_news(sekarang):
    f = Path("data/jadwal_news.csv")
    if not f.exists():
        return False
    t = pd.to_datetime(pd.read_csv(f)["waktu_utc"], utc=True)
    return bool((abs(t - sekarang) <= pd.Timedelta(minutes=60)).any())

def fvg(m, s):
    """True jika 3 candle terakhir menyentuh FVG searah dalam 30 candle."""
    h, l, c = m.high.values, m.low.values, m.close.values
    for i in range(len(m) - 30, len(m) - 3):
        if s == 1 and l[i] > h[i-2]:  # celah naik
            if l[-3:].min() <= l[i] and c[i:].min() > h[i-2]:
                return True
        if s == -1 and h[i] < l[i-2]:  # celah turun
            if h[-3:].max() >= h[i] and c[i:].max() < l[i-2]:
                return True
    return False

def baca_tren(data):
    c = data.close.iloc[-1]
    e50, e200 = ema(data.close, 50), ema(data.close, 200).iloc[-1]
    if c > e50.iloc[-1] > e200 and e50.iloc[-1] > e50.iloc[-6]:
        return "UPTREND"
    if c < e50.iloc[-1] < e200 and e50.iloc[-1] < e50.iloc[-6]:
        return "DOWNTREND"
    return "SIDEWAYS"

def tren_m15(m):
    d = m.resample("15min").agg({"open": "first", "high": "max",
                                 "low": "min", "close": "last"}).dropna()
    # buang candle M15 yang belum tutup
    d = d[d.index + pd.Timedelta(minutes=15) <= m.index[-1] + pd.Timedelta(minutes=5)]
    return baca_tren(d)

def hasil(arah, s, c, rsi, tren, alasan):
    return {"arah": arah, "entry": c, "sl": c - s*40*PIP, "tp": c + s*50*PIP,
            "tp2": c + s*100*PIP, "rsi": rsi, "pips": 40, "tren": tren,
            "alasan": alasan}

def cari_sinyal(m, h1):
    c, o = m.close.iloc[-1], m.open.iloc[-1]
    atr = (m.high - m.low).rolling(14).mean().iloc[-1]
    # pemicu: candle searah dan menembus puncak/dasar candle sebelumnya
    if c > o and c > m.high.iloc[-2]:
        arah, s = "BUY", 1
    elif c < o and c < m.low.iloc[-2]:
        arah, s = "SELL", -1
    else:
        return None
    rsi = hitung_rsi(m.close).iloc[-1]
    if (s == 1 and rsi > 72) or (s == -1 and rsi < 28):
        return None
    tren, acuan = baca_tren(h1), "H1"
    if tren == "SIDEWAYS":
        tren, acuan = tren_m15(m), "M15"
    searah = tren == ("UPTREND" if s == 1 else "DOWNTREND")
    alasan = []
    if searah:
        alasan.append(f"tren {acuan}")
    if s * (ema(m.close, 9).iloc[-1] - ema(m.close, 21).iloc[-1]) > 0:
        alasan.append("EMA M5")
    lama = m.iloc[-60:-3]
    if s == 1 and m.low.iloc[-3:].min() <= lama.low.min() + atr:
        alasan.append("zona demand")
    if s == -1 and m.high.iloc[-3:].max() >= lama.high.max() - atr:
        alasan.append("zona supply")
    if fvg(m, s):
        alasan.append("FVG")
    w = m.iloc[-60:]
    hi, lo = w.high.max(), w.low.min()
    naik_dulu = w.low.values.argmin() < w.high.values.argmax()
    if (s == 1) == bool(naik_dulu) and hi > lo:
        ujung = m.low.iloc[-3:].min() if s == 1 else m.high.iloc[-3:].max()
        mundur = (hi - ujung) / (hi - lo) if s == 1 else (ujung - lo) / (hi - lo)
        if 0.382 <= mundur <= 0.65:
            alasan.append("Fibonacci")
    di_zona = "zona demand" in alasan or "zona supply" in alasan
    if len(alasan) < 2 or not (searah or (tren == "SIDEWAYS" and di_zona)):
        return None
    if searah:
        jenis = "SEARAH TREN" if acuan == "H1" else "SEARAH M15, TP1 saja"
    else:
        jenis = "RANGE, TP1 saja"
    label = tren if acuan == "H1" else f"{tren} (H1 sideways, lihat M15)"
    sinyal = hasil(arah, s, c, rsi, label, ", ".join(alasan))
    sinyal["jenis"] = jenis
    return sinyal

def cari_koreksi(m, h1):
    """Entry pendek melawan tren H1: harga jenuh lalu mulai berbalik."""
    tren = baca_tren(h1)
    if tren == "SIDEWAYS":
        return None
    s = 1 if tren == "DOWNTREND" else -1
    rsi = hitung_rsi(m.close)
    c, o = m.close.iloc[-1], m.open.iloc[-1]
    if s == 1:
        jenuh = rsi.iloc[-5:].min() < 35
        ujung = m.low.iloc[-4:].min() <= m.low.iloc[-24:].min()
        balik = c > o and c > m.high.iloc[-2]
    else:
        jenuh = rsi.iloc[-5:].max() > 65
        ujung = m.high.iloc[-4:].max() >= m.high.iloc[-24:].max()
        balik = c < o and c < m.low.iloc[-2]
    if not (jenuh and ujung and balik):
        return None
    sinyal = hasil("BUY" if s == 1 else "SELL", s, c, rsi.iloc[-1], tren,
                   "koreksi: RSI jenuh, ujung 2 jam, candle berbalik")
    sinyal["jenis"] = "LAWAN TREN, TP1 saja"
    return sinyal

def sesi(waktu):
    daftar = [("Asia", "Asia/Tokyo", 9, 18),
              ("London", "Europe/London", 8, 17),
              ("New York", "America/New_York", 8, 17)]
    aktif = [nama for nama, zona, buka, tutup in daftar
             if buka <= waktu.tz_convert(zona).hour < tutup]
    return " + ".join(aktif) or "di luar sesi utama"

def kirim(teks):
    r = requests.post(f"https://api.telegram.org/bot{os.environ['TELEGRAM_TOKEN']}/sendMessage",
                      data={"chat_id": os.environ["TELEGRAM_CHAT_ID"], "text": teks}, timeout=30)
    if not r.ok:
        raise SystemExit(f"Gagal kirim Telegram: {r.status_code}")

def main():
    if os.environ.get("TES") == "true":
        return kirim("Tes bot berhasil.")
    now = pd.Timestamp.now(tz="UTC")
    m, h1 = ambil(f"{TF}min", TF), ambil("1h", 60)
    tutup = m.index[-1] + pd.Timedelta(minutes=TF)
    if now - tutup >= pd.Timedelta(minutes=TF):
        return print("Data lama atau market tutup.")
    if dekat_news(now):
        return print("Dekat news, sinyal ditahan.")
    s = cari_koreksi(m, h1) or cari_sinyal(m, h1)
    if not s:
        return print(f"Belum ada setup. Tren H1: {baca_tren(h1)}, M15: {tren_m15(m)}")
    jam = tutup.tz_convert("Asia/Makassar")
    n = len(s["alasan"].split(", "))
    kekuatan = "KUAT" if n >= 4 else "SEDANG" if n == 3 else "LEMAH"
    if "koreksi" in s["alasan"]:
        kekuatan = "LEMAH"
    elif kekuatan == "KUAT" and s["jenis"] != "SEARAH TREN":
        kekuatan = "SEDANG"
    kirim(f"XAUUSD {s['arah']} M{TF} (uji coba)\nEntry: sekitar {s['entry']:.2f}\n"
          f"SL: {s['sl']:.2f} ({s['pips']} pips)\n"
          f"TP1: {s['tp']:.2f}\nTP2: {s['tp2']:.2f}\nRSI: {s['rsi']:.0f}\n"
          f"Kekuatan: {kekuatan}\nJenis: {s['jenis']}\nTren: {s['tren']}\nAlasan: {s['alasan']}\n"
          f"Waktu: {jam:%d-%m %H:%M} WITA\nSesi: {sesi(jam)}\n"
          "Bukan jaminan profit. Risiko ditanggung sendiri.")

if __name__ == "__main__":
    main()
