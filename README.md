# BIM525 — Bulut Tabanlı Müzik Uygulamasında Ön Yükleme Zamanlaması

Göksu Emine Yıldırım · Ankara Bilim Üniversitesi · BIM525 Bulut Bilişim dönem bildirisi

"Bulut Tabanlı Müzik Uygulamalarında Ön Yükleme Zamanının Şarkı Geçiş Gecikmesine ve Veri Aktarımına Etkisi"
bildirisinin kodu, yapılandırması ve ham ölçümleri.

## Mimari
- **Amazon S3 (eu-north-1, Stockholm):** ses dosyaları (`audio/`) ve deney oynatıcısı (`web/`); HTTP Range ile parça parça indirme.
- **AWS Lambda + Function URL:** ön yükleme karar servisi (`cloud/lambda/index.mjs`).
  Yöntemler: M1 hemen, M2 gecikmeli (τ), M3 ön yüklemesiz, M4 modele dayalı.
- **İstemci:** Media Source Extensions ile çalan web oynatıcı (`client/player.js`) ve ölçüm sayfası (`client/bench.html`).

## Klasörler
| Klasör | İçerik |
|---|---|
| `audio/` | Ses üretme betiği ve 20 dosyanın süre/boyut listesi (`out/manifest.json`) |
| `cloud/` | Lambda kodu, kurulum (`deploy.sh`) ve temizlik (`cleanup.sh`) betikleri |
| `client/` | MSE oynatıcı ve tarayıcı içi ölçüm sayfası |
| `bench/` | Playwright ile otomatik ölçüm ve yerel sınama sunucusu |
| `data/` | Ham ölçümler (`bim525_olcum_*.csv`) ve özet tablolar |
| `analysis/` | Tablo, şekil ve model hesaplarını üreten betikler |
| `figures/` | Bildirideki şekiller |

## Yeniden üretme
1. Ses dosyaları: `python3 audio/generate_audio.py --csv dataset_large.csv --n 20 --kbps 192 --out audio/out`
2. AWS CloudShell'de: `bash cloud/deploy.sh` (bölge eu-north-1)
3. Ölçüm: `client/bench.html` dosyasını Chrome'da açın; DevTools → Network'te önbelleği kapatıp ağ profilini seçin ve Başlat'a basın. Bitince CSV'yi indirin.
4. Çözümleme: `python3 analysis/analyze.py data/*.csv && python3 analysis/make_nums.py data/*.csv && python3 analysis/stats_extra.py data/*.csv`
   (`stats_extra.py`: bootstrap %95 güven aralığı, Cliff δ, Holm düzeltmesi ve ECDF şekli)
5. Temizlik: `bash cloud/cleanup.sh`

Ham veride 795 deneme vardır; 640'ı geçerlidir. Geçersiz 155 deneme tarayıcı sekmesi arka plana geçtiği için düşmüş ve aynı koşullarda tekrarlanmıştır (`ok=false`, `error` sütunu).
