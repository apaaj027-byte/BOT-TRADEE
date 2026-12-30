"""Zona pending order: supply/demand, FVG, Fibonacci. Dikirim tiap awal jam."""
import os
import pandas as pd
from sinyal import ambil, baca_tren, dekat_news, kirim, PIP

def cari_swing(m, s):
    """Demand (s=1) atau supply (s=-1): swing yang belum ditembus."""
    ujung = m.low if s == 1 else m.high
    hasil = []
    for i in range(max(5, len(m) - 192), len(m) - 5):
        x, sekitar = ujung.iloc[i], ujung.iloc[i-5:i+6]
        if x != (sekitar.min() if s == 1 else sekitar.max()):
            continue
        sesudah = m.close.iloc[i+1:]
        if not (sesudah.min() < x if s == 1 else sesudah.max() > x):
            hasil.append(x)
    return hasil

def cari_fvg(m, s):
    """Tepi FVG yang belum terisi penuh."""
    h, l = m.high.values, m.low.values
    hasil = []
    for i in range(max(2, len(m) - 96), len(m)):
        if s == 1 and l[i] > h[i-2] and l[i:].min() > h[i-2]:
            hasil.append(l[i:].min())
        if s == -1 and h[i] < l[i-2] and h[i:].max() < l[i-2]:
            hasil.append(h[i:].max())
    return hasil

def cari_fib(m, s):
    w = m.iloc[-96:]
    naik_dulu = w.low.values.argmin() < w.high.values.argmax()
    if (s == 1) != bool(naik_dulu):
        return []
    hi, lo = w.high.max(), w.low.min()
    return [hi - r*(hi - lo) if s == 1 else lo + r*(hi - lo) for r in (0.5, 0.618)]

def susun(m, s, tren):
    nama = "BUY LIMIT" if s == 1 else "SELL LIMIT"
    harga = m.close.iloc[-1]
    atr = (m.high - m.low).rolling(14).mean().iloc[-1]
    sumber = {"demand" if s == 1 else "supply": cari_swing(m, s),
              "FVG": cari_fvg(m, s), "Fibonacci": cari_fib(m, s)}
    pilihan = []
    for daftar in sumber.values():
        for x in daftar:
            jarak = s * (harga - x)
            if 30*PIP <= jarak <= 300*PIP:
                cocok = [k for k, v in sumber.items() if any(abs(x - y) <= atr for y in v)]
                pilihan.append((len(cocok), -jarak, x, cocok))
    if not pilihan:
        return f"{nama}: tidak ada zona yang layak."
    skor, _, entry, cocok = max(pilihan, key=lambda p: p[:2])
    searah = tren == ("UPTREND" if s == 1 else "DOWNTREND")
    label = "SEARAH TREN" if searah else "LAWAN TREN, TP1 saja"
    kuat = {1: "lemah", 2: "sedang", 3: "kuat"}[skor]
    return (f"{nama} {entry:.2f} ({label})\nSL: {entry - s*40*PIP:.2f}\n"
            f"TP1: {entry + s*50*PIP:.2f}\nTP2: {entry + s*100*PIP:.2f}\n"
            f"Zona {kuat}: {', '.join(cocok)}")

def rsi_kini(m):
    d = m.close.diff()
    naik = d.clip(lower=0).ewm(alpha=1/14, adjust=False).mean()
    turun = (-d.clip(upper=0)).ewm(alpha=1/14, adjust=False).mean()
    return (100 * naik / (naik + turun)).iloc[-1]

def main():
    now = pd.Timestamp.now(tz="UTC")
    tes = os.environ.get("TES") == "true"
    if not tes and now.minute >= 5:
        return
    m, h1 = ambil("15min", 15), ambil("1h", 60)
    if not tes and (now - m.index[-1] > pd.Timedelta(minutes=30) or dekat_news(now)):
        return
    tren = baca_tren(h1)
    kirim(f"ZONA PENDING XAUUSD (uji coba)\nHarga {m.close.iloc[-1]:.2f}, tren H1 {tren}, RSI M15 {rsi_kini(m):.0f}\n\n"
          f"{susun(m, -1, tren)}\n\n{susun(m, 1, tren)}\n\n"
          "Hapus pending order lama yang belum kena. Berlaku sampai jam berikutnya.")

if __name__ == "__main__":
    main()
