// Tarayıcı içi ölçüm sürücüsü: kurulum gerektirmez. Denemeleri sırayla yürütür,
// her sonucu tarayıcı belleğine (localStorage) yazar; sayfa kapansa bile kaldığı yerden sürer.
const LAMBDA_URL = "https://mlmx2jxbvluljyritxpboudugi0tegvl.lambda-url.eu-north-1.on.aws/";
const BUCKET_URL = "https://bim525-onyukleme-512006802896.s3.eu-north-1.amazonaws.com/audio";
const PREFIX_S = 10, KBPS = 192;
const METHODS = [["M1", 0], ["M2", 4], ["M2", 8], ["M3", 0]];
const SCENARIOS = ["S1", "S2"];
const KEY = "bim525_results";
const SONGS = Array.from({ length: 20 }, (_, i) => `s${String(i + 1).padStart(2, "0")}`);

const $ = (id) => document.getElementById(id);
const log = (s) => { $("log").textContent += s + "\n"; $("log").scrollTop = 1e9; };
const load = () => JSON.parse(localStorage.getItem(KEY) || "[]");
const save = (rows) => localStorage.setItem(KEY, JSON.stringify(rows));

// Sabit tohumlu rastgele sayı üreteci (mulberry32): her profil aynı iş sırasını alır.
function rng(seed) { return () => { seed |= 0; seed = (seed + 0x6D2B79F5) | 0;
  let t = Math.imul(seed ^ (seed >>> 15), 1 | seed); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
  return ((t ^ (t >>> 14)) >>> 0) / 4294967296; }; }

function jobs(profile, reps) {
  const r = rng(525), out = [];
  for (const [method, tau] of METHODS) for (const scenario of SCENARIOS) for (let rep = 0; rep < reps; rep++) {
    const pool = [...SONGS], pick = () => pool.splice(Math.floor(r() * pool.length), 1)[0];
    out.push({ profile, method, tau_s: tau, scenario, rep, cur: pick(), next: pick(), other: pick() });
  }
  for (let i = out.length - 1; i > 0; i--) { const j = Math.floor(r() * (i + 1)); [out[i], out[j]] = [out[j], out[i]]; }
  return out;
}

let running = false;
$("start").onclick = async () => {
  if (running) return;
  running = true; $("start").disabled = true;
  const profile = $("profile").value, reps = +$("reps").value, LISTEN_S = +$("listen").value;
  const list = jobs(profile, reps);
  const done = new Set(load().filter((x) => x.ok).map((x) => `${x.profile}|${x.listen_s}|${x.method}|${x.tau_s}|${x.scenario}|${x.rep}`));
  const ua = navigator.userAgent;
  for (let i = 0; i < list.length; i++) {
    const j = list[i], k = `${j.profile}|${LISTEN_S}|${j.method}|${j.tau_s}|${j.scenario}|${j.rep}`;
    $("prog").style.width = `${(100 * i) / list.length}%`;
    if (done.has(k)) continue;
    $("status").textContent = `${profile} (dinleme ${LISTEN_S} s): ${i + 1}/${list.length} — ${j.method} τ=${j.tau_s}s ${j.scenario}`;
    let res;
    try {
      res = await window.runTrial({ ...j, lambdaUrl: LAMBDA_URL, bucketUrl: BUCKET_URL,
        listen_s: LISTEN_S, prefix_s: PREFIX_S, kbps: KBPS, run: `${profile}-${i}` });
    } catch (e) { res = { ...j, ok: false, error: String(e).slice(0, 200) }; }
    delete res.lambdaUrl; delete res.bucketUrl;
    res.ts = new Date().toISOString(); res.ua = ua;
    const rows = load(); rows.push(res); save(rows);
    log(`${i + 1}/${list.length} ${j.method}(τ=${j.tau_s}) ${j.scenario} başlama=${res.startup_ms?.toFixed(0)} ms ` +
        `boşa=${((res.wasted_bytes || 0) / 1e3).toFixed(0)} KB ${res.ok ? "OK" : "HATA " + res.error}`);
    await new Promise((r) => setTimeout(r, 500));
  }
  $("prog").style.width = "100%";
  $("status").textContent = `${profile} bitti. Başka profil için Geliştirici Araçları'nda hızı değiştirip yeniden Başlat'a bas.`;
  running = false; $("start").disabled = false;
};

$("download").onclick = () => {
  const rows = load();
  if (!rows.length) return alert("Henüz sonuç yok.");
  const cols = [...new Set(rows.flatMap(Object.keys))];
  const esc = (v) => (v == null ? "" : /[",\n]/.test(String(v)) ? `"${String(v).replace(/"/g, '""')}"` : String(v));
  const csv = [cols.join(","), ...rows.map((r) => cols.map((c) => esc(r[c])).join(","))].join("\n");
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([csv], { type: "text/csv" }));
  a.download = `bim525_olcum_${new Date().toISOString().slice(0, 16).replace(/[:T]/g, "-")}.csv`;
  a.click();
};
$("clear").onclick = () => { if (confirm("Tüm kayıtlı sonuçlar silinsin mi?")) { save([]); log("Kayıtlar silindi."); } };
log(`Kayıtlı sonuç: ${load().length}. MSE audio/mpeg: ${window.mseSupported() ? "var" : "YOK"}`);
