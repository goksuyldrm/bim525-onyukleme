// Deney oynatıcısı: Media Source Extensions (MSE) ile S3'ten parça parça (HTTP Range)
// MP3 çalar, ön yükleme kararını buluttaki Lambda servisinden alır ve her şarkı
// geçişini ölçer. Ölçüm betiği (bench/run_bench.py) window.runTrial() fonksiyonunu çağırır.

const CHUNK = 128 * 1024;          // ön yükleme yoksa ilk istekte alınan veri (bayt)
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const now = () => performance.now();

// Range isteğiyle bayt aralığı indirir; okunan baytı canlı sayar, iptal edilebilir.
function rangeFetch(url, start, end, counter, signal) {
  return fetch(url, { headers: { Range: `bytes=${start}-${end}` }, signal, cache: "no-store" })
    .then(async (res) => {
      if (res.status !== 206) throw new Error(`Range desteklenmedi: HTTP ${res.status}`);
      const reader = res.body.getReader();
      const parts = [];
      for (;;) {
        const { done, value } = await reader.read();
        if (done) break;
        parts.push(value);
        if (counter) counter.bytes += value.byteLength;
      }
      const buf = new Uint8Array(parts.reduce((n, p) => n + p.byteLength, 0));
      let o = 0; for (const p of parts) { buf.set(p, o); o += p.byteLength; }
      return buf;
    });
}

function appendBuf(sb, buf) {
  return new Promise((resolve, reject) => {
    sb.addEventListener("updateend", resolve, { once: true });
    sb.addEventListener("error", reject, { once: true });
    sb.appendBuffer(buf);
  });
}

// Bir <audio> öğesini MSE ile hazırlar, verilen ilk veriyi ekler ve çalmaya başlatır.
// 'playing' olayına kadar geçen süreyi döndürür.
async function startPlayback(audio, firstBuf) {
  const ms = new MediaSource();
  audio.src = URL.createObjectURL(ms);
  await new Promise((r) => ms.addEventListener("sourceopen", r, { once: true }));
  const sb = ms.addSourceBuffer("audio/mpeg");
  await appendBuf(sb, firstBuf);
  const playing = new Promise((r) => audio.addEventListener("playing", r, { once: true }));
  await audio.play();
  await playing;
  return sb;
}

// Tek bir deney denemesi.
// cfg: { lambdaUrl, cur, next, other, method, tau_s, listen_s, scenario, prefix_s, kbps, run }
window.runTrial = async function runTrial(cfg) {
  const m = { ...cfg, ok: false };
  const audio = document.getElementById("a");
  audio.muted = true;                                   // ölçüm için ses kapalı

  // 1) Çalan şarkıyı başlat (dinleme süresi + 10 s'lik veri alınır).
  const curUrl = cfg.bucketUrl + `/${cfg.cur}.mp3`;
  const curBytes = Math.round((cfg.kbps * 1000 / 8) * (cfg.listen_s + 10));
  const curBuf = await rangeFetch(curUrl, 0, curBytes - 1);
  await startPlayback(audio, curBuf);
  const tPlay = now();

  // 2) Buluttaki karar servisine sor.
  const q = new URLSearchParams({
    method: cfg.method, next_id: cfg.next, tau_s: cfg.tau_s ?? 0,
    prefix_s: cfg.prefix_s, kbps: cfg.kbps, run: cfg.run ?? "",
    p_hat: cfg.p_hat ?? "", bw_bps: cfg.bw_bps ?? "", rtt_ms: cfg.rtt_ms ?? "",
  });
  const tD = now();
  const dec = await (await fetch(`${cfg.lambdaUrl}?${q}`, { cache: "no-store" })).json();
  m.decision_ms = now() - tD;
  m.server_ms = dec.server_ms;
  m.action = dec.action;
  m.p_star = dec.p_star;

  // 3) Karara göre sıradaki şarkının ilk bölümünü indir.
  const pre = { bytes: 0 };
  const preAbort = new AbortController();
  let preDone = null;                                   // indirme sözü (promise)
  m.prefetch_started_ms = null; m.prefetch_done_ms = null;
  if (dec.action === "prefetch") {
    preDone = (async () => {
      await sleep(dec.delay_ms);
      if (preAbort.signal.aborted) return null;
      m.prefetch_started_ms = now() - tPlay;
      const b = await rangeFetch(dec.next_url, 0, dec.prefix_bytes - 1, pre, preAbort.signal);
      m.prefetch_done_ms = now() - tPlay;
      return b;
    })().catch(() => null);
  }

  // 4) Dinleme süresi dolunca kullanıcı şarkı değiştirir.
  await sleep(Math.max(0, cfg.listen_s * 1000 - (now() - tPlay)));
  const target = cfg.scenario === "S1" ? cfg.next : cfg.other;
  const tClick = now();
  audio.pause();

  let first;
  // Ön yükleme henüz başlamadıysa (τ > dinleme süresi) iptal edilir, normal indirmeye geçilir.
  if (preDone && m.prefetch_started_ms === null) { preAbort.abort(); preDone = null; }
  if (target === cfg.next && preDone) {
    first = await preDone;                              // indirme sürüyorsa bitmesini bekle
    m.used_prefetch = first !== null;
  }
  if (!first) {
    if (preDone && target !== cfg.next) preAbort.abort(); // boşa giden ön yüklemeyi kes
    first = await rangeFetch(cfg.bucketUrl + `/${target}.mp3`, 0, CHUNK - 1);
    m.used_prefetch = false;
  }
  await startPlayback(audio, first);
  m.startup_ms = now() - tClick;

  // 5) Boşa inen veri: hedef sıradaki şarkı değilse ön yüklenen her bayt boşa gitmiştir.
  m.prefetch_bytes = pre.bytes;
  m.wasted_bytes = target === cfg.next ? 0 : pre.bytes;
  audio.pause();
  m.ok = true;
  return m;
};

window.mseSupported = () => window.MediaSource && MediaSource.isTypeSupported("audio/mpeg");
