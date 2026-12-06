# 100 takaslık pilot protokolü

Örneklem ve ayarlar ilk motor koşusundan önce 2 Aralık 2026 tarihinde kaydedildi.

## Uygunluk ve örnekleme

- Kaynak, [TWIC haftalık arşivi](https://theweekinchess.com/twic). İndirme URL’leri, arşiv ve PGN SHA-256 değerleri ve klasik zaman kontrolü dayanakları `data_sources.md` dosyasındadır.
- İki oyuncu da TWIC PGN’sinde GM ve Elo ≥2500 olmalıdır. Geçerli bitiş işareti, varsa `Result` etiketiyle uyumlu olmalıdır. Ayrı kaynaklarla doğrulanan beş turnuvanın yalnız ana klasik turları (tam Event adı, maç tarihi, tur numarası) kapsanır. TWIC’deki ham `TimeControl` ve `time_class` korunur. Klasik uygunluğun dış kaynak kanıtı `verified_time_control` ve `time_control_source` alanlarındadır.
- Yinelenen maçlar, turnuva ve ana tur ile beyaz/siyah FIDE kimliği birleşiminden veya aynı tarih, oyuncular, başlangıç FEN’i ve UCI hamle dizisiyle saptanır. FIDE kimliği yoksa normalize oyuncu adı kullanılır. Aynı maçın ilk arşiv kaydı tutulur, içerik çelişirse hazırlık durur.
- Cap 2 ve seed 42. Sayı sınırını aşan maçlarda takaslar yerine koymadan örneklenir. Sonra ikinci, seed 42 ile başlatılan üreteçle turnuva sırası ve her turnuvanın adayları karıştırılır. Turnuvalara sırayla bir yer verilir. O turnuvada iki oyuncudan daha sık görülenin örneklem sayısı, ardından iki oyuncunun toplam sayısı en küçük olan aday alınır. Eşitlikte karıştırılmış sıra kullanılır. Ölçüm sonucu seçimde kullanılmaz.
- Sabit örneklem `pilot_sample.csv`. SHA-256 `3b46ecbd7e12d97af61b70ad91edc6719c899f30a0ccc70126099e9c9673851b`. Örneklem yetersizse hazırlık durur.

## Konumlar ve ölçümler

- A gerçek takas öncesi, B ardışık iki yarım hamlede tamamlanan gerçek takas sonrası. C, A’da fil–at ve at–fil alışları dışındaki en iyi motor hamlesi ve ara FEN’den rakibin en iyi motor cevabı sonrası. C tamamlanamazsa durum kodu ve eksik alanlar kaydedilir. `control_reply_bishop_knight_capture` C’de ikinci hamlenin bir fil–at veya at–fil alışı olup olmadığını gösterir. C cevabı yoksa alan boştur.
- Stockfish 19, Threads=1, Hash=512 MB, temel değerlendirme ve C seçimi depth=22. Temel motor skoru beyaz perspektifindendir. Her bağımsız arama `Clear Hash` ve `ucinewgame` ile başlar. Motor yürütülebilir dosyası SHA-256 `a8ccf064cfd6007607106df20459708566e4d94f6e9c1afbcfcdb50f8edc82b6`. Python 3.14.10, chess 1.11.2.
- Perft 1–4 ply yasal hamle dizisi sayısıdır. Birincil kombinatorik metrik A’ya göre 4 ply Perft değişimidir. A→B ve A→C ayrı raporlanır. Aynı oyuncunun farklı katmanları ayrı saklanır. Hamle sırası yasal ilerler.
- Kök kalite araması depth=12 ve bütün yasal kök hamleleri için MultiPV kullanır. Her yasal hamle hedef derinlikte bir kesin skorla kapsanmalıdır. Kalite yalnız kökte hamlesi gelen oyuncuya aittir. CP farkı o oyuncunun perspektifindeki en iyi skora göredir. Birincil eşik 50 CP, duyarlılık eşikleri 25 ve 100 CP. En iyi skor matsa eşiklerde yalnızca aynı sonuç ve mesafedeki matlar yer alır. CP kazandıran matın altında, kaybettiren matın üzerindedir. Matlar CP’ye dönüştürülmez ve karşılaştırılabilir CP skoru yoksa CP kaybı boştur. Mat skorlu yasal hamleler paydada kalır.

## Analiz sırası denetimi

Tam örneklem A→B→C sırasıyla ölçülür. Örnekleme üretecinden turnuva başına iki takas ölçümlerden önce seçilerek C→B→A sırasıyla tekrar ölçülür. Takas kimlikleri 3, 10, 24, 27, 36, 45, 46, 48, 57, 89. Süre ve sıra etiketi dışındaki CSV alanları bire bir karşılaştırılır. C hattı iki koşuda da A/B/C ölçümlerinden önce kurulur.
