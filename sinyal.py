"""Sinyal XAUUSD berbasis aturan (eksperimen, belum di-backtest)."""
import os
from pathlib import Path
import pandas as pd
import requests

TF = 15  # timeframe entry dalam menit: 15 atau 5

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

def dekat_news(sekarang):
    f = Path("data/jadwal_news.csv")
    if not f.exists():
        return False
    t = pd.to_datetime(pd.read_csv(f)["waktu_utc"], utc=True)
    return bool((abs(t - sekarang) <= pd.Timedelta(minutes=60)).any())

def cari_sinyal(m, h1):
    e50, e200 = ema(h1.close, 50).iloc[-1], ema(h1.close, 200).iloc[-1]
    e20 = ema(m.close, 20)
    d = m.close.diff()
    naik = d.clip(lower=0).ewm(alpha=1/14, adjust=False).mean()
    turun = (-d.clip(upper=0)).ewm(alpha=1/14, adjust=False).mean()
    rsi = (100 * naik / (naik + turun)).iloc[-1]
    prev = m.close.shift()
    tr = pd.concat([m.high - m.low, (m.high - prev).abs(),
                    (m.low - prev).abs()], axis=1).max(axis=1)
    atr = tr.ewm(alpha=1/14, adjust=False).mean().iloc[-1]
    c, c0 = m.close.iloc[-1], m.close.iloc[-2]
    if e50 > e200 and c0 <= e20.iloc[-2] and c > e20.iloc[-1] and 50 < rsi < 70:
        arah, s = "BUY", 1
    elif e50 < e200 and c0 >= e20.iloc[-2] and c < e20.iloc[-1] and 30 < rsi < 50:
        arah, s = "SELL", -1
    else:
        return None
    return {"arah": arah, "entry": c, "sl": c - s*1.5*atr, "tp": c + s*3*atr, "rsi": rsi}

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
    s = cari_sinyal(m, h1)
    if not s:
        return print("Belum ada setup.")
    jam = tutup.tz_convert("Asia/Makassar")
    kirim(f"XAUUSD {s['arah']} M{TF} (uji coba)\nEntry: sekitar {s['entry']:.2f}\n"
          f"SL: {s['sl']:.2f}\nTP: {s['tp']:.2f}\nRSI: {s['rsi']:.0f}\n"
          f"Waktu: {jam:%d-%m %H:%M} WITA\nSesi: {sesi(jam)}\n"
          "Bukan jaminan profit. Risiko ditanggung sendiri.")

if __name__ == "__main__":
    main()
