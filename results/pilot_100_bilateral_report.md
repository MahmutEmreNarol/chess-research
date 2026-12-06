# Fil–at takası ve iki taraflı hamle uzayı

## Kapsam ve hesaplama

Sabit örneklem 100 takas ve 87 maçtır. Geçerli C hattı 99 takastır. 81 numaralı takasın C hattı eksik kalmıştır. C’nin rakip cevabında doğrudan fil–at alışı olan altı takas işaretlidir. Duyarlılık kümesi bu altı satır hariç 93 geçerli C hattı içerir.

Tohum 42 ile önceden belirlenen 10 takasta **964 rakip konumu ve 36.280 yasal yanıt** ölçüldü. Ön koşu **154,38 sn** sürdü. Dal sayısına dayalı ilk tahmin **26,95 dk** idi. Ardından kalan 90 takas için geçen son koşu **12,95 dk** oldu. Ön koşu 10, son koşu 12 bağımsız Stockfish işlemiyle yürütüldü. Her motor tek thread ve 512 MB hash kullandı. Tam çalışma 100 takasta **10.097 rakip konumu, 10.097 motor araması ve 377.871 yasal yanıt** içerdi. FEN’ler arası önbellek kullanılmadı. Tamamlanmış dal ve takaslar dosya tabanlı kontrol noktalarından yeniden kullanılabilir.

36 otomatik test geçti. Önceki pilot CSV’sindeki 1.196 Perft değeri bağımsız olarak yeniden doğrulandı. Yeni ana CSV, önceki CSV alanlarını bire bir korur. İki takasın senaryo ve kök hamlesi sırası ters çevrildiğinde **227 dal** süre dışında bire bir eşleşti. Ters koşu 125,23 sn sürdü. Ön koşu yeniden çağrıldığında mevcut kontrol noktaları ve süre kaydı aynen korundu. Her senaryoda yasal rakip yanıt sayıları toplamı, mevcut ikinci katman Perft’ine eşleşti.

| Senaryo | Mevcut kök | Yasal hamlesiz kök | Rakip dal | Terminal dal | Yasal yanıtsız dal |
| --- | --- | --- | --- | --- | --- |
| A | 100 | 0 | 3525 | 0 | 0 |
| B | 100 | 1 | 3283 | 0 | 0 |
| C | 99 | 0 | 3289 | 0 | 0 |

Dördüncü katmanda aynı ham kalite incelemesi için mevcut P(3) toplamı **14.002.851 yol konumu** verir. İkinci katmanın ön koşu hızını doğrusal ölçeklemek yaklaşık **623 duvar saati** verir. Bu yalnızca hacim temelli bir kaba tahmindir. Arama maliyeti ve tekrar eden FEN oranı dördüncü katmanda farklı olabilir. Dördüncü katmanda motor analizi çalıştırılmadı.

## 1–3. Fil veren ve at verenin hareket özgürlüğü ve kaliteli seçenekleri

Yasal genişlik için d1/d2 en yakın katman çifti, d3/d4 daha ileri çifttir. Her satır ilgili oyuncunun kendi katmanındaki ölçümüdür. Roller başlatan oyuncuya göre d1 ile d2 ve d3 ile d4 arasında yer değiştirir. Rakip kalitesi bütün yasal kök hamlelerine eşit ağırlıkla koşulludur. Kök kalitesi doğrudan ölçülür. Karşılaştırma birimleri bu yüzden tam simetrik değildir. Pozitif yapısal asimetri fil verenin göreli seçenek değişiminin daha yüksek, negatif asimetri at vereninkinin daha yüksek olduğunu gösterir. Yasal genişlik ve kalite sayısı asimetrisi yüzde değişim farkıdır. Kaliteli hamle oranı asimetrisi mutlak oran farklarının farkıdır.

Aşağıda her hücre **n; ortalama; medyan; standart sapma** biçimindedir. ÇAA sütunu değişimin 25. ve 75. persentillerini verir. Kaliteli hamle oranlarının seviyeleri yüzde, mutlak farkları yüzde puandır. Yasal genişlik ve kaliteli hamle sayısının mutlak farkı hamle cinsindendir. Göreli fark, her satırda ilgili başlangıç değerine göre yüzdedir.

| Taraf | Ölçüm | A | B | B−A | B−A ÇAA | B−A göreli % |
| --- | --- | --- | --- | --- | --- | --- |
| Fil veren | Yasal genişlik (d1/d2) | 100; 35,69; 37,00; 11,47 | 99; 34,17; 35,00; 9,75 | 99; −1,65; −3,57; 7,68 | −5,82…−1,00 | 99; +34,01; −9,52; 215,32 |
| Fil veren | Yasal genişlik (d3/d4) | 100; 36,17; 36,78; 8,50 | 99; 33,38; 34,51; 8,74 | 99; −2,97; −3,20; 2,89 | −5,18…−1,14 | 99; −8,91; −8,51; 9,59 |
| Fil veren | Kaliteli hamle sayısı | 100; 3,85; 2,20; 4,20 | 99; 5,40; 4,00; 5,20 | 99; +1,52; +0,18; 5,33 | −0,21…2,99 | 99; +111,87; +13,96; 237,63 |
| Fil veren | Kaliteli hamle oranı | 100; 13,29; 7,23; 15,99 | 99; 17,71; 11,48; 17,87 | 99; +4,33; +2,50; 19,19 | −0,87…9,47 | 99; +118,82; +20,73; 254,24 |
| At veren | Yasal genişlik (d1/d2) | 100; 35,71; 36,00; 8,89 | 100; 34,11; 34,88; 9,20 | 100; −1,60; −2,72; 4,21 | −5,00…0,72 | 100; −5,36; −7,06; 16,62 |
| At veren | Yasal genişlik (d3/d4) | 100; 35,67; 36,17; 7,97 | 99; 34,12; 35,55; 8,24 | 99; −1,69; −2,49; 3,37 | −4,30…0,21 | 99; −4,98; −6,76; 11,05 |
| At veren | Kaliteli hamle sayısı | 100; 2,47; 2,00; 1,94 | 100; 4,62; 2,50; 4,39 | 100; +2,14; +0,76; 3,94 | 0,00…3,13 | 100; +121,98; +35,97; 250,91 |
| At veren | Kaliteli hamle oranı | 100; 8,75; 6,01; 11,36 | 99; 14,97; 9,31; 14,15 | 99; +7,13; +2,53; 13,06 | 0,35…8,84 | 99; +133,54; +49,72; 280,14 |

Yakın katmanda ortalama yasal genişlik değişimi fil veren için **−1,65 hamle** ve at veren için **−1,60 hamle** oldu. İleri katmanın değerleri tabloda ayrı gösterilmiştir.

Fil verende yakın genişliğin ortalama göreli değişimi %34,01 ve medyanı %−9,52 oldu. En büyük dört göreli artış, başlangıç genişliği 2–4 hamle olan 5, 15, 87, 2 numaralı takaslardan geldi. Küçük başlangıç değerleri göreli yüzdeyi büyütür. Medyan ile mutlak fark tipik değişimin yönünü daha doğrudan gösterir.

50 CP kapsamında takas başına ortalama kaliteli hamle sayısı değişimi fil verende **+1,52**, at verende **+2,14** hamledir. Ortalama sayısal değişim at veren tarafında daha yüksektir. Her iki tarafın da ölçülebildiği takaslarda fil veren eksi at veren mutlak değişim farkı **99; −0,66; −0,25; 4,46** oldu (n; ortalama; medyan; standart sapma). 25 ve 100 CP duyarlılık eşikleri özet CSV’dedir.

## 4. İki taraf aynı yönde mi değişti?

Takaslar mutlak değişimin işaretine göre sınıflandırıldı. Yüzdelerin paydası her ölçümde iki tarafın da geçerli olduğu takaslardır. Tanımsız ölçümler tablonun paydasına girmez.

| Fil veren | At veren | Yasal d1/d2 | Kaliteli sayı 50 CP | Kaliteli oran 50 CP |
| --- | --- | --- | --- | --- |
| genişledi | genişledi | 4/99 (%4,04) | 40/99 (%40,40) | 59/99 (%59,60) |
| genişledi | daraldı | 17/99 (%17,17) | 6/99 (%6,06) | 10/99 (%10,10) |
| genişledi | değişmedi | 0/99 (%0,00) | 6/99 (%6,06) | 0/99 (%0,00) |
| daraldı | genişledi | 26/99 (%26,26) | 15/99 (%15,15) | 18/99 (%18,18) |
| daraldı | daraldı | 49/99 (%49,49) | 11/99 (%11,11) | 11/99 (%11,11) |
| daraldı | değişmedi | 1/99 (%1,01) | 0/99 (%0,00) | 0/99 (%0,00) |
| değişmedi | genişledi | 2/99 (%2,02) | 15/99 (%15,15) | 1/99 (%1,01) |
| değişmedi | daraldı | 0/99 (%0,00) | 5/99 (%5,05) | 0/99 (%0,00) |
| değişmedi | değişmedi | 0/99 (%0,00) | 1/99 (%1,01) | 0/99 (%0,00) |

Kaliteli hamle sayısında **21** zıt yönlü takas vardır. 6 takasta fil verenin, 15 takasta at verenin kaliteli hamle sayısı artarken diğer tarafınki azaldı.

## 5. Oyun ağacı küçüldüğünde

A→B 4 ply Perft’i azalan **84** takasta koşullu sonuçlar aşağıdadır. Bu alt kümenin Perft değişim dağılımı **84; −29,93; −26,00; 19,12** (n; ortalama %; medyan %; standart sapma) oldu.

| Grup | Taraf | Ölçüm | Mutlak fark | Fark ÇAA | Göreli fark % |
| --- | --- | --- | --- | --- | --- |
| Tümü | Fil veren | Kaliteli hamle sayısı | 83; +1,50; +0,36; 4,92 | −0,11…2,99 | 83; +115,14; +22,49; 240,80 |
| Tümü | Fil veren | Kaliteli hamle oranı | 83; +6,19; +2,82; 14,59 | 0,13…10,67 | 83; +132,04; +50,90; 257,04 |
| Tümü | At veren | Kaliteli hamle sayısı | 84; +1,93; +0,76; 3,77 | −0,02…3,00 | 84; +107,52; +30,32; 225,73 |
| Tümü | At veren | Kaliteli hamle oranı | 83; +6,99; +2,53; 13,19 | 0,31…8,84 | 83; +129,60; +43,74; 272,73 |

Ağaç küçülürken her iki tarafın kaliteli hamle sayısı 35 takasta arttı ve 10 takasta azaldı. 17 takasta yönler zıttı.

## 6. Takası hangi taşla başlattı?

A→B karşılaştırmaları başlatanın verdiği taşa göre ayrılmıştır. Yakın yasal genişlik ve kalite farklarının dağılımları aşağıdadır. Ayrımla birlikte kök ve koşullu rakip rollerinin taşlara ataması da değişir.

| Başlatanın taşı | Taraf | Ölçüm | Mutlak fark | Fark ÇAA | Göreli fark % |
| --- | --- | --- | --- | --- | --- |
| Fil veren | Fil veren | Yasal genişlik (d1/d2) | 68; −1,69; −4,00; 8,81 | −6,00…−1,00 | 68; +52,06; −10,57; 257,59 |
| Fil veren | Fil veren | Kaliteli hamle sayısı | 68; +1,49; +0,00; 6,21 | −1,00…3,00 | 68; +125,79; +0,00; 272,32 |
| Fil veren | Fil veren | Kaliteli hamle oranı | 68; +3,83; +1,51; 22,68 | −5,54…9,05 | 68; +136,91; +12,92; 297,40 |
| Fil veren | At veren | Yasal genişlik (d1/d2) | 68; −0,48; −0,86; 4,43 | −4,12…2,03 | 68; −0,95; −2,05; 14,48 |
| Fil veren | At veren | Kaliteli hamle sayısı | 68; +1,50; +0,41; 3,28 | −0,07…2,54 | 68; +84,04; +25,40; 159,45 |
| Fil veren | At veren | Kaliteli hamle oranı | 68; +4,16; +1,77; 9,31 | −0,21…7,32 | 68; +76,40; +32,48; 128,98 |
| At veren | Fil veren | Yasal genişlik (d1/d2) | 31; −1,57; −2,21; 4,28 | −4,38…1,76 | 31; −5,58; −6,57; 15,06 |
| At veren | Fil veren | Kaliteli hamle sayısı | 31; +1,60; +0,57; 2,47 | 0,03…2,45 | 31; +81,32; +45,04; 127,65 |
| At veren | Fil veren | Kaliteli hamle oranı | 31; +5,44; +2,99; 6,77 | 0,45…9,98 | 31; +79,15; +55,15; 100,59 |
| At veren | At veren | Yasal genişlik (d1/d2) | 32; −3,97; −4,00; 2,36 | −5,25…−3,00 | 32; −14,74; −12,05; 16,99 |
| At veren | At veren | Kaliteli hamle sayısı | 32; +3,50; +1,50; 4,79 | 0,00…5,50 | 32; +202,61; +87,50; 364,89 |
| At veren | At veren | Kaliteli hamle oranı | 31; +13,65; +7,75; 17,10 | 0,57…25,49 | 31; +258,88; +108,70; 437,34 |

| Başlatanın taşı | Yapısal asimetri | n; ortalama; medyan; standart sapma |
| --- | --- | --- |
| Fil veren | Yasal genişlik (d1/d2) | 68; +53,01; −5,95; 257,65 |
| Fil veren | Kaliteli hamle sayısı | 68; +41,75; −9,71; 218,34 |
| Fil veren | Kaliteli hamle oranı | 68; −0,34; +0,83; 18,97 |
| At veren | Yasal genişlik (d1/d2) | 31; +6,41; +7,00; 15,83 |
| At veren | Kaliteli hamle sayısı | 31; −131,05; −29,82; 346,24 |
| At veren | Kaliteli hamle oranı | 31; −8,21; −3,84; 14,01 |

## 7. Gerçek takas ve motor alternatifi

Aşağıda B−C pozitifse gerçek takas konumunda ilgili ölçüm daha büyüktür. Nötr ve tanımsız farklar ayrı tutulur. İlk panel tüm geçerli C hatlarını, ikinci panel C’de rakibin doğrudan fil–at alışı yaptığı altı satırın çıkarıldığı duyarlılık kümesini gösterir.

### Geçerli C

Fil veren için B−C ortalama farkı **+0,34 hamle**. B, 37 takasta daha geniş, 57 takasta daha dar ve 5 takasta C ile eşit. Bu karşılaştırmada geçerli n=99.

At veren için B−C ortalama farkı **−2,21 hamle**. B, 27 takasta daha geniş, 66 takasta daha dar ve 6 takasta C ile eşit. Bu karşılaştırmada geçerli n=99.

| Taraf | Ölçüm | B−A | C−A | B−C | B−C ÇAA | B büyük / C büyük / eşit |
| --- | --- | --- | --- | --- | --- | --- |
| Fil veren | Yasal genişlik (d1/d2) | 99; −1,65; −3,57; 7,68 | 99; −1,99; −1,88; 10,19 | 99; +0,34; −1,54; 8,86 | −4,97…2,00 | 37 / 57 / 5 |
| Fil veren | Kaliteli hamle sayısı | 99; +1,52; +0,18; 5,33 | 99; +0,12; +0,00; 3,49 | 99; +1,40; +0,34; 5,94 | −1,00…4,23 | 55 / 34 / 10 |
| Fil veren | Kaliteli hamle oranı | 99; +4,33; +2,50; 19,19 | 99; +1,25; +0,33; 13,44 | 99; +3,09; +0,75; 18,37 | −4,79…11,92 | 54 / 43 / 2 |
| At veren | Yasal genişlik (d1/d2) | 99; −1,61; −2,74; 4,24 | 99; +0,60; +0,53; 5,15 | 99; −2,21; −2,82; 5,58 | −6,00…0,35 | 27 / 66 / 6 |
| At veren | Kaliteli hamle sayısı | 99; +2,18; +0,80; 3,95 | 99; +1,14; +0,20; 3,99 | 99; +1,03; +0,19; 4,55 | −0,57…2,39 | 56 / 35 / 8 |
| At veren | Kaliteli hamle oranı | 99; +7,13; +2,53; 13,06 | 99; +3,60; +0,58; 12,18 | 99; +3,53; +1,32; 14,17 | −0,92…6,37 | 67 / 31 / 1 |

| Asimetri | B−A | C−A | B−A asimetrisi eksi C−A asimetrisi |
| --- | --- | --- | --- |
| Yasal genişlik (d1/d2) | 99; +38,42; +0,09; 214,80 | 99; +19,46; −4,26; 173,71 | 99; +18,97; +2,87; 113,62 |
| Kaliteli hamle sayısı | 99; −12,36; −10,25; 276,96 | 99; −35,87; −11,32; 302,42 | 99; +23,51; −17,09; 261,87 |
| Kaliteli hamle oranı | 99; −2,80; −1,01; 17,95 | 99; −2,35; −0,03; 16,06 | 99; −0,45; −1,10; 17,93 |

### Fil–at alış cevabı hariç

| Taraf | Ölçüm | B−A | C−A | B−C | B−C ÇAA | B büyük / C büyük / eşit |
| --- | --- | --- | --- | --- | --- | --- |
| Fil veren | Yasal genişlik (d1/d2) | 93; −1,52; −3,49; 7,86 | 93; −2,03; −1,66; 10,46 | 93; +0,51; −1,00; 9,04 | −5,00…2,00 | 36 / 52 / 5 |
| Fil veren | Kaliteli hamle sayısı | 93; +1,66; +0,18; 5,40 | 93; +0,31; +0,00; 3,38 | 93; +1,35; +0,20; 6,10 | −1,00…4,10 | 50 / 34 / 9 |
| Fil veren | Kaliteli hamle oranı | 93; +4,56; +2,50; 19,62 | 93; +1,73; +0,53; 13,58 | 93; +2,83; +0,40; 18,81 | −5,15…11,98 | 48 / 43 / 2 |
| At veren | Yasal genişlik (d1/d2) | 93; −1,71; −2,70; 4,00 | 93; +0,59; +0,53; 5,08 | 93; −2,30; −3,00; 5,67 | −6,00…0,00 | 23 / 64 / 6 |
| At veren | Kaliteli hamle sayısı | 93; +2,26; +0,92; 4,05 | 93; +1,26; +0,23; 4,07 | 93; +1,00; +0,13; 4,66 | −0,64…2,13 | 51 / 35 / 7 |
| At veren | Kaliteli hamle oranı | 93; +7,24; +2,56; 13,22 | 93; +3,97; +0,88; 12,42 | 93; +3,26; +1,54; 14,10 | −0,91…6,28 | 63 / 29 / 1 |

| Asimetri | B−A | C−A | B−A asimetrisi eksi C−A asimetrisi |
| --- | --- | --- | --- |
| Yasal genişlik (d1/d2) | 93; +41,53; +0,09; 221,16 | 93; +20,77; −4,26; 178,97 | 93; +20,76; +3,19; 116,84 |
| Kaliteli hamle sayısı | 93; −13,02; −12,80; 285,26 | 93; −37,35; −11,32; 311,87 | 93; +24,33; −19,25; 269,91 |
| Kaliteli hamle oranı | 93; −2,68; −0,46; 18,42 | 93; −2,24; +0,11; 16,44 | 93; −0,44; −1,91; 18,42 |


## 8. Yapısal asimetri ve Stockfish değerlendirmesi

CP skorları fil verenin perspektifine çevrildi. Mat skorları saklandı ve CP korelasyonlarında eksik çift olarak ele alındı. Katsayılar Spearman ρ ve güven aralıkları 2.000 maç kümeli bootstrap tekrarının yüzdelik %95 aralığıdır. Parantez içindeki n, geçerli takas ve tekil maç sayısını verir. Aralıklar keşifsel belirsizliği gösterir. [Kümeli bootstrap yöntemi için Field ve Welsh](https://bemlar.ism.ac.jp/zhuang/Refs/Refs/field2007jrssb.pdf)

| Karşılaştırma | Ölçüm | Takas n | Maç n | ρ | %95 GA |
| --- | --- | --- | --- | --- | --- |
| B−A | Yasal genişlik (d1/d2) | 99 | 86 | 0,00 | −0,19…0,18 |
| B−A | Yasal genişlik (d3/d4) | 99 | 86 | 0,08 | −0,12…0,26 |
| B−A | Kaliteli hamle sayısı | 99 | 86 | −0,07 | −0,26…0,13 |
| B−A | Kaliteli hamle oranı | 99 | 86 | −0,11 | −0,30…0,08 |
| C−A | Yasal genişlik (d1/d2) | 99 | 86 | −0,02 | −0,21…0,19 |
| C−A | Yasal genişlik (d3/d4) | 99 | 86 | 0,09 | −0,11…0,27 |
| C−A | Kaliteli hamle sayısı | 99 | 86 | −0,13 | −0,35…0,09 |
| C−A | Kaliteli hamle oranı | 99 | 86 | −0,04 | −0,24…0,17 |
| B−C | Yasal genişlik (d1/d2) | 99 | 86 | −0,03 | −0,25…0,16 |
| B−C | Yasal genişlik (d3/d4) | 99 | 86 | −0,08 | −0,28…0,11 |
| B−C | Kaliteli hamle sayısı | 99 | 86 | −0,08 | −0,28…0,13 |
| B−C | Kaliteli hamle oranı | 99 | 86 | −0,14 | −0,32…0,04 |
| Asimetri farkı ile B−C CP | Yasal genişlik (d1/d2) | 99 | 86 | −0,02 | −0,24…0,17 |
| Asimetri farkı ile B−C CP | Yasal genişlik (d3/d4) | 99 | 86 | −0,07 | −0,27…0,11 |
| Asimetri farkı ile B−C CP | Kaliteli hamle sayısı | 99 | 86 | −0,06 | −0,28…0,18 |
| Asimetri farkı ile B−C CP | Kaliteli hamle oranı | 99 | 86 | −0,14 | −0,32…0,04 |
| Asimetri farkı ile B−C CP, duyarlılık | Yasal genişlik (d1/d2) | 93 | 81 | −0,01 | −0,22…0,19 |
| Asimetri farkı ile B−C CP, duyarlılık | Yasal genişlik (d3/d4) | 93 | 81 | −0,07 | −0,28…0,13 |
| Asimetri farkı ile B−C CP, duyarlılık | Kaliteli hamle sayısı | 93 | 81 | −0,04 | −0,28…0,19 |
| Asimetri farkı ile B−C CP, duyarlılık | Kaliteli hamle oranı | 93 | 81 | −0,13 | −0,31…0,06 |

B−A için üç birincil asimetri–CP ilişkisinin 3 tanesinde %95 güven aralığı sıfırı içerdi.

## 9. Yapısal asimetri ve maç sonucu

Takaslara atanan galibiyet, beraberlik ve mağlubiyet ağırlıkları maç başına toplam 1’dir. Aynı maçta farklı taş rolleri oluştuğunda maçın ağırlığı ilgili takaslara bölünür. Kategori sonuçları, geçerli maçların kategori içindeki ağırlıklarıyla hesaplanır.

| Başlatanın taşı | Taraf | Maç n | Galibiyet | Beraberlik | Mağlubiyet |
| --- | --- | --- | --- | --- | --- |
| Tümü | Fil veren | 87 | %20,69 | %56,32 | %22,99 |
| Tümü | At veren | 87 | %22,99 | %56,32 | %20,69 |
| Fil veren | Fil veren | 59 | %16,95 | %64,41 | %18,64 |
| Fil veren | At veren | 59 | %18,64 | %64,41 | %16,95 |
| At veren | Fil veren | 31 | %27,42 | %41,94 | %30,65 |
| At veren | At veren | 31 | %30,65 | %41,94 | %27,42 |

| Ölçüm | Takas n | Maç n | Maç ağırlıklı ρ | %95 GA |
| --- | --- | --- | --- | --- |
| Yasal genişlik (d1/d2) | 99 | 86 | −0,14 | −0,35…0,09 |
| Yasal genişlik (d3/d4) | 99 | 86 | 0,03 | −0,17…0,25 |
| Kaliteli hamle sayısı | 99 | 86 | −0,03 | −0,25…0,19 |
| Kaliteli hamle oranı | 99 | 86 | 0,06 | −0,15…0,26 |

Maç sonucu için üç birincil asimetri ilişkisinin 3 tanesinde %95 güven aralığı sıfırı içerdi.

Aşağıdaki galibiyet, beraberlik ve mağlubiyet yüzdeleri 50 CP kaliteli hamle sayısı kategorisindeki fil verenin sonuçlarıdır. Yasal genişlik ve kalite oranı kategorileri için karşılık gelen tablolar özet CSV’dedir.

| Fil veren | At veren | Maç n | Galibiyet % | Beraberlik % | Mağlubiyet % |
| --- | --- | --- | --- | --- | --- |
| genişledi | genişledi | 39 | 15,38 | 61,54 | 23,08 |
| genişledi | daraldı | 6 | 50,00 | 50,00 | 0,00 |
| genişledi | değişmedi | 6 | 16,67 | 50,00 | 33,33 |
| daraldı | genişledi | 14 | 25,00 | 42,86 | 32,14 |
| daraldı | daraldı | 10 | 10,00 | 60,00 | 30,00 |
| daraldı | değişmedi | 0 | — | — | — |
| değişmedi | genişledi | 14 | 28,57 | 57,14 | 14,29 |
| değişmedi | daraldı | 5 | 20,00 | 60,00 | 20,00 |
| değişmedi | değişmedi | 1 | 0,00 | 0,00 | 100,00 |

## 10. İlk pilotun yorumu

İlk pilot A/B/C için yalnız kök oyuncunun kaliteli hamlelerini gözlüyordu. Bu genişletme rakibin ölçüsünü de ekler. Bu ölçü, önceki yasal kök hamlesine koşullu bir dağılımdır. Aşağıdaki üç panel farklı koşullarda rakip fırsatlarının ne kadar değiştiğini gösterir. Ortalama dal oranı, yasal yanıtı olan dallardaki oranların ortalamasıdır. Yasal yanıtı olmayan dallar sayı ortalamasına sıfırla katılır ve oran paydasına girmez.

| Kök hamlesi koşulu | Başlatanın taşı | Rakip | B−A kaliteli sayı | B−A oran, yüzde puan |
| --- | --- | --- | --- | --- |
| Bütün yasal kök hamleleri | Fil veren | At veren | 68; +1,50; +0,41; 3,28 | 68; +4,16; +1,77; 9,31 |
| Bütün yasal kök hamleleri | At veren | Fil veren | 31; +1,60; +0,57; 2,47 | 31; +5,44; +2,99; 6,77 |
| 50 CP içindeki kök hamleleri | Fil veren | At veren | 68; +3,65; +2,31; 5,29 | 68; +9,25; +6,73; 16,41 |
| 50 CP içindeki kök hamleleri | At veren | Fil veren | 31; +3,77; +2,61; 4,81 | 31; +10,28; +7,52; 18,47 |
| En iyi kök hamlesi | Fil veren | At veren | 68; +3,43; +2,50; 6,22 | 68; +8,92; +7,03; 19,10 |
| En iyi kök hamlesi | At veren | Fil veren | 31; +4,81; +2,00; 6,20 | 31; +15,11; +9,74; 23,90 |

| Ölçüm birimi | B−A kaliteli sayı (50 CP) | ÇAA |
| --- | --- | --- |
| Kök oyuncusu | 100; +2,13; +0,50; 5,87 | 0,00…3,25 |
| Koşullu rakip | 99; +1,53; +0,48; 3,05 | −0,06…2,56 |

Bulgular bu sabit, çeşitlilik gözetilerek seçilmiş pilot için keşifseldir. Asimetri katsayıları yapısal seçenek değişimini ölçer. C tek bir motor hattına dayanır. Güven aralıkları aynı maç içindeki bağımlılığı hesaba alır. Aynı oyuncunun farklı maçları ve turnuva düzeyi için ek kümelenme ya da çoklu karşılaştırma düzeltmesi uygulanmadı. Gözlenen farklar ve maç sonucu ilişkileri stratejik avantajın nedensel bir ölçümü değildir.

## Dosya şeması

- Ana CSV, önceki pilot alanlarına ek olarak taş–renk–oyuncu eşleşmesini, her katmanın seviyelerini, üç karşılaştırmayı ve rakibin üç koşullu dağılımını içerir.
- Dallar CSV’si her yasal kök hamlesinin SAN/UCI kodunu, oluşan FEN’i, hamlesi gelen tarafı, her yasal rakip yanıtının CP veya mat skorunu, kalite eşiklerini, terminal bilgisini ve süreyi içerir.
- Özet CSV’de `AB` B−A, `AC` C−A, `CB` B−C; `pct` göreli yüzde; oran alanları 0–1 ölçeğindedir. `near` d1/d2, `far` d3/d4. `quality50` koşulu 50 CP kapsamındaki kök hamlelerini belirtir. `pilot` 100 takası, `c_available` 99 takası, `c_without_capture` 93 takası içerir. İstatistik sayıları çıktı içindeki geçerli takas sayısıdır.
- Korelasyon CSV’si her katsayı için geçerli takas ve maç sayısını, güven aralığını ve geçerli bootstrap tekrar sayısını içerir.

Protokol, girdi parmak izleri ve arama ayarları ayrı dosyadadır. [İki taraflı pilot protokolü](pilot_bilateral_protocol.md)

## Yeniden çalıştırma

Proje dizininde aşağıdaki komutlar mevcut kontrol noktalarını kullanır. Temiz bir tekrar için farklı bir çalışma dizini seçilebilir.

```bash
PYTHON=.venv/bin/python
BILATERAL_WORK=../../work/bilateral
"$PYTHON" -m unittest discover -s tests -q
"$PYTHON" bilateral.py gate --results results --work "$BILATERAL_WORK"
"$PYTHON" bilateral.py audit --results results --work "$BILATERAL_WORK"
"$PYTHON" bilateral_export.py --gate --results results --work "$BILATERAL_WORK"
"$PYTHON" bilateral.py full --results results --work "$BILATERAL_WORK"
"$PYTHON" bilateral_export.py --results results --work "$BILATERAL_WORK"
"$PYTHON" bilateral_report.py --results results --work "$BILATERAL_WORK"
```
