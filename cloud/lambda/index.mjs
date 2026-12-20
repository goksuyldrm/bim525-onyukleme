// Ön yükleme karar servisi (AWS Lambda, Node.js 22, Function URL ile çağrılır).
//
// İstemci bir şarkı çalmaya başladığında bu servise sorar:
//   "Sıradaki şarkının ilk bölümünü ne zaman indireyim?"
// Servis yönteme göre karar verir ve sıradaki şarkının S3 adresini döndürür.
//
//   M1  hemen ön yükleme          → delay_ms = 0
//   M2  gecikmeli ön yükleme      → delay_ms = tau_s * 1000
//   M3  ön yüklemesiz             → action = "none"
//   M4  modele dayalı (önerilen)  → p_hat >= p* ise hemen, değilse yok
//
// Model (bildirideki Bölüm III):
//   P   = ön yüklenen bölümün boyutu (bayt) = kbps*1000/8 * prefix_s
//   dT  = ön yüklemenin kazandırdığı beklenen süre (ms) = rtt_ms + P_start/bw
//   lam = 1 MB boşa indirmenin ms cinsinden karşılığı (ağırlık)
//   p*  = lam*P_MB / (dT + lam*P_MB)
//   Sıradaki şarkıya geçme olasılığı p_hat >= p* ise ön yükleme kârlıdır.

const BUCKET_URL = process.env.BUCKET_URL;            // https://<bucket>.s3.eu-central-1.amazonaws.com/audio
const LAMBDA_MS_PER_MB = Number(process.env.LAMBDA_MS_PER_MB ?? 200);

const json = (code, body) => ({
  statusCode: code,
  headers: { "content-type": "application/json" },
  body: JSON.stringify(body),
});

export const handler = async (event) => {
  const t0 = Date.now();
  let q = event.queryStringParameters ?? {};
  if (event.body) {
    try { q = { ...q, ...JSON.parse(event.isBase64Encoded ? Buffer.from(event.body, "base64").toString() : event.body) }; }
    catch { return json(400, { error: "gövde JSON değil" }); }
  }

  const method = String(q.method ?? "M1").toUpperCase();
  const next = String(q.next_id ?? "");
  if (!/^s\d{2}$/.test(next)) return json(400, { error: "next_id gerekli (örn. s02)" });

  const kbps = Number(q.kbps ?? 192);
  const prefixS = Number(q.prefix_s ?? 10);
  const prefixBytes = Math.round((kbps * 1000) / 8 * prefixS);

  let action = "prefetch", delayMs = 0, pStar = null;
  if (method === "M2") delayMs = Math.max(0, Number(q.tau_s ?? 10) * 1000);
  else if (method === "M3") action = "none";
  else if (method === "M4") {
    const pHat = Number(q.p_hat ?? 0.5);
    const bw = Math.max(1, Number(q.bw_bps ?? 1e6));         // bayt/s
    const rtt = Number(q.rtt_ms ?? 100);
    const startBytes = Number(q.start_bytes ?? 64 * 1024);    // çalmaya başlamak için gereken veri
    const dT = rtt + (startBytes / bw) * 1000;
    const pMB = prefixBytes / 1e6;
    pStar = (LAMBDA_MS_PER_MB * pMB) / (dT + LAMBDA_MS_PER_MB * pMB);
    if (pHat < pStar) action = "none";
  } else if (method !== "M1") return json(400, { error: "method M1–M4 olmalı" });

  const out = {
    method, action, delay_ms: delayMs,
    next_id: next, next_url: `${BUCKET_URL}/${next}.mp3`,
    prefix_bytes: prefixBytes, p_star: pStar,
    server_ms: Date.now() - t0,
  };
  console.log(JSON.stringify({ log: "decision", ...out, run: q.run ?? null }));
  return json(200, out);
};
