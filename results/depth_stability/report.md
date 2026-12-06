# Stockfish arama derinliği ve kaliteli hamle kümesi

Tohum 42 ile seçilen 10 pilot takasında 30 yasal kök konumu, 120 ayrı arama ve 3688 hamle skoru kaydedildi. 0 senaryo eksik ve 0 kök yasal hamlesizdi. Bu konumlar manifestte korunur ve küme karşılaştırmasına girmez.

Sabit bir konumda iki derinliğin 50 CP kümeleri karşılaştırıldı. Jaccard, ortak hamlelerin sayısının iki kümenin birleşimindeki hamle sayısına oranıdır. 1 değeri bire bir aynı üyeliği gösterir. 22, karşılaştırmanın en derin bütçesidir. Bütün sonuçlar kökte sırası gelen oyuncuya aittir.

| Derinlikler | Konum | Ort. Jaccard | Medyan | En düşük | Aynı küme | Aynı sayım |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 8 ve 12 | 30 | 0,737 | 0,789 | 0,167 | 8 | 10 |
| 8 ve 16 | 30 | 0,728 | 0,809 | 0,056 | 10 | 11 |
| 8 ve 22 | 30 | 0,680 | 0,683 | 0,111 | 10 | 14 |
| 12 ve 16 | 30 | 0,811 | 1,000 | 0,050 | 17 | 17 |
| 12 ve 22 | 30 | 0,793 | 0,903 | 0,100 | 14 | 14 |
| 16 ve 22 | 30 | 0,821 | 0,958 | 0,333 | 15 | 15 |

## Takas farkının yönü

Her takasta 50 CP kümesinin B ve C sayısından A sayısı çıkarıldı. Artış, azalış ve eşitliğin 22 derinliğindeki yönüyle eşleşmesi aşağıdadır.

| Kontrast | Derinlik | Yönü aynı | Geçerli takas |
| --- | ---: | ---: | ---: |
| A→B | 8 | 9 | 10 |
| A→B | 12 | 8 | 10 |
| A→B | 16 | 9 | 10 |
| A→C | 8 | 4 | 10 |
| A→C | 12 | 8 | 10 |
| A→C | 16 | 9 | 10 |

## Denetim ve süre

Ölçülen d12 kök skorları sabit pilotla bire bir eşleşti. İlk uygun A kökü ters derinlik sırasında yeniden arandı ve dört sonuç süre alanı dışında bire bir eşleşti.

Bu çağrının duvar süresi 4,460 dk. Dört ek denetim araması dâhildir. Yarım kalmış bir çağrı sürdürülürse duvar süresi son çağrıyı gösterir.

Konumlar aynı takastan, takaslar aynı maçtan gelebilir. Bu sonuçlar kurulum denemesi ve örneklem betimlemesidir. Rakip dallarının kalite kararlılığı, maç sonuçları ve geniş örneklem bu koşuda ölçülmedi. Önceki pilot tabloları girdi olarak kullanıldı.
