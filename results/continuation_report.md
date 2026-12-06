# Fil–at takası sonrası gerçek maç davranışı ve sonuçlar

## Veri ve çalışma süresi

İnceleme iki ayrı örnekleme dayanır. Gerçek hamleler, sabit **100 takas ve 87 maçta** incelendi. Takas rolleri ve beraberlikler için önceki TWIC havuzundaki **842 tekil uygun maç ve 932 takas** kullanıldı. Maç başına en çok iki takas duyarlılığında 862 takas kaldı. Kaynak havuzu ve özgün pilot dosyaları korundu. [Önceki veri kaynakları](data_sources.md) · [Bu aşamanın protokolü](continuation_protocol.md)

Önceden sabitlenen 10 takasın motor denemesi **30,61 saniye** sürdü. Ölçülen 192 oynanmış konum ve 28 pencere sonu, 195 yeni arama gerektirdi. Kaba doğrusal süre tahmini 5,10 dakikaydı. Kalan 90 takasın motor koşusu 215,88 saniye sürdü. İki motor aşamasının toplam süresi **246,49 saniye** idi. Özgün çalışmada protokolün kaydından son doğrulamaya kadar geçen süre 604,94 saniyedir. İndirme yapılmadı.

Tam pilotta **1.842 oynanmış konum** ve **273 ortak pencere sonu** ölçüldü. 58.214 yasal hamle kapsandı. Depth 12 için 1.622, depth 22 için 272 yeni arama yapıldı. Uyumlu eski ölçümler sırasıyla 220 ve 1 kez yeniden kullanıldı. Doğrulama aramaları dâhil toplam **1.904 yeni arama** çalıştı. Başlangıç B skorları önceki pilottan alındı. Her motor işlemi tek thread ve 512 MB hash kullandı.

## 1. Oyuncular işlevsel hamleleri ne kadar tercih etti?

Ölçüler maç başına eşit ağırlıklı. Yüzdeler, oyuncuların fiilen oynadığı hamleleri kullanır. İlk 2, 5 ve 10 sütunları gözlenebilen ilk hamleleri kapsar. Tekdüze referans, aynı konumlardaki işlevsel/yasal oranıdır. Oyuncu davranışının modeli olarak kullanılmaz.

| Grup | İlk kendi hamlesi | Hamle n | Maç n | Tercih % (%95 GA) | Tekdüze % | Fark yüzde puan (%95 GA) | Holm p |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Tümü | 1 | 197 | 86 | %94,48 (90,12–97,67) | 20,93 | 73,55 (68,61–78,01) | 0,0420 |
| Tümü | 2 | 393 | 86 | %93,31 (89,68–96,22) | 22,27 | 71,04 (67,04–74,85) | 0,0420 |
| Tümü | 5 | 974 | 86 | %92,64 (89,52–95,16) | 24,14 | 68,49 (64,76–72,09) | 0,0420 |
| Tümü | 10 | 1842 | 86 | %91,90 (88,82–94,29) | 25,25 | 66,65 (63,26–70,00) | 0,0420 |
| Fil veren | 1 | 99 | 86 | %95,35 (90,70–98,84) | 21,30 | 74,05 (68,09–79,49) | 0,0420 |
| Fil veren | 2 | 197 | 86 | %93,60 (89,53–97,09) | 21,72 | 71,88 (67,21–76,52) | 0,0420 |
| Fil veren | 5 | 488 | 86 | %92,62 (89,07–95,52) | 23,65 | 68,97 (64,71–72,78) | 0,0420 |
| Fil veren | 10 | 923 | 86 | %92,06 (88,87–94,54) | 24,86 | 67,20 (63,37–70,89) | 0,0420 |
| At veren | 1 | 98 | 85 | %94,71 (89,41–98,82) | 20,76 | 73,95 (68,00–79,55) | 0,0420 |
| At veren | 2 | 196 | 85 | %94,12 (89,71–97,65) | 23,05 | 71,07 (65,93–75,98) | 0,0420 |
| At veren | 5 | 486 | 85 | %93,71 (90,65–96,47) | 24,90 | 68,80 (64,50–72,87) | 0,0420 |
| At veren | 10 | 919 | 85 | %92,70 (89,91–95,20) | 25,97 | 66,73 (62,94–70,27) | 0,0420 |
| Başlatan | 1 | 99 | 86 | %95,93 (91,86–98,84) | 20,54 | 75,39 (69,86–80,48) | 0,0420 |
| Başlatan | 2 | 197 | 86 | %93,31 (88,66–97,09) | 21,10 | 72,22 (67,11–76,88) | 0,0420 |
| Başlatan | 5 | 490 | 86 | %93,72 (90,58–96,40) | 24,04 | 69,68 (65,55–73,61) | 0,0420 |
| Başlatan | 10 | 926 | 86 | %93,04 (90,14–95,43) | 26,18 | 66,86 (63,08–70,70) | 0,0420 |
| Devam ettiren | 1 | 98 | 85 | %94,12 (89,41–98,82) | 21,52 | 72,60 (66,18–78,50) | 0,0420 |
| Devam ettiren | 2 | 196 | 85 | %94,41 (90,59–97,65) | 23,68 | 70,73 (65,80–75,50) | 0,0420 |
| Devam ettiren | 5 | 484 | 85 | %92,59 (89,06–95,71) | 24,51 | 68,08 (63,75–72,12) | 0,0420 |
| Devam ettiren | 10 | 916 | 85 | %91,70 (88,68–94,39) | 24,64 | 67,07 (63,20–70,45) | 0,0420 |

| CP eşiği | Hamle n | Maç n | Tercih % | Tekdüze % | Fark yüzde puan | %95 GA | Holm p |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 25 | 1842 | 86 | 85,74 | 17,51 | 68,23 | 65,05–71,24 | 0,0420 |
| 50 | 1842 | 86 | 91,90 | 25,25 | 66,65 | 63,26–70,00 | 0,0420 |
| 100 | 1842 | 86 | 96,84 | 34,15 | 62,69 | 59,36–66,16 | 0,0420 |

## 2–3. Seçeneklerin sayısı, CP kaybı ve sonraki değerlendirme

Koşullu rakip uzayı ile gerçek maç devamı ayrı ölçümlerdir. Aşağıda gözlenen gerçek hamlelerdeki ilişkiler ve tam 10 hamlelik pencerelerde oyuncular arası farklar var. İşlevsel tercih için ikili yanıtın doğrusal modeli kullanılır. Etkiler doğrusal eğimdir. Pilot düzeltmeleri takas öncesi CP, Elo farkı, renk ve hamle numarasını içerir. Eşleştirilmiş farklarda yön fil veren eksi at verendir. Değerlendirme değişiminin yönü fil veren açısından B’den ortak bitiş konumuna doğrudur.

| İlişki | Model | Gözlem n | Maç n | Eğim | %95 GA | p | Holm p |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 5 ek işlevsel seçenek → tercih | ham | 1842 | 86 | 3,50 yüzde puan | 2,34–5,02 | 0,0005 | 0,0105 |
| 5 ek işlevsel seçenek → kayıp | ham | 1842 | 86 | −3,19 CP | −6,01–−1,14 | 0,0160 | 0,3038 |
| Seçenek oranında 10 yüzde puan → kayıp | ham | 1842 | 86 | −1,63 CP | −2,47–−0,91 | 0,0005 | 0,0105 |
| Seçenek kazancı farkı → ortalama CP kaybı farkı | ham | 82 | 70 | 0,52 CP | 0,09–1,25 | 0,0725 | 1,0000 |
| Seçenek kazancı farkı → ortalama CP kaybı farkı | düzeltilmiş | 82 | 70 | 0,47 CP | −0,14–1,25 | 0,1619 | 1,0000 |
| Seçenek kazancı farkı → maç puanı farkı | ham | 82 | 70 | 0,00 maç puanı | −0,03–0,03 | 0,9925 | 1,0000 |
| Seçenek kazancı farkı → maç puanı farkı | düzeltilmiş | 82 | 70 | −0,01 maç puanı | −0,04–0,03 | 0,7541 | 1,0000 |
| Seçenek kazancı farkı → takip değerlendirmesi | ham | 82 | 70 | −4,30 CP | −11,01–0,50 | 0,1164 | 1,0000 |
| Seçenek kazancı farkı → takip değerlendirmesi | düzeltilmiş | 82 | 70 | −4,76 CP | −12,04–0,93 | 0,1339 | 1,0000 |
| Tercihte 10 yüzde puan fark → maç puanı farkı | ham | 82 | 70 | 0,05 maç puanı | −0,08–0,19 | 0,4443 | 1,0000 |
| Tercihte 10 yüzde puan fark → maç puanı farkı | düzeltilmiş | 82 | 70 | 0,15 maç puanı | 0,01–0,29 | 0,0285 | 0,5127 |

| Pencere | Taraf | Tam | Erken biten | Sayısal CP n | Ort. CP kaybı / medyan / SS | CP kaybı ÇAA | Ort. toplam CP | Tercih % | Değerlendirme değişimi n; ort./med. |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2 | Fil veren | 98 | 2 | 98 | 11,18 / 0,50 / 24,94 | 0,00–9,75 | 22,37 | 94,90 | 98; 2,88 / 1,00 |
| 2 | At veren | 98 | 2 | 98 | 13,08 / 1,00 / 33,33 | 0,00–13,50 | 26,15 | 94,39 | 98; −2,88 / −1,00 |
| 5 | Fil veren | 93 | 7 | 93 | 11,73 / 4,40 / 20,76 | 1,00–12,80 | 58,66 | 94,19 | 93; 15,95 / 0,00 |
| 5 | At veren | 93 | 7 | 93 | 13,46 / 5,00 / 29,59 | 2,00–14,40 | 67,30 | 92,90 | 93; −15,95 / 0,00 |
| 10 | Fil veren | 82 | 18 | 82 | 11,33 / 8,30 / 11,41 | 3,58–14,30 | 113,29 | 93,29 | 82; −2,34 / 0,00 |
| 10 | At veren | 82 | 18 | 82 | 11,44 / 7,30 / 10,73 | 5,12–16,95 | 114,43 | 93,29 | 82; 2,34 / 0,00 |

Gerçek 1842 hamlenin 1842 tanesinde sayısal CP kaybı tanımlıydı. Matlı karşılaştırmalarda CP kaybı boş, kalite üyeliği mat protokolüne göre hesaplandı. İlk 20 ply içinde veya sonunda 19 PGN sonu kaydedildi (PGN bitişi, yasal hamle mevcut 17; checkmate 1; stalemate 1). Erken bitişlerde gözlenen kayıplar tutuldu. Eksik hamleler sıfır sayılmadı. CP kayıplarının toplamı aynı pencerenin konum değerlendirmesi değişimine eşit bir ölçü değildir. Her bitiş FEN’i iki oyuncu için ortaktır.

## 4. Daha fazla seçenek kazanan oyuncu daha sık kazandı mı?

| Daha fazla kazanan taraf | Takas n | Maç n | Galibiyet % | Beraberlik % | Mağlubiyet % | Puan/100 | Holm p (eşit puan) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Eşit olmayan kazanç | 98 | 85 | 21,18 (12,35–30,00) | 57,65 (48,24–68,24) | 21,18 (12,94–29,41) | 50,00 (43,53–56,47) | 1,0000 |
| Biri artarken diğeri azaldı | 21 | 20 | 37,50 (17,50–60,00) | 45,00 (25,00–65,00) | 17,50 (5,00–35,00) | 60,00 (45,00–75,00) | 1,0000 |

| Pilot kategori | Taraf | Takas n | Maç n | Tam 10 | G/B/M % | Tercih % (%95 GA) | CP n | CP ort./med./SS | CP ÇAA |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| İkisi arttı | Fil veren | 40 | 39 | 33 | 15,38/61,54/23,08 | 94,49 (91,92–96,79) | 40 | 11,11 / 7,80 / 12,15 | 1,95–14,88 |
| İkisi arttı | At veren | 40 | 39 | 33 | 23,08/61,54/15,38 | 94,49 (91,41–97,44) | 40 | 10,49 / 6,45 / 11,22 | 3,17–11,33 |
| İkisi azaldı | Fil veren | 11 | 10 | 9 | 10,00/60,00/30,00 | 95,00 (90,00–100,00) | 11 | 9,53 / 4,90 / 10,58 | 3,05–10,10 |
| İkisi azaldı | At veren | 11 | 10 | 9 | 30,00/60,00/10,00 | 92,00 (83,00–99,00) | 11 | 10,84 / 5,90 / 13,22 | 4,60–12,00 |
| Fil arttı, at azaldı | Fil veren | 6 | 6 | 4 | 50,00/50,00/0,00 | 96,67 (93,33–100,00) | 6 | 7,49 / 6,13 / 4,90 | 3,83–8,69 |
| Fil arttı, at azaldı | At veren | 6 | 6 | 4 | 0,00/50,00/50,00 | 85,74 (73,89–96,30) | 6 | 24,52 / 15,01 / 28,78 | 3,52–29,33 |
| At arttı, fil azaldı | Fil veren | 15 | 14 | 13 | 25,00/42,86/32,14 | 88,37 (80,82–95,00) | 15 | 15,14 / 8,20 / 18,05 | 5,65–20,35 |
| At arttı, fil azaldı | At veren | 15 | 14 | 13 | 32,14/42,86/25,00 | 89,29 (83,57–94,29) | 15 | 16,89 / 10,50 / 14,83 | 6,90–23,40 |
| En az biri aynı | Fil veren | 27 | 26 | 23 | 23,08/53,85/23,08 | 88,40 (79,35–94,62) | 27 | 20,00 / 8,70 / 31,02 | 3,25–13,70 |
| En az biri aynı | At veren | 27 | 26 | 23 | 23,08/53,85/23,08 | 91,87 (84,26–97,20) | 26 | 18,40 / 7,60 / 45,04 | 3,90–17,23 |
| Eksik | Fil veren | 1 | 1 | 0 | 100,00/0,00/0,00 | — (—–—) | 0 | — / — / — | —–— |
| Eksik | At veren | 1 | 1 | 0 | 0,00/0,00/100,00 | — (—–—) | 0 | — / — / — | —–— |

Kategori tablosundaki performans, 10 hamle ufkunda gözlenmiş hamleleri de içerir. Tam pencere sayısı ayrıca verilmiştir. Yukarıdaki düzeltilmiş eşleştirilmiş modeller yalnız tam pencere kullanır. Daha fazla seçenek kazanan tarafın galibiyet, beraberlik ve mağlubiyet oranı aynı maçtan gelen takasları maç içinde paylaştırır.

## 5–6. Takası başlatan ve geri alan oyuncu

| Kapsam | Rol | Takas n | Maç n | Galibiyet % | Beraberlik % | Mağlubiyet % | Puan/100 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| all | initiator | 932 | 566 | 23,06 (19,94–26,37) | 55,30 (51,23–59,36) | 21,64 (18,64–24,74) | 50,71 (48,34–53,03) |
| all | recapturer | 932 | 566 | 21,64 (18,64–24,74) | 55,30 (51,23–59,36) | 23,06 (19,94–26,37) | 49,29 (46,97–51,66) |
| all | bishop_initiator | 673 | 471 | 21,69 (18,12–25,05) | 57,32 (52,65–61,78) | 20,98 (17,69–24,31) | 50,35 (47,73–52,87) |
| all | bishop_recapturer | 259 | 229 | 19,87 (15,07–24,67) | 51,53 (44,98–58,08) | 28,60 (23,14–34,50) | 45,63 (41,48–50,00) |
| all | knight_initiator | 259 | 229 | 28,60 (23,14–34,50) | 51,53 (44,98–58,08) | 19,87 (15,07–24,67) | 54,37 (50,00–58,52) |
| all | knight_recapturer | 673 | 471 | 20,98 (17,69–24,31) | 57,32 (52,65–61,78) | 21,69 (18,12–25,05) | 49,65 (47,13–52,27) |
| all | black | 932 | 566 | 17,49 (14,49–20,67) | 55,30 (51,23–59,36) | 27,21 (23,67–31,10) | 45,14 (42,40–47,88) |
| all | white | 932 | 566 | 27,21 (23,67–31,10) | 55,30 (51,23–59,36) | 17,49 (14,49–20,67) | 54,86 (52,12–57,60) |
| cap2 | initiator | 862 | 566 | 23,06 (19,88–26,41) | 55,30 (51,23–59,36) | 21,64 (18,73–24,82) | 50,71 (48,32–53,09) |
| cap2 | recapturer | 862 | 566 | 21,64 (18,73–24,82) | 55,30 (51,23–59,36) | 23,06 (19,88–26,41) | 49,29 (46,91–51,68) |
| cap2 | bishop_initiator | 621 | 467 | 21,52 (18,09–25,05) | 57,60 (53,10–61,88) | 20,88 (17,45–24,30) | 50,32 (47,75–52,89) |
| cap2 | bishop_recapturer | 241 | 221 | 21,04 (15,84–26,70) | 50,23 (43,44–57,01) | 28,73 (23,08–34,84) | 46,15 (41,63–50,68) |
| cap2 | knight_initiator | 241 | 221 | 28,73 (23,08–34,84) | 50,23 (43,44–57,01) | 21,04 (15,84–26,70) | 53,85 (49,32–58,37) |
| cap2 | knight_recapturer | 621 | 467 | 20,88 (17,45–24,30) | 57,60 (53,10–61,88) | 21,52 (18,09–25,05) | 49,68 (47,11–52,25) |
| cap2 | black | 862 | 566 | 17,49 (14,49–20,67) | 55,30 (51,23–59,36) | 27,21 (23,67–31,10) | 45,14 (42,40–47,88) |
| cap2 | white | 862 | 566 | 27,21 (23,67–31,10) | 55,30 (51,23–59,36) | 17,49 (14,49–20,67) | 54,86 (52,12–57,60) |

| Kapsam | Kontrast | Gözlem n | Maç n | Puan farkı/100 | %95 GA | Holm p |
| --- | --- | --- | --- | --- | --- | --- |
| all | initiator-recapturer | 932 | 566 | 1,41 | −3,33–6,07 | 1,0000 |
| all | bishop-knight | 932 | 566 | −3,65 | −7,66–0,35 | 1,0000 |
| all | white-black | 932 | 566 | 9,72 | 4,24–15,19 | 0,0100 |
| cap2 | initiator-recapturer | 862 | 566 | 1,41 | −3,36–6,18 | 1,0000 |
| cap2 | bishop-knight | 862 | 566 | −3,00 | −7,07–1,06 | 1,0000 |
| cap2 | white-black | 862 | 566 | 9,72 | 4,24–15,19 | 0,0100 |
| pilot | pilot başlatan − geri alan (all, ham) | 200 | 87 | −1,15 | −13,79–11,49 | 1,0000 |
| pilot | pilot başlatan − geri alan (all, düzeltilmiş) | 198 | 86 | −10,53 | −22,21–0,23 | 0,9070 |
| pilot | pilot başlatan − geri alan (bishop, ham) | 136 | 59 | −1,69 | −15,25–11,86 | 1,0000 |
| pilot | pilot başlatan − geri alan (bishop, düzeltilmiş) | 136 | 59 | −12,68 | −25,08–0,21 | 0,7916 |
| pilot | pilot başlatan − geri alan (knight, ham) | 64 | 31 | 3,23 | −22,58–29,03 | 1,0000 |
| pilot | pilot başlatan − geri alan (knight, düzeltilmiş) | 62 | 30 | −2,56 | −24,97–19,23 | 1,0000 |
| all | fil ile başlatan − at ile başlatan | 932 | 566 | −5,27 | −10,28–−0,32 | 0,5692 |
| cap2 | fil ile başlatan − at ile başlatan | 862 | 566 | −4,46 | −9,50–0,64 | 1,0000 |

Elo farkı, oyun evresi ve zorunlu geri alış tabloları rol özeti CSV’sindedir. Başlatanın önceden avantajlı olup olmadığı yalnız depth 22 ölçümü bulunan 100 takasta kontrol edildi. 842 maçın tamamında konum motor analizi yapılmadı. Pozisyon özellikleri ve tercih seçilimi kalan açıklamalardır.

## 7–8. Takas ve beraberlik

| Takas sayısı | Maç n | Beraberlik n | Beraberlik % (%95 GA) | Beyaz kazanır % | Siyah kazanır % | Uzunluk ort./med./SS | Ort. Elo | Ort. mutlak Elo farkı |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| none | 276 | 173 | 62,68 (56,84–68,18) | 24,28 | 13,04 | 44,16/41,00/17,04 | 2668,81 | 67,39 |
| any | 566 | 313 | 55,30 (51,18–59,35) | 27,21 | 17,49 | 49,33/45,50/19,33 | 2671,95 | 67,35 |
| one | 270 | 141 | 52,22 (46,27–58,11) | 28,15 | 19,63 | 48,16/43,00/19,45 | 2671,36 | 67,99 |
| two | 242 | 140 | 57,85 (51,55–63,90) | 25,62 | 16,53 | 49,38/46,00/17,49 | 2671,39 | 66,54 |
| three_plus | 54 | 32 | 59,26 (45,97–71,32) | 29,63 | 11,11 | 54,96/52,00/24,82 | 2677,38 | 67,76 |

Ham ve öncelikli karşılaştırmada **en az bir takas eksi sıfır takas −7,38 yüzde puan** (%95 GA −14,21–−0,34, pearson_chi_square, p=0,0418). Risk oranı 0,88 (%95 GA 0,79–0,99), odds oranı 0,74 (%95 GA 0,55–0,99). Elo farkı, ortalama Elo ve turnuva ayarından sonra OR **0,75** (%95 GA 0,55–1,01, p=0,0635, Holm p=0,4443). Tamamlanmış maç uzunluğu modele alınmadı.

| Sonu görülen tam hamle | Maç n | Takaslı beraberlik | Takassız beraberlik | Fark yüzde puan | %95 GA | Holm p | Düzeltilmiş OR (%95 GA) | Holm p |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 20 | 828 | 221/390 | 254/438 | −1,32 | −7,94–5,64 | 1,0000 | 0,95 (0,71–1,26) | 1,0000 |
| 30 | 770 | 278/482 | 163/288 | 1,08 | −5,92–8,07 | 1,0000 | 1,05 (0,77–1,42) | 1,0000 |
| 40 | 513 | 168/348 | 86/165 | −3,85 | −13,52–5,76 | 1,0000 | 0,88 (0,60–1,24) | 1,0000 |

Maçın tamamına göre yapılan sınıflama, uzun maçlara daha çok takas fırsatı verir. Erken kesitler yalnız o hamlenin sonuna ulaşan maçları kapsar ve daha sonra gelen takasları sınıflamaya katmaz. Ham fark, bu kesitlerde veya Elo ve turnuva ayarından sonra sağlam biçimde tekrarlanmadı. Kesitler de kendi ulaşan maç kümelerine koşulludur. [Landmark yaklaşımının metodolojik dayanağı](https://pmc.ncbi.nlm.nih.gov/articles/PMC10175158/)

## 9–10. Önceki pilota ne ekliyor?

Önceki iki taraflı pilotun yasal seçenekleri ve kök/koşullu rakip kalite tanımları korundu. Gerçek devamlar, bu fırsatların ne sıklıkla seçildiğini doğrudan ölçer. Bu ölçüm, varsayımsal dallardaki kalite sayısının ya da maç sonucunun yerine geçmez. Yüksek tercih oranı ile oyunun değerlendirme veya skor değişimi arasındaki ilişkiler motor bütçesine, eksik takiplere ve maç konumuna bağlıdır. Desteklenen sonuç, hamle uzayının yapısal ve davranışsal olarak ayrı ölçülebildiğidir. Bu pilot, bir taşı vermenin stratejik üstünlüğe veya beraberliğe neden olduğunu göstermez.

## Doğrulama ve yeniden çalıştırma

42 otomatik test geçti. 842 maç ve 932 takas özgün arşivlerden doğrulandı. Başlangıç B FEN’leri ve gerçek SAN/UCI devamı PGN ana hattıyla eşleşti. 10 doğrudan yeniden arama ve ters sıra karşılaştırması önceki uyumlu skorları doğruladı. Devam çağrısında mevcut ölçüm kontrol noktaları ve süre kaydı korundu. Maç ID’si kümelendirme birimidir. Güven aralıkları maç-bootstrap yüzdelikleridir. Bootstrap p değerleri merkezlenmiş iki taraflı yaklaşımdır. Beraberliğin ham testi Pearson veya gerekirse Fisher’dır. 2.000 tekrar ve Holm aile düzeltmesi kullanıldı. Küme güven aralıkları oyuncu ve turnuva düzeyinde ek bağımlılık düzeltmesi içermez.

```bash
export OPENBLAS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
PY=.venv/bin/python
WORK=../../work/continuation
"$PY" -m unittest discover -s tests -q
"$PY" continuation_games.py --twic ../../work/pilot/twic --results results --work "$WORK"
"$PY" continuation_engine.py gate --results results --work "$WORK"
"$PY" continuation_engine.py full --results results --work "$WORK"
"$PY" continuation_analysis.py --results results --work "$WORK"
"$PY" continuation_verify.py --results results --work "$WORK"
"$PY" continuation_report.py --results results --work "$WORK"
```

CSV’lerde sayısal oranlar 0–1 ölçeğindedir. `actual_moves.csv` PGN bitişlerini ayrı kayıt olarak saklar. `post_exchange_performance.csv` her oyuncu ve pencere için 600 satır içerir. `outcome_statistics.csv` sayısal ilişkiler, kategori sonuçları ve pilot rol kontrollerini içerir.
