"""Ölçüm betiği: deney oynatıcısını Chromium'da açar, ağ koşullarını taklit eder
ve her yöntem × senaryo × ağ profili için N tekrar yürütür. Sonuçlar CSV'ye yazılır.

Kullanım:
  python3 run_bench.py --page https://<bucket>.s3.eu-north-1.amazonaws.com/web/player.html \
      --lambda-url https://<id>.lambda-url.eu-north-1.on.aws/ \
      --bucket-url https://<bucket>.s3.eu-north-1.amazonaws.com/audio --reps 20
"""
import argparse, csv, itertools, json, os, random, time
from playwright.sync_api import sync_playwright

# Ağ profilleri (Chrome DevTools Protocol, Network.emulateNetworkConditions).
# İndirme/yükleme bayt/s, gecikme ms. Gerçek bağlantının üstüne eklenir.
PROFILES = {
    "hizli4g": {"down": 9_000_000 / 8, "up": 1_500_000 / 8, "lat": 60},
    "yavas4g": {"down": 1_600_000 / 8, "up": 750_000 / 8, "lat": 150},
    "3g":      {"down": 750_000 / 8,   "up": 250_000 / 8, "lat": 300},
}
METHODS = [("M1", 0), ("M2", 5), ("M2", 10), ("M3", 0)]
SCENARIOS = ["S1", "S2"]

ap = argparse.ArgumentParser()
ap.add_argument("--page", required=True)
ap.add_argument("--lambda-url", required=True)
ap.add_argument("--bucket-url", required=True)
ap.add_argument("--reps", type=int, default=20)
ap.add_argument("--listen-s", type=float, default=15)
ap.add_argument("--prefix-s", type=float, default=10)
ap.add_argument("--kbps", type=int, default=192)
ap.add_argument("--profiles", default=",".join(PROFILES))
ap.add_argument("--out", default="../data/raw_results.csv")
ap.add_argument("--chrome", default=None, help="Chrome yolu (boşsa Playwright Chromium)")
ap.add_argument("--seed", type=int, default=7)
a = ap.parse_args()

songs = [f"s{i:02d}" for i in range(1, 21)]
rng = random.Random(a.seed)
jobs = []
for prof, (meth, tau), scen, rep in itertools.product(
        a.profiles.split(","), METHODS, SCENARIOS, range(a.reps)):
    cur, nxt, oth = rng.sample(songs, 3)
    jobs.append(dict(profile=prof, method=meth, tau_s=tau, scenario=scen, rep=rep,
                     cur=cur, next=nxt, other=oth))
rng.shuffle(jobs)   # sıra etkisini (ısınma, saat dilimi) dağıtmak için karıştır

os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
fields = None
with sync_playwright() as pw, open(a.out, "a", newline="") as fh:
    browser = pw.chromium.launch(
        executable_path=a.chrome, headless=True,
        args=["--autoplay-policy=no-user-gesture-required"])
    for i, j in enumerate(jobs, 1):
        ctx = browser.new_context()
        page = ctx.new_page()
        cdp = ctx.new_cdp_session(page)
        cdp.send("Network.enable")
        cdp.send("Network.setCacheDisabled", {"cacheDisabled": True})
        p = PROFILES[j["profile"]]
        cdp.send("Network.emulateNetworkConditions", {
            "offline": False, "latency": p["lat"],
            "downloadThroughput": p["down"], "uploadThroughput": p["up"]})
        page.goto(a.page)
        if i == 1 and not page.evaluate("window.mseSupported()"):
            raise SystemExit("Bu tarayıcıda MSE audio/mpeg desteklenmiyor; --chrome ile Google Chrome verin.")
        cfg = dict(j, lambdaUrl=a.lambda_url, bucketUrl=a.bucket_url, listen_s=a.listen_s,
                   prefix_s=a.prefix_s, kbps=a.kbps, run=f"{int(time.time())}-{i}")
        t = time.time()
        try:
            res = page.evaluate("cfg => window.runTrial(cfg)", cfg)
        except Exception as e:                       # başarısız deneme de kaydedilir
            res = dict(cfg, ok=False, error=str(e)[:200])
        res["wall_s"] = round(time.time() - t, 2)
        res["ts"] = time.strftime("%Y-%m-%dT%H:%M:%S")
        res.pop("lambdaUrl", None); res.pop("bucketUrl", None)
        if fields is None:
            fields = sorted(set(res) | {"error", "used_prefetch", "prefetch_started_ms",
                                        "prefetch_done_ms", "p_star"})
            if fh.tell() == 0:
                csv.DictWriter(fh, fields).writeheader()
        csv.DictWriter(fh, fields, extrasaction="ignore").writerow(res)
        fh.flush()
        print(f"[{i}/{len(jobs)}] {j['profile']} {j['method']}(τ={j['tau_s']}) {j['scenario']} "
              f"başlama={res.get('startup_ms', float('nan')):.0f} ms boşa={res.get('wasted_bytes', 0)/1e3:.0f} KB "
              f"{'OK' if res.get('ok') else 'HATA ' + res.get('error', '')}")
        ctx.close()
    browser.close()
