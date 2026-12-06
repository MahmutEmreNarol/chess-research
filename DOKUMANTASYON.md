# Fil–at takası iki oyuncunun mevcut ve gelecekteki hamle uzayını nasıl değiştirir ve bu değişim stratejik avantajı ve maç sonuçlarını ne ölçüde açıklar?

Çalışma bu sorudan doğdu. Bir oyuncu filini rakibin atıyla değiştiğinde tahtadan iki taş kalkar. Peki filini veren ve atını veren oyuncunun hemen oynayabileceği hamleler ile sonraki hamlelerde önüne çıkabilecek seçenekler nasıl değişir? Bu değişim, tahtadaki üstünlük veya maçın sonucu hakkında ne kadar bilgi verir?

Bu soruyu ölçülebilir hâle getirmek için **yasal hamle dizilerini** ve **Stockfish’e göre en iyi hamleye yakın seçenekleri** iki taraf için ayrı ayrı sayıyoruz. Yasal dizileri dört yarım hamleye kadar, motorun kaliteli saydığı seçenekleri ise mevcut konumda ve her yasal ilk hamleden sonra ölçüyoruz. Konumsal üstünlüğü incelemek için Stockfish değerlendirmesini gösterge olarak kullanıyoruz. Galibiyet, beraberlik ve mağlubiyetle ilişkileri pilotta keşifsel olarak inceliyoruz. Geniş doğrulamanın ana testi, seçenek değişiminin gerçek maç devamında on yarım hamle sonraki motor değerlendirmesi değişimiyle ilişkisine odaklanıyor.

**Kısa cevap.** Yeni maç grubunda dört yarım hamlelik oyun ağacı 770 takasın 679’unda küçüldü. Bu 679 takasın 295’inde iki oyuncunun da motor eşiği içindeki seçenek sayısı arttı. Yasal dizilerin sayısı azalırken işe yarar görünen seçenekler artabiliyor. Benzer örüntü takassız geçişlerde de görüldü. Ayrıca kısa vadeli motor değerlendirmesini öngören belirgin bir ilişki saptanmadı. [Geniş doğrulama raporu](results/validation/validation_report.md)

## 1. Bir takas nasıl bulunuyor?

Satrançta fil çapraz gider, at L biçiminde sıçrar. Bu çalışmada bir fil rakibin atını veya bir at rakibin filini almalı ve rakip **hemen sonraki hamlede aynı karede** ilk alan taşı geri almalı. Geri alan taş piyon veya başka bir taş olabilir. Örneğin `Bxc6 bxc6`, beyaz filin c6’daki siyah atı aldığı bir konumda, siyah piyonun aynı karede geri almasıyla tamamlanır. Satranç gösterimindeki `x` alma işaretidir. Geri alış gecikirse bu proje o diziyi doğrudan takas olarak kaydetmez.

Her takasta beyaz ve siyah oyuncu, takası başlatan taraf, filini veren taraf ve atını veren taraf ayrı alanlardır. Örnekte beyaz hem başlatan hem fil veren taraftır. İlk alan taş bir at olduğunda başlatan taraf atını verir.

Oyunlar **PGN** adı verilen metin dosyalarından okunur. PGN maçın hamlelerini ve varsa oyuncu, turnuva, tarih, sonuç gibi bilgileri içerir. **FEN** ise tek bir konumun anlık kaydıdır. Taşların yerlerini, hamle sırasını ve rok hakkı gibi yasal hamleleri etkileyen bilgileri taşır. Küçük doğrulama koşusundan sonraki pilot ve geniş doğrulama, iki oyuncusu da GM olan, her iki Elo puanı en az 2500 olan tamamlanmış maçları kullanır. Turnuvaların klasik zaman kontrolü kaynaklarla doğrulanır. Hızlı formatlar dışarıda bırakılır, tekrar maçlar ayıklanır ve PGN’deki eksik zaman kontrolü alanı eksik olarak korunur. [TWIC veri kaynakları ve turnuva doğrulamaları](results/data_sources.md)

## 2. Araştırma neyi karşılaştırıyor?

Bir **yarım hamle** (`ply`) tek oyuncunun yaptığı bir hamledir. Beyazın hamlesi ve siyahın yanıtı iki ply eder.

| Konum | Nasıl oluşuyor? |
| --- | --- |
| **A** | Doğrudan alıştan hemen önceki gerçek konum. |
| **B** | Gerçek alış ve hemen ardından gelen geri alıştan sonraki konum. |
| **C** | A’dan doğrudan fil–at alışı yapmayan en iyi yasal motor hamlesi ve motorun en iyi cevabından sonraki konum. |

B ve C iki hamleyle oluştuğu için üç konumda sıra aynı oyuncudadır. C kurulamıyorsa alanları boş kalır. C’de rakibin kendi cevabında doğrudan fil–at alışı yaptığı durumlar ayrıca işaretlenir. İki taraflı pilot bu durumları çıkararak da karşılaştırmayı tekrarlar. [İki taraflı pilot protokolü](results/pilot_bilateral_protocol.md)

**Geniş doğrulamadaki takassız kontrol** başka bir karşılaştırmadır. Motorun ürettiği C hattı yerine arşivde gerçekten oynanmış, takas içermeyen iki hamlelik bir geçiş kullanılır. Adaylar maç evresi, taş dağılımı, Elo ve başlangıçtaki seçenekler gibi ölçülebilen özellikler üzerinden eşleştirilir. Eşleşme bulunamazsa kayıt eksik kalır. Bu tasarım gözlenen başlangıç farklarını azaltır. Açılış planı veya oyuncunun niyeti gibi kayda geçmemiş etkenler iki grupta farklı olabilir. [Geniş doğrulama protokolü](results/validation/validation_protocol.md)

## 3. İki tür hamle uzayı nasıl ölçülüyor?

### Yasal hamleler ve Perft

`P(d)`, bir konumdan başlayıp tam `d` yarım hamle süren bütün yasal hamle dizilerinin sayısıdır. İki farklı dizi aynı son konuma ulaşırsa ikisi de sayılır. Proje 1, 2, 3 ve 4 ply için bu sayıyı hesaplar.

Örneğin bir oyuncunun iki yasal ilk hamlesi olduğunu düşünelim. Rakip ilkine üç, ikincisine beş farklı biçimde cevap verebiliyorsa `P(1) = 2`, `P(2) = 8` ve ikinci katmandaki ortalama cevap sayısı `8 / 2 = 4` olur. Genel kural `M(d) = P(d) / P(d−1)`, başlangıçta `P(0) = 1`. Her yol sayıldığı için, bir konuma birden çok yoldan ulaşılması o konumu hesapta daha fazla ağırlıklandırır.

1. ve 3. katman takası başlatan oyuncuya, 2. ve 4. katman rakibine aittir. Sonuçlar oyuncunun verdiği taşa göre de etiketlenir. Katman değerleri ve yüzde değişimleri ayrı saklanır. Yüzde değişimi `100 × (sonra − önce) / önce` olarak hesaplanır. Başlangıç değeri sıfırsa yüzde boş kalır, mutlak fark yazılır.

### Motora göre kaliteli hamleler

Stockfish her yasal hamle için bir skor üretir. Skor hamlesi gelen oyuncunun bakış açısına çevrilir. **Centipawn (CP)** motorun değerlendirme ölçeğidir. Ölçekte 100 CP bir piyon birimidir. Bu değer, alınmış taş sayısını ya da doğrudan galibiyet olasılığını göstermez.

Örneğin oyuncu açısından en iyi hamle +40 CP, iki başka hamle +15 ve −20 CP almış olsun. En iyiye göre kayıpları 0, 25 ve 60 CP’dir. Bu üç hamle dışında seçenek yoksa **50 CP eşiğinde üç hamlenin ikisi** kaliteli sayılır. 25 CP eşiğinde yine iki, 100 CP eşiğinde üç hamle sayılır. Eşiğe tam eşit hamleler dâhildir. Burada kalite, seçilen motor ve arama bütçesine göre en iyiye yakınlık anlamına gelir.

Motorun `MultiPV` ayarı her yasal hamle için ayrı bir aday çizgisi üretir. Kod bütün yasal kök hamlelerinin istenen derinlikte birer kesin skorla kapsandığını kontrol eder. Mat skorları CP’ye çevrilmez. Kazandıran mat sayısal skorun üstünde, kaybettiren mat altında sıralanır. En iyi skor matsa yalnız aynı yönde ve aynı uzaklıktaki matlar eşik içinde sayılır. [Kök kalite yöntemi ve mat kuralı](README.md#kök-hamle-kalitesi)

### Rakibin seçenekleri neden koşullu?

Rakip konumda henüz sırada olmadığı için önce listedeki her yasal ilk hamle tahtaya gerçekten uygulanır. Ardından o hamlenin oluşturduğu konumda rakibin bütün yasal cevapları değerlendirilir. Birincil ölçümde her ilk hamle eşit ağırlıktadır. Ayrıca yalnız 50 CP içinde kalan ilk hamlelerden sonraki cevaplar ve en iyi ilk hamleden sonraki cevaplar ayrı özetlenir. Bunlar oyuncuların ilk hamleleri gerçekte hangi sıklıkta oynadığını modellemez.

İki dalda sırasıyla 1/2 ve 2/8 cevap kaliteli ise eşit ağırlıklı ortalama oran `(%50 + %25) / 2 = %37,5` olur. Yasal cevabı olmayan bir dal hamle sayısı ortalamasına sıfırla girer. Oranı tanımsızdır ve oran ortalamasına girmez. Başlatanın sayısı doğrudan, rakibinki ise ilk hamleye koşullu ölçülür. Bu yüzden fil veren ile at veren arasındaki fark, ölçümdeki bu rol ayrımıyla birlikte okunur. Rakibin kalitesi ikinci katmanda ölçülür. Dördüncü katman için Perft ve dallanma vardır. [İki taraflı pilot raporu](results/pilot_100_bilateral_report.md)

## 4. Sonuçları nasıl okumalıyım?

- **Önce ölçümün çalıştığı kontrol edildi.** YanChen turnuvasındaki dört takasın ilkinde, 4 ply Perft takas öncesi 1.733.775, sonrası 2.242.374 çıktı. Değerler önceki hesapla aynıdır. Bu takasta ağaç büyüdü. [Dört takasın doğrulaması](README.md#dört-takasın-sonuçları)
- **Pilot 87 maçtaki 100 takası kullandı.** Maç başına en fazla iki takas alındı. Tohum 42 ile örneklem motor ve Perft sonuçlarından önce sabitlendi. Aynı örneklem daha sonra iki tarafın kaliteli hamle seçeneklerini ölçmek için kullanıldı. [Pilot örneklemi](results/pilot_sample.csv) · [Pilot protokolü](results/pilot_protocol.md)
- **Geniş doğrulama 842 kaynak maçtaki 932 takası ölçtü.** Bunların 770’i pilot maçlarından ayrı 479 maçtan geldi. Bu grupta uygun takassız kontrolü bulunan 631 takas vardı. Dört ply Perft’in medyan değişimi takasta **−%25,41**, takassız kontrol geçişlerinde **+%1,85** idi. Medyan, sıralanan değerlerin ortasındaki değerdir. [Geniş doğrulama raporu](results/validation/validation_report.md)
- **Ana test gerçek maç devamına baktı.** 732 takasta geri alıştan sonraki 10 yarım hamle ve iki sayısal motor skoru karşılaştırılabildi. Fil verenin net seçenek artışının at verene göre bir hamle daha fazla olması başına tahmin **+0,21 CP** oldu. Maç düzeyinde hesaplanan %95 güven aralığı **−2,08 ile +2,12 CP** idi. Aralık hem küçük negatif hem küçük pozitif ilişkilerle uyumlu. Tam takip penceresine ulaşmayan 38 takas bu teste girmedi. [Birincil analiz tablosu](results/validation/primary_analysis.csv)

Sonuçlar seçilen klasik GM maçlarını, iki yarım hamlelik takas tanımını ve sabit motor bütçesini kapsar. Takaslar oyuncuların kendi seçimleridir. Bu tasarım tek başına takasın bir değişime neden olduğunu veya bir oyuncuya stratejik üstünlük sağladığını göstermez. Gerçek maç sonuçlarıyla yapılan karşılaştırmalar keşifsel olarak raporlanır. Aynı maçtan gelen birden çok takas için maç düzeyindeki bağımlılık hesaba katılır. [İki taraflı korelasyonlar](results/pilot_100_bilateral_correlations.csv) · [Gerçek maç devamı raporu](results/continuation_report.md)

## 5. Kendi bilgisayarında dene

Terminali PyCharm’daki proje klasöründe aç. Aşağıdaki komutlar Linux ve Bash içindir. Python 3.10 veya üzeri gerekir. Birim testleri Stockfish veya TWIC arşivi indirmeden çalışır.

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m unittest discover -s tests -v
```

Dört takaslık örneği çalıştırmak için Stockfish 19’u kur ve TWIC 1600’ün PGN arşivini aç. Aşağıdaki `PGN` değerini çıkardığın dosyanın, `STOCKFISH` değerini motorun gerçek yoluyla değiştir. Komut yeni bir geçici klasöre CSV yazar. [TWIC 1600 arşiv sayfası](https://theweekinchess.com/html/twic1600.html)

```bash
PGN=/tam/yol/twic1600.pgn
STOCKFISH=/usr/bin/stockfish
DEMO_DIR=$(mktemp -d)

.venv/bin/python research.py "$PGN" \
  --event 'CHN YanChen GM Classical' --min-elo 2500 --title GM \
  --encoding latin-1 --stockfish "$STOCKFISH" \
  --max-exchanges-per-game 2 --seed 42 --quality-depth 12 \
  --output "$DEMO_DIR/yancheng_demo.csv"

printf '%s\n' "$DEMO_DIR/yancheng_demo.csv"
```

Beklenen çıktı başlığın altında dört takas satırıdır. İlk satırın 1–4 ply Perft dizisi A için `36, 1252, 46732, 1733775`, B için `35, 1465, 54484, 2242374` olmalıdır. Bu koşu kök kalite ölçümünü gösterir. Rakibin bütün dallarının ölçümleri iki taraflı analiz aşamasında üretilir.

**Tam deneyi yeniden üretmek için** arşiv sayılarını, dosya SHA-256 özetlerini ve turnuva doğrulamalarını veri kaynaklarından al. Pilot, iki taraflı analiz, maç devamı ve geniş doğrulama raporlarındaki sıra ile ilerle. Yayınlanmış CSV’leri korumak için tam çalıştırmayı proje kopyasında yap. Geniş doğrulamada ilk aday taraması yaklaşık 21 dakika, tam ölçüm yaklaşık 221 dakika sürdü. Motor işçisi sayısı arttıkça bellek gereksinimi de artar. Süre bilgisayara ve eşzamanlı işçi sayısına bağlıdır. [Veri kaynakları](results/data_sources.md) · [Pilot raporu](results/pilot_report.md) · [İki taraflı rapor](results/pilot_100_bilateral_report.md) · [Maç devamı raporu](results/continuation_report.md) · [Geniş doğrulama komutları](results/validation/validation_report.md#yeniden-çalıştırma)

Her Stockfish süreci 1 iş parçacığı ve 512 MB hash kullanır. Konum değerlendirmesi depth 22, bütün yasal hamleleri kapsayan kalite araması depth 12’dir. Bağımsız aramalarda `Clear Hash` ve `ucinewgame` uygulanır. Motor tam FEN’i alır. Tekrar geçmişinin tamamı bu aramalara taşınmaz. Aynı motor yapısını doğrulamak için yürütülebilir dosyanın SHA-256 özetini protokolle karşılaştır. Analiz sırası ters çevrilerek skorların tutarlılığı ve önceki Perft değerleri ayrıca denetlendi. [Motor tekrarlanabilirlik protokolü](results/pilot_bilateral_protocol.md)

## 6. İlgilendiğin dosyadan başla

| Amacın | Dosya |
| --- | --- |
| Takas tespitini, Perft’i ve motor ölçümünü koddan takip etmek | [research.py](research.py) |
| Rakibin gerçek yasal devamlarının nasıl üretildiğini görmek | [bilateral.py](bilateral.py) |
| 100 takasın sade özetini okumak | [pilot_summary.csv](results/pilot_summary.csv) |
| Her A/B/C kök hamlesinin ardından rakibin ölçümlerini görmek | [pilot_100_bilateral_branches.csv](results/pilot_100_bilateral_branches.csv) |
| 932 takasın hangi maç ve konumdan geldiğini izlemek | [sample_manifest.csv](results/validation/sample_manifest.csv) |
| Takasların hangi takassız geçişlerle ve ne ölçüde eşleştiğini görmek | [matched_controls.csv](results/validation/matched_controls.csv) · [matching_balance.csv](results/validation/matching_balance.csv) |
| Tek tek takasları, kontrolleri ve gerçekten oynanan devam hamlelerini incelemek | [exchange_metrics.csv](results/validation/exchange_metrics.csv) · [control_metrics.csv](results/validation/control_metrics.csv) · [actual_moves.csv](results/validation/actual_moves.csv) |
| Önceden belirlenen ana ölçümü ve keşifsel tabloları ayırmak | [validation_protocol.md](results/validation/validation_protocol.md) · [primary_analysis.csv](results/validation/primary_analysis.csv) · [exploratory_analysis.csv](results/validation/exploratory_analysis.csv) |
