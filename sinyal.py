"""Sinyal XAUUSD M5 (eksperimen, belum di-backtest)."""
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

def dekat_news(sekarang):
    f = Path("data/jadwal_news.csv")
    if not f.exists():
        return False
    t = pd.to_datetime(pd.read_csv(f)["waktu_utc"], utc=True)
    return bool((abs(t - sekarang) <= pd.Timedelta(minutes=60)).any())

def cari_sinyal(m, h1):
    h50 = ema(h1.close, 50).iloc[-1]
    e9, e21 = ema(m.close, 9), ema(m.close, 21)
    d = m.close.diff()
    naik = d.clip(lower=0).ewm(alpha=1/14, adjust=False).mean()
    turun = (-d.clip(upper=0)).ewm(alpha=1/14, adjust=False).mean()
    rsi = (100 * naik / (naik + turun)).iloc[-1]
    c, c0, o = m.close.iloc[-1], m.close.iloc[-2], m.open.iloc[-1]
    if (h1.close.iloc[-1] > h50 and e9.iloc[-1] > e21.iloc[-1]
            and c0 <= e9.iloc[-2] and c > e9.iloc[-1] and c > o and 50 < rsi < 72):
        arah, s = "BUY", 1
    elif (h1.close.iloc[-1] < h50 and e9.iloc[-1] < e21.iloc[-1]
            and c0 >= e9.iloc[-2] and c < e9.iloc[-1] and c < o and 28 < rsi < 50):
        arah, s = "SELL", -1
    else:
        return None
    atr = (m.high - m.low).rolling(14).mean().iloc[-1]
    sl = max(30*PIP, 1.5*atr)
    return {"arah": arah, "entry": c, "sl": c - s*sl,
            "tp": c + s*1.5*sl, "tp2": c + s*2.5*sl, "rsi": rsi, "pips": sl/PIP}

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
          f"SL: {s['sl']:.2f} ({s['pips']:.0f} pips)\n"
          f"TP1: {s['tp']:.2f}\nTP2: {s['tp2']:.2f}\nRSI: {s['rsi']:.0f}\n"
          f"Waktu: {jam:%d-%m %H:%M} WITA\nSesi: {sesi(jam)}\n"
          "Bukan jaminan profit. Risiko ditanggung sendiri.")

if __name__ == "__main__":
    main()
