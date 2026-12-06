# Fil–at takası araştırması

> Fil–at takası iki oyuncunun mevcut ve gelecekteki hamle uzayını nasıl değiştirir ve bu değişim stratejik avantajı ve maç sonuçlarını ne ölçüde açıklar?

Yasal hamle dizileri ve Stockfish'e göre en iyiye yakın seçenekler, fil veren ile at veren için ayrı ayrı ölçüldü. Çalışma 100 takaslık bir pilot ve 842 kaynak maçtan gelen 932 takaslık geniş doğrulamayı içeriyor. [Türkçe proje rehberi](DOKUMANTASYON.md) · [Teknik rapor (PDF)](results/fil_at_takasi_arastirma_raporu.pdf)

## Sonuçlar

- Eşleşen 631 takasta dört yarım hamlelik Perft medyan değişimi −%25,41, takassız geçişte +%1,85 oldu.
- Ağaç küçülürken her iki tarafın kaliteli hamle sayısı bağımsız takaslarda 295/679, eşleşen takaslarda 260/553 ve takassız geçişlerde 120/293 kez arttı.
- İki tarafın seçenek kazancı farkı ile 10 yarım hamle sonraki değerlendirme arasında belirgin bir doğrusal ilişki saptanmadı. Bir ek seçenek başına tahmin +0,21 CP, %95 güven aralığı −2,08 ile +2,12 CP (732 takas, 466 maç). 572 takas Grand Swiss 2025’ten geldi. Maç sonucu incelemeleri keşifseldir.
- Küçük derinlik deneyi, 50 CP kümesine üyeliğin arama bütçesine duyarlı olduğunu gösterdi. Tam iki taraflı kalite ölçümleri ve ana eğim derinlik 12'deki ölçümlere dayanır.

[Birincil CSV](results/validation/primary_analysis.csv) · [Geniş doğrulama raporu](results/validation/validation_report.md) · [Derinlik deneyi](results/depth_stability/report.md)

## Depoyu doğrula

Python 3.10+ ile sanal ortamda bağımlılıkları kurun.

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
```

Yayımlanan protokol parmak izlerini ve otomatik testleri tek komutla doğrulayın.

```bash
bash reproduce.sh
```

## YanChen doğrulamasını çalıştırma

Stockfish 19 ve açılmış TWIC 1600 PGN dosyasıyla dört takaslık referans deneyi iki konum sırasıyla yeniden çalıştırılır. Yayımlanan CSV'ler korunur ve yeni dosyalar geçici bir dizine yazılır.

```bash
bash reproduce.sh yancheng /path/to/twic1600.pgn /path/to/stockfish
```

[TWIC 1600](https://theweekinchess.com/html/twic1600.html)

## Geniş doğrulamayı yeniden çalıştırma

Bu komut, arşivi indirerek geniş doğrulamanın eşleştirme, motor ölçümü ve analiz aşamalarını ayrı bir çalışma dizininde çalıştırır. Sabit pilotun yayımlanan ölçümleri bu aşamanın girdisidir. Aynı çalışma diziniyle kesintiden sonra devam edilebilir. Motor çalıştırılabilir dosyası kayıtlı SHA-256 ile eşleşmelidir. Varsayılan dört motor sürecinin her biri 512 MB hash ve tek thread kullanır.

```bash
bash reproduce.sh validation ./work/reproduction /path/to/stockfish 4
```

[Arşiv ve zaman kontrolü kaynakları](results/data_sources.md) · [Protokol](results/validation/validation_protocol.md) · [Protokol parmak izleri](results/protocol_sha256.txt)

## Lisans ve katkı

Proje kodu [MIT](LICENSE) lisanslıdır. Ham TWIC PGN arşivleri ve Stockfish dağıtımı bu depoda yer almaz. Üçüncü taraf kaynaklar kendi koşullarına tabidir. Araştırma tasarımı ve analiz kararları Mahmut Emre Narol'a aittir. Kod üretimi ve düzenlemesinde OpenAI Codex kullanıldı. Uygulama otomatik testler, Perft çapraz kontrolleri ve ayrı motor süreçlerindeki ters sıra koşularıyla denetlendi.

## Örneklem

`--event` tam PGN `Event` adını kabul eder ve birden fazla turnuva için tekrarlanabilir. `--min-elo` ve `--title` her iki oyuncuya uygulanır. `--time-class` bir veya daha fazla zaman sınıfı seçer. PGN varsayılan olarak `utf-8-sig` kodlamasıyla okunur.

Geçerli bir hamle metni sonuç işareti olan tamamlanmış maçlar alınır. `Result` etiketi varsa işaretle eşleşmesi gerekir. Bir maçtaki uygun takas sayısı `--max-exchanges-per-game` sınırını aşarsa `--seed` ile başlatılan üreteç, yerine koymadan örnekler. Seçilen takaslar maçtaki hamle sırasıyla yazılır. Varsayılan sınır 2, tohum 0'dır. Aynı Python sürümü, girdi dosyaları, dosya sırası ve filtrelerle örnekleme tekrarlanabilir.

`--classical-allowlist DOSYA` için dış kaynaktan doğruladığınız her klasik turnuvanın tam `Event` adını UTF-8 dosyasına bir satır olarak yazın. Boş satırlar ve `#` ile başlayan açıklamalar atlanır. Hızlı format belirten adlar ve sayısal olarak Rapid veya Blitz sınıfına giren maçlar listede olsalar da elenir. Listeden seçilen bir maçta zaman kontrolü bilgisi eksikse `time_class=unknown` korunur ve seçim kaynağı `classical_allowlisted=True` olarak görünür. `--time-class classical` ayrıca verilirse yalnızca PGN zaman kontrolü klasik sınıfa giren maçlar alınır.

Sayısal `TimeControl` biçimlerinde oyuncu başına 60 hamlede kullanılabilir süre esas alınır. En çok 10 dakika `blitz`, 10 dakikadan fazla ve 60 dakikadan az `rapid`, en az 60 dakika `classical` grubuna girer. Turnuva adı hızlı bir format bildirirken sayısal kontrol klasik aralıktaysa veya zaman kontrolü eksik ya da desteklenmiyorsa sınıf `unknown` kalır. [FIDE Satranç Kuralları, Ek A ve B](https://handbook.fide.com/chapter/e012023)

## Konumlar ve katman ölçümleri

- **A / `before`.** Gerçek ilk alıştan hemen önceki FEN. PGN ana hattında bir fil rakibin atını veya bir at rakibin filini alır. Rakip hemen sonraki yarım hamlede aynı karede ilk taşı geri alır. Geri alan taş herhangi bir tür olabilir.
- **B / `after`.** Gerçek geri alışın hemen sonrasındaki FEN.
- **C / `control`.** A'dan tüm doğrudan fil–at ve at–fil alışları kök adaylarından çıkarılır. Stockfish kalan adaylar arasından derinlik 22'de bir hamle, ara FEN'den aynı ayarlarla rakibin en iyi cevabını seçer. İki hamle SAN ve UCI olarak, ara konum ve son konum FEN olarak kaydedilir. İki yarım hamle tamamlanamadığında `control_status` nedeni belirtir ve C ölçüm alanları boş kalır. İlk hamle bulunmuşsa ara FEN korunur.
- **Perft ve ortalama dallanma.** Her FEN için 1–4 yarım hamlelik yasal diziler sayılır. Aynı konuma ulaşan farklı diziler ayrı sayılır. N katmanındaki ortalama, N uzunluğundaki dizi sayısının N−1 uzunluğundaki dizi sayısına bölümüdür. Kökün paydası 1'dir. Mat ve pat düğümleri sıfır yasal hamleyle ortalamaya katılır. Düğümsüz katmanın ortalaması ve sıfır başlangıç değerinden yüzde değişim boş kalır. `turn_N` A ve B'deki, `turn_control_N` C'deki sırayı gösterir. Katmanlar ayrı kaydedilir.
- **Temel motor değerlendirmesi.** Her FEN beyaz açısından, tek thread, 512 MB hash ve hedef derinlik 22 ile değerlendirilir. Ulaşılan derinlik ve en iyi hamle de yazılır. Her bağımsız arama öncesinde `Clear Hash` ve `ucinewgame` uygulanır. Konumlar FEN üzerinden, önceki maç geçmişi taşınmadan analiz edilir. A/B/C ölçüm sırası değiştirildiğinde C kontrol hattı yine ölçümlerden önce hazırlanır.

`source_pgn`, `game_index` ve 1 tabanlı `ply` takası kaynak maçın ana hattına bağlar. `initiator`, `bishop_side` ve `knight_side` sırasıyla başlatan, filini veren ve atını veren renklerdir. Eksik meta veri alanları CSV'de boş kalır. Tek motor kontrol hattıyla karşılaştırma betimseldir. Nedensel yorum için seçim etkilerinin ve alternatif oyun dizilerinin ayrıca değerlendirilmesi gerekir.

## Kök hamle kalitesi

Her konum yalnızca kökte hamlesi gelen oyuncu açısından, bağımsız bir MultiPV aramasıyla değerlendirilir. `--quality-depth` tüm konumlara uygulanır ve varsayılanı 12 ply'dir. Motor ve sıfırlama ayarları temel değerlendirmeyle ortaktır. MultiPV sayısı konumdaki yasal hamle sayısına eşittir. Hedef derinlikte tüm yasal hamlelerin birer kesin skoru yoksa koşu hata verir. Yasal hamlesi olmayan kökte toplam ve eşik sayıları sıfır, oranlar ve ulaşılan kalite derinliği boştur.

En iyi hamle dâhil olmak üzere en iyi skordan en fazla **50 CP** düşük skor alan hamleler birincil ölçümdür. **25** ve **100 CP** duyarlılık eşikleridir. Her eşik için kapsanan hamle sayısı ve bütün yasal hamlelere oranı yazılır. `*_quality_moves` CSV hücresindeki JSON dizisi her kök hamlesi için SAN, UCI, kök oyuncusuna göre skor ve varsa CP kaybını taşır. `*_quality_best_uci` aynı kalite aramasının en iyi hamlesidir. Eşit skorda UCI alfabetik sırası kullanılır.

**Mat kuralı.** Kazandıran matlar bütün CP skorlarının, CP skorları bütün kaybettiren matların üstündedir. En hızlı kazanç ve en geç kayıp tercih edilir. Sayısal CP kaybı ancak iki skor da CP ise hesaplanır. Mat karşılaştırmalarında CP kaybı boştur. En iyi skor matsa yalnızca aynı yönde ve aynı mesafede mat veren hamleler üç eşikte de yer alır. En iyi skor CP ise mat skorlu hamleler eşik toplamlarına girmez. Matlar da oran paydasındaki yasal hamle sayısına dâhildir.

## Dört takasın sonuçları

TWIC 1600'de taranan 8.895 maçtan mevcut turnuva, GM ve en az 2500 Elo filtreleriyle dört tamamlanmış maç seçildi. İki maçta dört takas bulundu. YanChen seçimi tam turnuva adıyla yapıldı. PGN'de `TimeControl` bulunmadığı için dört takasın zaman sınıfı `unknown` olarak kaldı.

| Gerçek takas | C hamleleri | C perft 1–4 | C, beyaz CP | 50 CP A | 50 CP B | 50 CP C | Takas analizi |
|---|---|---|---:|---:|---:|---:|---:|
| 12… Nxc4 Nxc4 | Bd6 Bb3 | 34 / 1251 / 44515 / 1705947 | +17 | 6/36 (%16,7) | 5/35 (%14,3) | 3/34 (%8,8) | 8,65 sn |
| 22. Nxe7+ Nxe7 | Nce3 Kh8 | 46 / 1713 / 78026 / 2988544 | +4 | 5/51 (%9,8) | 7/44 (%15,9) | 13/46 (%28,3) | 8,66 sn |
| 14. Bxc6 bxc6 | a3 dxc3 | 44 / 1852 / 80787 / 3482385 | −49 | 1/46 (%2,2) | 2/40 (%5,0) | 1/44 (%2,3) | 9,40 sn |
| 19… Bxc5 bxc5 | Bd6 Nxd7 | 37 / 1920 / 62822 / 3161774 | +300 | 1/26 (%3,8) | 2/31 (%6,5) | 2/37 (%5,4) | 6,49 sn |

ABC koşusu PGN taraması dâhil 41,33 saniye, CBA koşusu 41,25 saniye sürdü. ABC'de dört takasın ölçüm süresi toplam 33,19 saniyeydi. Perft 15,15 saniye, temel değerlendirme 7,12 saniye, kök kalitesi 6,08 saniye ve kontrol hatlarının kurulması 4,83 saniye aldı. Aşama süreleri CSV'de saniye cinsinden yer alır.

## Regresyon ve sıra denetimi

Bu aşamada 24 otomatik test geçti. Önceki CSV'deki tüm alanlar, A/B için toplam 32 perft değeri dâhil, bire bir eşleşti. İlk takasın perft dizileri A'da `36, 1252, 46732, 1733775`, B'de `35, 1465, 54484, 2242374` olarak doğrulandı. Çıktı denetimi 12 konumdaki 470 yasal kök hamlesini, eşik sayılarını ve kontrol hattı FEN'lerini doğruladı. ABC ve CBA koşularında analiz sırası ve ölçüm süreleri dışındaki bütün CSV alanları eşleşti.
