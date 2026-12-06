# Fil–at takası — geniş ölçekli doğrulama

| Küme | Planlanan takas | Tekil maç | Ölçülen takas |
| --- | --- | --- | --- |
| independent | 770 | 479 | 770 |
| pilot | 100 | 87 | 100 |
| pilot_match_other | 62 | 50 | 62 |

Kaynak 842 maçtır. 932 takasın kaynak kaydı doğrulandı. 761 eşleşme için kontrol ölçümü var. 31654 gerçek devam hamlesi kaydedildi.

Aday taraması kontrol noktası 5557/5557. Önceki pilotun örneklem ve motor dosyaları korunmuştur. İki motor konumunda ters arama sırası ve ara telemetri filtresi final hamle skorlarını değiştirmedi (4 arama). 932 eşleştirme kararı aynı başlangıç ölçümlerinden yeniden üretildi. Önceki 100 pilot satırının A/B 50 CP değişimleri ve 10 ply takip değerlendirmeleri önceki kaynaklarla eşleşti.

Ön koşu 6 takas ve 5 tekil kontrol içerdi. Aday taraması 16,69 sn, ölçüm 125,32 sn sürdü. Ölçümde 689 yeni aramanın 528 tanesi koşullu rakip kalite aramasıydı. Kaba tahmin aday taraması için 36,80 dakika, 14 işçide A/B ve gerçek devam için ek 143,67 dakikadır. Asıl süre eşleşme payı, konum ve yük dengesine bağlıdır.

Tam ölçüm sürerken kullanıcının isteğiyle CPU sınırı 12 ardından 14 mantıksal işlemci olarak uygulandı. Stockfish arama bütçeleri korundu ve ölçüm yeniden başlatılmadı.

## Birincil hipotez

Bağımsız grupta 732 geçerli takas ve 466 maç vardı. 50 CP mutlak seçenek kazancı farkında bir hamlelik artış başına B→10 ply değerlendirme eğimi **0,21 CP** (%95 GA −2,08 ile 2,12, p=0,84596).

Bağımsız örneklemde 38 takas 10 ply sonuna ulaşmadı. Tam takipli 0 takasta iki sayısal CP değeri yoktu.

Beş hamlelik kazanç farkına ölçeklendiğinde tahmin 1,05 CP ve %95 aralık −10,39 ile 10,61 CP. Bootstrap çözünürlüğü 20.000 geçerli tekrar için 1/20.001’dir.

Bu test, önceden belirlenen pozitif yön için yeterli kanıt sunmadı. Etki aralığı pratik olarak olası büyüklükleri gösterir.

Çalışmanın katkısı aynı tanımlarla ölçülen seçenek değişimleri ve bunların belirsizlik aralıklarıdır. Sıfıra yakın bir tahminin yorumu aralığın genişliğine bağlıdır. Dar bir aralık bazı büyük ilişkileri dışarıda bırakabilir; geniş bir aralık ölçümün çözünürlük sınırını gösterir.

Oyuncu paylaşımını hesaba katan duyarlılık aralığı −1,86 ile 2,28 CP. Turnuva çıkarma sonuçları birincil CSV’nin ayrı satırlarındadır. [Dyadik standart hata](https://www.cambridge.org/core/journals/political-analysis/article/abs/clusterrobust-variance-estimation-for-dyadic-data/D43E12BF35240100C7A4ED3C28912C95)

## Eşleşmiş kontrol ve pilot

Bağımsız 770 takastan 631 tanesi eşleşti. 551 kontrol aynı turnuvadan, 80 kontrol başka turnuvadan geldi. 139 takas toleranslar içinde uygun kontrol bulamadı. Eşleşen takasların aday tabanında en büyük mutlak standartlaştırılmış fark 0,51, eşleştirme sonrasında 0,18 idi.

| Analiz | Alt küme | Ölçü | n | Etki | %95 GA | p | Holm p |
| --- | --- | --- | --- | --- | --- | --- | --- |
| descriptive_slope | all | kazanç eğimi | 886 | 0,70 | −1,66…2,99 | — | — |
| descriptive_slope | pilot | kazanç eğimi | 93 | 0,69 | −4,13…6,92 | — | — |
| descriptive_slope | pilot_match_other | kazanç eğimi | 61 | 12,03 | −1,21…41,51 | — | — |
| paired_role_description | independent | delta_oriented_quality_50 | 631 | 0,62 | −0,01…1,24 | — | — |
| paired_role_description | independent | delta_other_quality_50 | 631 | 1,40 | 0,93…1,88 | — | — |
| paired_treatment_minus_control | independent | gain_50 | 631 | −0,79 | −1,26…−0,33 | 0,00090 | 0,00360 |
| paired_treatment_minus_control | independent | delta_perft4 | 631 | −413107,03 | −479406,88…−346038,54 | 0,00005 | 0,00025 |
| paired_treatment_minus_control | independent | preferred_pool_50_10 | 626 | 0,01 | −0,00…0,02 | 0,20794 | 0,41588 |
| control_slope | independent | kazanç eğimi | 603 | 1,31 | −0,29…3,14 | 0,13444 | 0,40333 |
| paired_slope_interaction | independent | kazanç eğimi | 1182 | −0,99 | −3,79…1,47 | 0,45463 | 0,45463 |

Eşleşmiş tercih farkı 0–1 ölçeğindedir. Takassız olanlarda fil veren eşleştirilmiş rol yönüyle temsil edilir. Takas-kontrol eğim etkileşimi, takip değerlendirmesi ile kalite kazancı bağının farklı olup olmadığını sınar. Eşleşme dışında kalanlar ve 10 ply ulaşmayanlar tabloların örneklem sayılarına yansır.

| Kontrol maçının tekrarı dâhil duyarlılık | Vaka maç n | Kontrol maç n | %95 GA | p |
| --- | --- | --- | --- | --- |
| gain_50 | 431 | 392 | −1,601…0,001 | 0,05385 |
| delta_perft4 | 431 | 392 | −527752,819…−297683,576 | 0,00005 |
| preferred_pool_50_10 | 428 | 391 | −0,011…0,025 | 0,45813 |
| paired_slope_interaction | 412 | 375 | −6,492…3,400 | 0,64212 |

## Ölçümün tekrarı ve pratik yorumu

| Küme | Toplam | Perft azaldı | İki tarafın kalite sayısı arttı / ölçülebilen daralma |
| --- | --- | --- | --- |
| Önceki pilot | 100 | 84 | 35/83 |
| Bağımsız takaslar | 770 | 679 | 295/679 |
| Eşleşmiş takaslar | 631 | 553 | 260/553 |
| Eşleşmiş takassız geçişler | 631 | 293 | 120/293 |

Oranlar Perft’in azaldığı alt kümeleri betimler. Oyun ağacının daralırken iki tarafın işlevsel seçeneklerinin artması bağımsız takaslarda yeniden görüldü. Benzer örnekler takassız geçişlerde de görüldüğünden, bu örüntüyü fil–at takasına özgü saymak için bu betimsel ölçüm yeterli değildir.

Takas grubunda dört ply Perft medyan değişimi %−25,41 idi. ÇAA %−37,56 ile %−12,27, n=631. Takassız geçiş grubunda dört ply Perft medyan değişimi %1,85 idi. ÇAA %−15,39 ile %19,04, n=631.

Eşleşmiş işlevsel seçenek asimetrisi farkı −0,79 hamleydi. Kontrol maçının tekrarını da içeren aralık −1,601 ile 0,001 arasındaydı. Oynanan kaliteli hamle oranındaki fark 0,68 yüzde puandı (iki maç tarafını hesaba katan %95 GA −1,11 ile 2,48). Bu ölçüler güçlü ve takasa özgü bir davranışsal ya da stratejik ayrışma göstermedi. Kombinatorik Perft farkı ise kontrol tekrarı duyarlılığında da aynı yönde kaldı.


Tam koşunun aday taraması 21,11 dakika, ölçüm 221,20 dakika sürdü.

Ön koşu dâhil 151.793 yeni motor araması yapıldı. Ters sıra denetimindeki dört arama bu sayıya eklenir. 46 otomatik test geçti. Eşleştirme ölçülen başlangıç değişkenlerine dayanır ve tek başına nedensel yorum sağlamaz. Maç düzeyi bootstrap ana testtir. [Denge tanısı yöntemi](https://doi.org/10.1002/sim.3697)

## Yeniden çalıştırma

Proje dizininde:

```bash
export OPENBLAS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
PY=.venv/bin/python
WORK=../../work/validation
"$PY" validation_data.py --project . --twic ../../work/pilot/twic --work "$WORK"
"$PY" validation_engine.py gate --project . --work "$WORK"
"$PY" validation_engine.py full --project . --work "$WORK"
"$PY" validation_analysis.py --project . --work "$WORK"
```

[Önceden kaydedilen protokol](validation_protocol.md)
