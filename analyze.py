"""Hitung reaksi harga setelah rilis news. Semua waktu harus UTC."""
from pathlib import Path
import pandas as pd

HORIZON = {"15m": 15, "1j": 60, "4j": 240}

def muat(path, kolom):
    df = pd.read_csv(path)
    df[kolom] = pd.to_datetime(df[kolom], utc=True)
    return df

def harga_pada(harga, waktu):
    # candle M1: harga "open" pada menit tersebut; None jika data tidak ada
    return harga["open"].get(waktu)

def main():
    news = muat("data/news.csv", "waktu_utc")
    harga = muat("data/harga.csv", "waktu_utc").drop_duplicates("waktu_utc")
    harga = harga.set_index("waktu_utc").sort_index()

    hasil = []
    for n in news.itertuples():
        awal = harga_pada(harga, n.waktu_utc)
        if awal is None or pd.isna(n.aktual) or pd.isna(n.forecast):
            continue
        kejutan = ("di atas" if n.aktual > n.forecast
                   else "di bawah" if n.aktual < n.forecast else "sesuai")
        baris = {"event": n.event, "waktu": n.waktu_utc, "kejutan": kejutan}
        for nama, menit in HORIZON.items():
            akhir = harga_pada(harga, n.waktu_utc + pd.Timedelta(minutes=menit))
            baris[nama] = None if akhir is None else round(akhir - awal, 2)
        hasil.append(baris)

    Path("reports").mkdir(exist_ok=True)
    teks = ["# Reaksi XAUUSD terhadap news", ""]
    if not hasil:
        teks.append("Tidak ada data yang cocok. Cek waktu (UTC) di kedua CSV.")
    else:
        df = pd.DataFrame(hasil)
        df.to_csv("reports/detail.csv", index=False)
        for (event, kejutan), g in df.groupby(["event", "kejutan"]):
            teks.append(f"## {event}: aktual {kejutan} forecast ({len(g)} rilis)")
            for nama in HORIZON:
                x = g[nama].dropna()
                if len(x):
                    teks.append(f"- {nama}: naik {(x > 0).sum()}, turun {(x < 0).sum()}, "
                                f"tetap {(x == 0).sum()}, median {x.median():+.2f} USD")
            teks.append("")
    Path("reports/laporan.md").write_text("\n".join(teks) + "\n", encoding="utf-8")
    print("\n".join(teks))

if __name__ == "__main__":
    main()
