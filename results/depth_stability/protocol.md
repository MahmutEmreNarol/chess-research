# Stockfish derinliğine duyarlılık deneyi

Bu ilk koşu, bir konumda 50 CP eşiğine giren yasal hamle kümesinin Stockfish arama derinliğine duyarlılığını ölçer. Sabit 100 takaslık pilottan, turnuva adları ve her turnuvanın pilot kimlikleri sıralanarak, Python Random(42) ile turnuva başına iki takas alınır. Seçim yeni motor sonuçlarına bağlı değildir.

Mevcut A, B ve C FEN’lerinin kökleri kullanılır. Oyuncu sırası değişmez. C eksikse veya kökte yasal hamle yoksa durum manifestte tutulur. Bu koşunun gözlem birimi köktür. Koşullu rakip dallarına genelleme yapılmaz.

Her geçerli kök için 8, 12, 16 ve 22 derinliklerinde ayrı, tüm yasal hamleleri kapsayan MultiPV çalıştırılır. Stockfish 19 yürütülebilir dosyası pilotla aynı SHA-256 değerine sahiptir. Motor süreci başına bir iş parçacığı ve 512 MB hash kullanılır. Her arama öncesinde hash temizlenir ve yeni UCI oyun bağlamı açılır. Sabit eşik 50 CP’dir. Arkadaki mat skoru kuralı pilotla aynıdır. Derinlik 12, eski pilot hamle skorlarıyla bire bir karşılaştırılır. İlk geçerli A kökünde dört derinlik ters sırayla yeniden çalıştırılır.

Birincil ölçü küme Jaccard benzerliğidir. Ayrıca aynı üyeliğe ya da aynı hamle sayısına sahip kökler, giren ve çıkan hamleler, A→B ve A→C sayım değişiminin yönü raporlanır. Derinlik 22 en derin karşılaştırma düzeyidir. Çalışma betimseldir ve yalnız bu örneklem için sonuç üretir.

Proje kökünde çalıştırma:

```bash
python depth_stability.py --workers 4
```

Aynı çıktı klasörüyle yeniden çağırmak tamamlanmış aramaları tekrar etmeden sürdürür.
