// Yerel kuru çalıştırma (dry run) için: S3'ü ve Lambda Function URL'ini taklit eder.
// Gerçek ölçümler AWS üzerinde yapılır; bu sunucu yalnızca kodun doğruluğunu sınamak içindir.
//   node local_server.mjs  → http://localhost:8787/web/player.html
import http from "node:http";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
process.env.BUCKET_URL = "http://localhost:8787/audio";
const { handler } = await import(path.join(root, "cloud/lambda/index.mjs"));

const types = { ".html": "text/html", ".js": "text/javascript", ".mp3": "audio/mpeg", ".json": "application/json" };

http.createServer(async (req, res) => {
  const u = new URL(req.url, "http://x");
  res.setHeader("Access-Control-Allow-Origin", "*");
  res.setHeader("Access-Control-Allow-Headers", "*");
  res.setHeader("Access-Control-Expose-Headers", "Content-Range, Content-Length");
  if (req.method === "OPTIONS") return res.end();
  if (u.pathname === "/decide") {
    const out = await handler({ queryStringParameters: Object.fromEntries(u.searchParams) });
    res.writeHead(out.statusCode, out.headers); return res.end(out.body);
  }
  const map = u.pathname.startsWith("/audio/") ? path.join(root, "audio/out", u.pathname.slice(7))
            : u.pathname.startsWith("/web/") ? path.join(root, "client", u.pathname.slice(5)) : null;
  if (!map || !fs.existsSync(map)) { res.writeHead(404); return res.end(); }
  const size = fs.statSync(map).size;
  const m = /bytes=(\d+)-(\d*)/.exec(req.headers.range ?? "");
  res.setHeader("Content-Type", types[path.extname(map)] ?? "application/octet-stream");
  res.setHeader("Accept-Ranges", "bytes");
  if (!m) { res.writeHead(200, { "Content-Length": size }); return fs.createReadStream(map).pipe(res); }
  const s = Number(m[1]), e = Math.min(m[2] ? Number(m[2]) : size - 1, size - 1);
  res.writeHead(206, { "Content-Range": `bytes ${s}-${e}/${size}`, "Content-Length": e - s + 1 });
  fs.createReadStream(map, { start: s, end: e }).pipe(res);
}).listen(8787, () => console.log("http://localhost:8787/web/player.html"));
