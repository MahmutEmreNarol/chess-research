# 100 takaslık kontrollü pilot raporu

## Veri toplama

TWIC’nin 14 haftalık sayısından 86.886 PGN kaydı tarandı. Zaman kontrolü doğrulanan beş klasik bölümde 903 maç kaydı bulundu. Tata Steel'in sekizinci turundaki 7 mükerrer kayıt çıkarıldı. Grand Swiss'te 54 kayıt iki oyuncu için GM/Elo koşullarını sağlayamadı. Bu beş bölümde tamamlanmamış veya geçersiz maç sayısı 0'dı. Seçilen oyuncu kayıtlarının Elo aralığı 2521–2810 idi.

| Turnuva | Ham maç kaydı | Mükerrer | Uygun tekil maç | Tespit edilen takas | Maç sınırı sonrası havuz | Seçilen maç | Seçilen takas |
|---|---:|---:|---:|---:|---:|---:|---:|
| 88th Tata Steel Masters | 98 | 7 | 91 | 107 | 97 | 19 | 20 |
| 8th Prague Masters 2026 | 45 | 0 | 45 | 56 | 52 | 16 | 20 |
| FIDE Candidates 2026 | 56 | 0 | 56 | 59 | 54 | 16 | 20 |
| FIDE Grand Swiss 2025 | 638 | 0 | 584 | 640 | 595 | 20 | 20 |
| ch-USA 2025 | 66 | 0 | 66 | 70 | 64 | 16 | 20 |
| **Toplam** | 903 | 7 | 842 | 932 | 862 | 87 | 100 |

100 takas 87 maç ve 70 farklı FIDE kimliğinden geldi. Bir maçtan en fazla iki takas alındı. Arşivler aynı sırayla tekrar tarandığında örneklem CSV'si bayt düzeyinde aynıydı. Seçim, motor çalıştırılmadan önce sabitlendi.

Ham PGN `TimeControl` alanı seçilen 100 takasta boştu. Klasik uygunluk, kaynakları belgelenen turnuva bölümü ve ana tur üzerinden doğrulandı. [Veri kaynakları ve indirme özetleri](data_sources.md)

## Kapsam ve sıra denetimi

- 100 A/B çifti ve 99 C hattı ölçüldü. Toplam 299 konumda 10.097 yasal kök hamlesinin tamamı kapsandı. Kalite ölçümü yalnız her konumda kökte hamle sırası gelen oyuncuya aittir.
- C’de rakibin doğrudan fil–at alışına başladığı 6 satır işaretlendi. Takas kimlikleri 25, 49, 52, 55, 96, 99. 81 numaralı takasta A konumunun tek yasal hamlesi 55. Nxe5 olduğundan C alanları boş bırakıldı ve neden `no_non_exchange_move` olarak kaydedildi. Satır A ve B ölçümleriyle sabit örneklemde kaldı.
- 27 otomatik test geçti. İlk YanChen takasının referans perft değerleri, mat ve CP kuralları, kontrol geri alış bayrağı ve ayrı 4 ply Perft değişimleri kapsandı.
- Ölçümden önce belirlenen 10 takas, turnuva başına iki örnekle C→B→A sırasıyla tekrar çalıştırıldı. Sıra etiketi ve süre alanları hariç her alan A→B→C ile bire bir eşleşti. İkinci koşu ayrı bir Stockfish işlemiyle yapıldı.
- Çıktı denetimi donmuş örneklemle eşleşmeyi, yasal SAN/UCI hamleleri ile FEN'leri, MultiPV kök kapsamını, eşik ve payda hesaplarını ve özetteki ayrı A→B ile A→C Perft değişimlerini kontrol etti. Ayrıca 1.196 Perft değeri Stockfish’in ayrı yasal hamle üreticisiyle bire bir eşleşti.

## Hesaplama süresi

A→B→C motor ve ölçüm koşusu **862,42 saniye** sürdü. Takas başına ortanca süre **8,10 saniye**, aralık **0,06–26,56 saniye** oldu. Ters sıra koşusu **73,73 saniye** sürdü ve ana koşunun bir bölümüne eşzamanlı çalıştı. Her motor işlemi bir thread kullandı. Süreler PGN indirme ve hazırlama aşamalarından ayrı ölçüldü.

| Aşama | A→B→C toplamı (sn) |
|---|---:|
| Kontrol hattının oluşturulması | 178,50 |
| 1–4 ply Perft | 288,90 |
| Temel depth-22 değerlendirmesi | 220,53 |
| Kök hamle kalitesi, depth 12 | 174,30 |

## Teslim ve yeniden çalıştırma

`pilot_100.csv` tam ölçümleri ve kök hamlesi ayrıntılarını içerir. `pilot_summary.csv` birincil 4 ply Perft değişimini A→B ve A→C için ayrı gösterir. `pilot_sample.csv` analiz öncesi sabitlenen örneklemdir. Tüm CSV dosyaları UTF-8 kodludur.

Proje dizininde, mevcut sanal ortam ve Stockfish 19 ile yeniden çalıştırma:

```bash
PYTHON=.venv/bin/python
PILOT_WORK=../../work/pilot_reproduction
PILOT_RESULTS="$PILOT_WORK/results"

"$PYTHON" pilot.py download --twic "$PILOT_WORK/twic" --results "$PILOT_RESULTS" --workspace "$PILOT_WORK"
"$PYTHON" pilot.py prepare --twic "$PILOT_WORK/twic" --results "$PILOT_RESULTS" --workspace "$PILOT_WORK"
cmp results/pilot_sample.csv "$PILOT_RESULTS/pilot_sample.csv"
cp results/pilot_protocol.md "$PILOT_RESULTS/pilot_protocol.md"
"$PYTHON" pilot.py analyze --twic "$PILOT_WORK/twic" --results "$PILOT_RESULTS" --workspace "$PILOT_WORK"
"$PYTHON" pilot.py reverse --twic "$PILOT_WORK/twic" --results "$PILOT_RESULTS" --workspace "$PILOT_WORK"
"$PYTHON" -m unittest discover -s tests -v
"$PYTHON" tests/verify_pilot_csv.py "$PILOT_RESULTS" "$PILOT_WORK/pilot_cba.csv" --stockfish /usr/bin/stockfish
```

| Teslim dosyası | SHA-256 |
|---|---|
| `pilot_sample.csv` | `3b46ecbd7e12d97af61b70ad91edc6719c899f30a0ccc70126099e9c9673851b` |
| `pilot_100.csv` | `c3aa023c3bf29f67439de15b7e5ae39e63e0963afaf48a095f823cd0732ff822` |
| `pilot_summary.csv` | `e00335eebf4e3ea89b368e5ed95653cb6503c5642d97076cc2a01f58aa24a92a` |
| `pilot_protocol.md` | `128efa421fcbcdad0d30c521c576e7463edb11627bf15d60a528a664f602dd2c` |
