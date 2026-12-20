"""Deney ses dosyalarını üretir.

Şarkı süreleri, bitirme projesindeki dataset_large.csv dosyasının duration_ms
dağılımından sabit tohumla (seed) örneklenir. Ses içeriği sentetiktir (sinüs
akoru + düşük seviyeli gürültü); dosyalar sabit bit hızında (CBR) MP3 olarak
kodlandığı için bayt sayısı içerikten değil, süre ve bit hızından belirlenir.

Kullanım: python3 generate_audio.py --csv dataset_large.csv --n 20 --kbps 192
"""
import argparse, csv, json, os, random, subprocess, statistics

p = argparse.ArgumentParser()
p.add_argument("--csv", required=True)
p.add_argument("--n", type=int, default=20)
p.add_argument("--kbps", type=int, default=192)
p.add_argument("--seed", type=int, default=42)
p.add_argument("--out", default="out")
a = p.parse_args()

durs = []
with open(a.csv, newline="", encoding="utf-8") as f:
    for row in csv.DictReader(f):
        try:
            d = int(float(row["duration_ms"]))
        except (KeyError, ValueError):
            continue
        if 90_000 <= d <= 420_000:          # 1,5–7 dk arası şarkılar
            durs.append(d)

rng = random.Random(a.seed)
sample = rng.sample(durs, a.n)
os.makedirs(a.out, exist_ok=True)
manifest = []
for i, d in enumerate(sample, 1):
    sid = f"s{i:02d}"
    sec = d / 1000
    f1, f2 = 220 * (1 + i % 5 / 10), 330 * (1 + i % 3 / 10)
    path = os.path.join(a.out, f"{sid}.mp3")
    subprocess.run([
        "ffmpeg", "-loglevel", "error", "-y",
        "-f", "lavfi", "-i", f"sine=frequency={f1}:duration={sec}",
        "-f", "lavfi", "-i", f"sine=frequency={f2}:duration={sec}",
        "-f", "lavfi", "-i", f"anoisesrc=color=pink:amplitude=0.05:duration={sec}",
        "-filter_complex", "amix=inputs=3:normalize=0,volume=0.4",
        "-ac", "2", "-ar", "44100", "-c:a", "libmp3lame", "-b:a", f"{a.kbps}k",
        path], check=True)
    manifest.append({"id": sid, "file": f"{sid}.mp3", "duration_ms": d,
                     "bytes": os.path.getsize(path), "kbps": a.kbps})

with open(os.path.join(a.out, "manifest.json"), "w") as f:
    json.dump(manifest, f, indent=1)
print(f"{len(manifest)} dosya; süre ortancası {statistics.median(durs)/1000:.0f} s "
      f"(veri seti, n={len(durs)}); toplam {sum(m['bytes'] for m in manifest)/1e6:.1f} MB")
