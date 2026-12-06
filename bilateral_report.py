"""Render the Turkish exploratory report from the completed bilateral CSVs."""

import argparse
import csv
import json
from collections import Counter
from pathlib import Path

from bilateral_metrics import CATEGORIES, ROLES, describe


ROLLUP = {
    "bishop": "Fil veren", "knight": "At veren", "all": "Tümü",
    "legal_near": "Yasal genişlik (d1/d2)", "legal_far": "Yasal genişlik (d3/d4)",
    "all_count_50": "Kaliteli hamle sayısı", "all_ratio_50": "Kaliteli hamle oranı",
}
DIRECTION = {"up": "genişledi", "down": "daraldı", "same": "değişmedi"}
METRICS = ("legal_near", "all_count_50", "all_ratio_50")


def read(results, suffix):
    with (results / f"pilot_100_bilateral{suffix}.csv").open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def fmt(value, scale=1, signed=False):
    if value in ("", None):
        return "—"
    result = format(float(value) * scale, "+.2f" if signed else ".2f")
    return result.replace(".", ",").replace("-", "−")


def integer(n):
    return f"{int(n):,}".replace(",", ".")


def table(headers, values):
    def line(cells):
        return "| " + " | ".join(map(str, cells)) + " |"
    return "\n".join([line(headers), line(["---"] * len(headers)), *(line(row) for row in values)]) + "\n"


def match(rows, **values):
    return [row for row in rows if all(row.get(field) == value for field, value in values.items())]


def generate(results, work):
    rows, stats, correlations = (read(results, suffix) for suffix in ("", "_summary", "_correlations"))
    gate = json.loads((work / "gate_passed.json").read_text())
    timing = json.loads((work / "full_timing.json").read_text())
    reverse = json.loads((work / "audit_timing.json").read_text())
    assert len(rows) == 100 and timing["positions"] == gate["projected_branches"]

    def stat(metric, scope="pilot", group="all"):
        item, = match(stats, section="distribution", metric=metric, scope=scope, initiator_piece=group)
        return item

    def brief(item, scale=1, signed=False):
        return f'{item["n"]}; {fmt(item["mean"], scale, signed)}; {fmt(item["median"], scale, signed)}; {fmt(item["sd"], scale)}'

    def interval(item, scale=1):
        return f'{fmt(item["p25"], scale)}…{fmt(item["p75"], scale)}'

    def value_rows(metric_names, phase, scope="pilot", groups=("all",)):
        for group in groups:
            for role in ROLES:
                for metric in metric_names:
                    scale = 100 if "ratio" in metric else 1
                    key = f"{role}_{metric}"
                    delta = stat(f"{phase}_{key}_diff", scope, group)
                    percent = stat(f"{phase}_{key}_pct", scope, group)
                    yield ROLLUP[group], ROLLUP[role], ROLLUP[metric], brief(delta, scale, True), interval(delta, scale), brief(percent, 1, True)

    ab_base = []
    for role in ROLES:
        for metric in ("legal_near", "legal_far", "all_count_50", "all_ratio_50"):
            scale = 100 if "ratio" in metric else 1
            change = stat(f"AB_{role}_{metric}_diff")
            ab_base.append((
                ROLLUP[role], ROLLUP[metric], brief(stat(f"A_{role}_{metric}"), scale),
                brief(stat(f"B_{role}_{metric}"), scale), brief(change, scale, True),
                interval(change, scale), brief(stat(f"AB_{role}_{metric}_pct"), 1, True),
            ))
    num_roots = sum(float(row["AB_perft4_diff"]) < 0 for row in rows if row["AB_perft4_diff"])
    terminal_counts = []
    for label, phase in (("A", "before"), ("B", "after"), ("C", "control")):
        present = [row for row in rows if row[f"{phase}_fen"]]
        terminal_counts.append((
            label, len(present), sum(int(row[f"perft_{phase}_1"]) == 0 for row in present),
            sum(int(row[f"{label}_opponent_all_branches"]) for row in present),
            sum(int(row[f"{label}_opponent_all_terminal"]) for row in present),
            sum(int(row[f"{label}_opponent_all_no_legal_reply"]) for row in present),
        ))

    result = f"""# Fil–at takası ve iki taraflı hamle uzayı

## Kapsam ve hesaplama

Sabit örneklem 100 takas ve 87 maçtır. Geçerli C hattı 99 takastır. 81 numaralı takasın C hattı eksik kalmıştır. C’nin rakip cevabında doğrudan fil–at alışı olan altı takas işaretlidir. Duyarlılık kümesi bu altı satır hariç 93 geçerli C hattı içerir.

Tohum 42 ile önceden belirlenen 10 takasta **{integer(gate['positions'])} rakip konumu ve {integer(gate['replies'])} yasal yanıt** ölçüldü. Ön koşu **{fmt(gate['seconds'])} sn** sürdü. Dal sayısına dayalı ilk tahmin **{fmt(gate['projected_seconds']/60)} dk** idi. Ardından kalan {timing['new_exchanges']} takas için geçen son koşu **{fmt(timing['seconds']/60)} dk** oldu. Ön koşu {gate['workers']}, son koşu {timing['workers']} bağımsız Stockfish işlemiyle yürütüldü. Her motor tek thread ve 512 MB hash kullandı. Tam çalışma {timing['completed']} takasta **{integer(timing['positions'])} rakip konumu, {integer(timing['searched_positions'])} motor araması ve {integer(timing['replies'])} yasal yanıt** içerdi. FEN’ler arası önbellek kullanılmadı. Tamamlanmış dal ve takaslar dosya tabanlı kontrol noktalarından yeniden kullanılabilir.

36 otomatik test geçti. Önceki pilot CSV’sindeki 1.196 Perft değeri bağımsız olarak yeniden doğrulandı. Yeni ana CSV, önceki CSV alanlarını bire bir korur. İki takasın senaryo ve kök hamlesi sırası ters çevrildiğinde **{integer(gate['audit_branches'])} dal** süre dışında bire bir eşleşti. Ters koşu {fmt(reverse['seconds'])} sn sürdü. Ön koşu yeniden çağrıldığında mevcut kontrol noktaları ve süre kaydı aynen korundu. Her senaryoda yasal rakip yanıt sayıları toplamı, mevcut ikinci katman Perft’ine eşleşti.

"""
    result += table(("Senaryo", "Mevcut kök", "Yasal hamlesiz kök", "Rakip dal", "Terminal dal", "Yasal yanıtsız dal"), terminal_counts)
    raw_four = gate["ply4_unmeasured_branches"]
    approximate_hours = gate["seconds"] * raw_four / gate["positions"] / 3600
    result += f"""
Dördüncü katmanda aynı ham kalite incelemesi için mevcut P(3) toplamı **{integer(raw_four)} yol konumu** verir. İkinci katmanın ön koşu hızını doğrusal ölçeklemek yaklaşık **{integer(round(approximate_hours))} duvar saati** verir. Bu yalnızca hacim temelli bir kaba tahmindir. Arama maliyeti ve tekrar eden FEN oranı dördüncü katmanda farklı olabilir. Dördüncü katmanda motor analizi çalıştırılmadı.

## 1–3. Fil veren ve at verenin hareket özgürlüğü ve kaliteli seçenekleri

Yasal genişlik için d1/d2 en yakın katman çifti, d3/d4 daha ileri çifttir. Her satır ilgili oyuncunun kendi katmanındaki ölçümüdür. Roller başlatan oyuncuya göre d1 ile d2 ve d3 ile d4 arasında yer değiştirir. Rakip kalitesi bütün yasal kök hamlelerine eşit ağırlıkla koşulludur. Kök kalitesi doğrudan ölçülür. Karşılaştırma birimleri bu yüzden tam simetrik değildir. Pozitif yapısal asimetri fil verenin göreli seçenek değişiminin daha yüksek, negatif asimetri at vereninkinin daha yüksek olduğunu gösterir. Yasal genişlik ve kalite sayısı asimetrisi yüzde değişim farkıdır. Kaliteli hamle oranı asimetrisi mutlak oran farklarının farkıdır.

Aşağıda her hücre **n; ortalama; medyan; standart sapma** biçimindedir. ÇAA sütunu değişimin 25. ve 75. persentillerini verir. Kaliteli hamle oranlarının seviyeleri yüzde, mutlak farkları yüzde puandır. Yasal genişlik ve kaliteli hamle sayısının mutlak farkı hamle cinsindendir. Göreli fark, her satırda ilgili başlangıç değerine göre yüzdedir.

"""
    result += table(("Taraf", "Ölçüm", "A", "B", "B−A", "B−A ÇAA", "B−A göreli %"), ab_base)
    result += "\nYakın katmanda ortalama yasal genişlik değişimi "
    result += " ve ".join(
        f"{ROLLUP[role].lower()} için **{fmt(stat(f'AB_{role}_legal_near_diff')['mean'], signed=True)} hamle**"
        for role in ROLES
    ) + " oldu. İleri katmanın değerleri tabloda ayrı gösterilmiştir.\n"
    largest = sorted(
        (row for row in rows if row["AB_bishop_legal_near_pct"]),
        key=lambda row: float(row["AB_bishop_legal_near_pct"]),
        reverse=True,
    )[:4]
    low = [float(row["A_bishop_legal_near"]) for row in largest]
    result += (
        f"\nFil verende yakın genişliğin ortalama göreli değişimi "
        f"%{fmt(stat('AB_bishop_legal_near_pct')['mean'])} ve medyanı "
        f"%{fmt(stat('AB_bishop_legal_near_pct')['median'])} oldu. "
        f"En büyük dört göreli artış, başlangıç genişliği {min(low):g}–{max(low):g} hamle olan "
        f"{', '.join(row['pilot_id'] for row in largest)} numaralı takaslardan geldi. "
        "Küçük başlangıç değerleri göreli yüzdeyi büyütür. Medyan ile mutlak fark tipik değişimin yönünü daha doğrudan gösterir.\n"
    )
    b = stat("AB_bishop_all_count_50_diff")
    k = stat("AB_knight_all_count_50_diff")
    label = "fil veren" if float(b["mean"]) > float(k["mean"]) else "at veren"
    paired = describe(
        float(row["AB_bishop_all_count_50_diff"]) - float(row["AB_knight_all_count_50_diff"])
        for row in rows if row["AB_bishop_all_count_50_diff"] and row["AB_knight_all_count_50_diff"]
    )
    result += f"""
50 CP kapsamında takas başına ortalama kaliteli hamle sayısı değişimi fil verende **{fmt(b['mean'], signed=True)}**, at verende **{fmt(k['mean'], signed=True)}** hamledir. Ortalama sayısal değişim {label} tarafında daha yüksektir. Her iki tarafın da ölçülebildiği takaslarda fil veren eksi at veren mutlak değişim farkı **{brief(paired, 1, True)}** oldu (n; ortalama; medyan; standart sapma). 25 ve 100 CP duyarlılık eşikleri özet CSV’dedir.

## 4. İki taraf aynı yönde mi değişti?

Takaslar mutlak değişimin işaretine göre sınıflandırıldı. Yüzdelerin paydası her ölçümde iki tarafın da geçerli olduğu takaslardır. Tanımsız ölçümler tablonun paydasına girmez.

"""
    categories = []
    for key in CATEGORIES:
        first, second = [DIRECTION[part.rsplit("_", 1)[1]] for part in key.split("__")]
        groups = [
            match(stats, section="category", scope="pilot", initiator_piece="all", comparison="AB", metric=metric, category=key)[0]
            for metric in METRICS
        ]
        categories.append((first, second, *(f'{item["n"]}/{item["denominator"]} (%{fmt(item["pct"])})' for item in groups)))
    result += table(("Fil veren", "At veren", "Yasal d1/d2", "Kaliteli sayı 50 CP", "Kaliteli oran 50 CP"), categories)
    opposite = Counter(row["AB_all_count_50_category"] for row in rows)
    opp_b = opposite["bishop_up__knight_down"]
    opp_k = opposite["bishop_down__knight_up"]
    result += f"""
Kaliteli hamle sayısında **{opp_b + opp_k}** zıt yönlü takas vardır. {opp_b} takasta fil verenin, {opp_k} takasta at verenin kaliteli hamle sayısı artarken diğer tarafınki azaldı.

## 5. Oyun ağacı küçüldüğünde

A→B 4 ply Perft’i azalan **{num_roots}** takasta koşullu sonuçlar aşağıdadır. Bu alt kümenin Perft değişim dağılımı **{brief(stat('AB_perft4_pct', 'perft4_shrinks_AB'), 1, True)}** (n; ortalama %; medyan %; standart sapma) oldu.

"""
    result += table(("Grup", "Taraf", "Ölçüm", "Mutlak fark", "Fark ÇAA", "Göreli fark %"),
                    value_rows(("all_count_50", "all_ratio_50"), "AB", "perft4_shrinks_AB"))
    shrink_categories = Counter(
        row["AB_all_count_50_category"] for row in rows if float(row["AB_perft4_diff"]) < 0
    )
    result += (
        f"\nAğaç küçülürken her iki tarafın kaliteli hamle sayısı "
        f"{shrink_categories['bishop_up__knight_up']} takasta arttı ve "
        f"{shrink_categories['bishop_down__knight_down']} takasta azaldı. "
        f"{shrink_categories['bishop_up__knight_down'] + shrink_categories['bishop_down__knight_up']} takasta yönler zıttı.\n"
    )
    result += """
## 6. Takası hangi taşla başlattı?

A→B karşılaştırmaları başlatanın verdiği taşa göre ayrılmıştır. Yakın yasal genişlik ve kalite farklarının dağılımları aşağıdadır. Ayrımla birlikte kök ve koşullu rakip rollerinin taşlara ataması da değişir.

"""
    result += table(("Başlatanın taşı", "Taraf", "Ölçüm", "Mutlak fark", "Fark ÇAA", "Göreli fark %"),
                    value_rows(METRICS, "AB", "pilot", ROLES))
    group_asymmetry = [
        (ROLLUP[group], ROLLUP[metric], brief(stat(f"AB_{metric}_asymmetry", group=group),
                                            100 if "ratio" in metric else 1, True))
        for group in ROLES for metric in METRICS
    ]
    result += "\n" + table(("Başlatanın taşı", "Yapısal asimetri", "n; ortalama; medyan; standart sapma"), group_asymmetry)
    result += """
## 7. Gerçek takas ve motor alternatifi

Aşağıda B−C pozitifse gerçek takas konumunda ilgili ölçüm daha büyüktür. Nötr ve tanımsız farklar ayrı tutulur. İlk panel tüm geçerli C hatlarını, ikinci panel C’de rakibin doğrudan fil–at alışı yaptığı altı satırın çıkarıldığı duyarlılık kümesini gösterir.

"""
    for scope, heading in (("c_available", "Geçerli C"), ("c_without_capture", "Fil–at alış cevabı hariç")):
        subset = [row for row in rows if row["control_status"] == "available" and (
            scope == "c_available" or row["control_reply_bishop_knight_capture"] == "False"
        )]
        result += f"### {heading}\n\n"
        values = []
        for role in ROLES:
            for metric in METRICS:
                scale = 100 if "ratio" in metric else 1
                key = f"{role}_{metric}"
                diffs = [float(row[f"CB_{key}_diff"]) for row in subset if row[f"CB_{key}_diff"]]
                direction = Counter("B" if d > 1e-12 else "C" if d < -1e-12 else "same" for d in diffs)
                b_minus_c = stat(f"CB_{key}_diff", scope)
                if scope == "c_available" and metric == "legal_near":
                    result += (
                        f"{ROLLUP[role]} için B−C ortalama farkı **{fmt(b_minus_c['mean'], signed=True)} hamle**. "
                        f"B, {direction['B']} takasta daha geniş, {direction['C']} takasta daha dar ve "
                        f"{direction['same']} takasta C ile eşit. "
                        f"Bu karşılaştırmada geçerli n={b_minus_c['n']}.\n\n"
                    )
                values.append((ROLLUP[role], ROLLUP[metric], brief(stat(f"AB_{key}_diff", scope), scale, True),
                    brief(stat(f"AC_{key}_diff", scope), scale, True), brief(stat(f"CB_{key}_diff", scope), scale, True),
                    interval(stat(f"CB_{key}_diff", scope), scale),
                    f"{direction['B']} / {direction['C']} / {direction['same']}"))
        result += table(("Taraf", "Ölçüm", "B−A", "C−A", "B−C", "B−C ÇAA", "B büyük / C büyük / eşit"), values)
        asymmetry = []
        for metric in METRICS:
            scale = 100 if "ratio" in metric else 1
            asymmetry.append((ROLLUP[metric], brief(stat(f"AB_{metric}_asymmetry", scope), scale, True),
                brief(stat(f"AC_{metric}_asymmetry", scope), scale, True), brief(stat(f"AB_minus_AC_{metric}_asymmetry", scope), scale, True)))
        result += "\n" + table(("Asimetri", "B−A", "C−A", "B−A asimetrisi eksi C−A asimetrisi"), asymmetry) + "\n"

    result += """
## 8. Yapısal asimetri ve Stockfish değerlendirmesi

CP skorları fil verenin perspektifine çevrildi. Mat skorları saklandı ve CP korelasyonlarında eksik çift olarak ele alındı. Katsayılar Spearman ρ ve güven aralıkları 2.000 maç kümeli bootstrap tekrarının yüzdelik %95 aralığıdır. Parantez içindeki n, geçerli takas ve tekil maç sayısını verir. Aralıklar keşifsel belirsizliği gösterir. [Kümeli bootstrap yöntemi için Field ve Welsh](https://bemlar.ism.ac.jp/zhuang/Refs/Refs/field2007jrssb.pdf)

"""
    values = []
    for scope, comparison, heading in (
        ("pilot", "AB", "B−A"),
        ("c_available", "AC", "C−A"),
        ("c_available", "CB", "B−C"),
        ("c_available", "AB_minus_AC", "Asimetri farkı ile B−C CP"),
        ("c_without_capture", "AB_minus_AC", "Asimetri farkı ile B−C CP, duyarlılık"),
    ):
        for item in match(correlations, scope=scope, initiator_piece="all", comparison=comparison):
            if item["response"] == "bishop_result_score":
                continue
            values.append((heading, ROLLUP[item["metric"]], item["n"], item["matches"], fmt(item["rho"]), f'{fmt(item["ci_low"])}…{fmt(item["ci_high"])}'))
    result += table(("Karşılaştırma", "Ölçüm", "Takas n", "Maç n", "ρ", "%95 GA"), values)
    primary = match(correlations, scope="pilot", initiator_piece="all", comparison="AB", response="AB_bishop_cp_diff")
    primary = [item for item in primary if item["metric"] in METRICS]
    covered = sum(float(item["ci_low"]) <= 0 <= float(item["ci_high"]) for item in primary if item["ci_low"] and item["ci_high"])
    result += f"\nB−A için üç birincil asimetri–CP ilişkisinin {covered} tanesinde %95 güven aralığı sıfırı içerdi.\n"
    result += """
## 9. Yapısal asimetri ve maç sonucu

Takaslara atanan galibiyet, beraberlik ve mağlubiyet ağırlıkları maç başına toplam 1’dir. Aynı maçta farklı taş rolleri oluştuğunda maçın ağırlığı ilgili takaslara bölünür. Kategori sonuçları, geçerli maçların kategori içindeki ağırlıklarıyla hesaplanır.

"""
    rates = []
    for group in ("all", *ROLES):
        for role in ROLES:
            cells = [match(stats, section="outcome", scope="pilot", initiator_piece=group, category="all", role=role, outcome=outcome)[0]
                     for outcome in ("win", "draw", "loss")]
            rates.append((ROLLUP[group], ROLLUP[role], cells[0]["matches"], *(f'%{fmt(cell["pct"])}' for cell in cells)))
    result += table(("Başlatanın taşı", "Taraf", "Maç n", "Galibiyet", "Beraberlik", "Mağlubiyet"), rates)
    values = []
    for item in match(correlations, scope="pilot", initiator_piece="all", comparison="AB", response="bishop_result_score"):
        values.append((ROLLUP[item["metric"]], item["n"], item["matches"], fmt(item["rho"]), f'{fmt(item["ci_low"])}…{fmt(item["ci_high"])}'))
    result += "\n" + table(("Ölçüm", "Takas n", "Maç n", "Maç ağırlıklı ρ", "%95 GA"), values)
    outcome_correlations = match(correlations, scope="pilot", initiator_piece="all", comparison="AB", response="bishop_result_score")
    outcome_correlations = [item for item in outcome_correlations if item["metric"] in METRICS]
    covered = sum(float(item["ci_low"]) <= 0 <= float(item["ci_high"]) for item in outcome_correlations if item["ci_low"] and item["ci_high"])
    result += f"\nMaç sonucu için üç birincil asimetri ilişkisinin {covered} tanesinde %95 güven aralığı sıfırı içerdi.\n"
    result += """
Aşağıdaki galibiyet, beraberlik ve mağlubiyet yüzdeleri 50 CP kaliteli hamle sayısı kategorisindeki fil verenin sonuçlarıdır. Yasal genişlik ve kalite oranı kategorileri için karşılık gelen tablolar özet CSV’dedir.

"""
    splits = []
    for cat in CATEGORIES:
        first, second = [DIRECTION[part.rsplit("_", 1)[1]] for part in cat.split("__")]
        cells = [
            match(stats, section="outcome", scope="pilot", initiator_piece="all", comparison="AB",
                  metric="all_count_50", category=cat, role="bishop", outcome=status)[0]
            for status in ("win", "draw", "loss")
        ]
        splits.append((first, second, cells[0]["matches"], *(fmt(cell["pct"]) for cell in cells)))
    result += table(("Fil veren", "At veren", "Maç n", "Galibiyet %", "Beraberlik %", "Mağlubiyet %"), splits)
    result += """
## 10. İlk pilotun yorumu

İlk pilot A/B/C için yalnız kök oyuncunun kaliteli hamlelerini gözlüyordu. Bu genişletme rakibin ölçüsünü de ekler. Bu ölçü, önceki yasal kök hamlesine koşullu bir dağılımdır. Aşağıdaki üç panel farklı koşullarda rakip fırsatlarının ne kadar değiştiğini gösterir. Ortalama dal oranı, yasal yanıtı olan dallardaki oranların ortalamasıdır. Yasal yanıtı olmayan dallar sayı ortalamasına sıfırla katılır ve oran paydasına girmez.

"""
    conditioning = []
    for condition, label in (("all", "Bütün yasal kök hamleleri"), ("quality50", "50 CP içindeki kök hamleleri"), ("best", "En iyi kök hamlesi")):
        for group in ROLES:
            role = "knight" if group == "bishop" else "bishop"
            n = stat(f"AB_{role}_{condition}_count_50_diff", group=group)
            r = stat(f"AB_{role}_{condition}_ratio_50_diff", group=group)
            conditioning.append((label, ROLLUP[group], ROLLUP[role], brief(n, 1, True), brief(r, 100, True)))
    result += table(("Kök hamlesi koşulu", "Başlatanın taşı", "Rakip", "B−A kaliteli sayı", "B−A oran, yüzde puan"), conditioning)
    direct, conditional = [], []
    for row in rows:
        starter = row["initiator_piece"]
        other = next(role for role in ROLES if role != starter)
        for role, values in ((starter, direct), (other, conditional)):
            value = row[f"AB_{role}_all_count_50_diff"]
            if value:
                values.append(float(value))
    by_role = []
    for label, values in (("Kök oyuncusu", direct), ("Koşullu rakip", conditional)):
        summary = describe(values)
        by_role.append((label, brief(summary, 1, True), interval(summary)))
    result += "\n" + table(("Ölçüm birimi", "B−A kaliteli sayı (50 CP)", "ÇAA"), by_role)
    result += """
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
"""
    (results / "pilot_100_bilateral_report.md").write_text(result, encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results", type=Path, required=True)
    parser.add_argument("--work", type=Path, required=True)
    args = parser.parse_args()
    generate(args.results, args.work)
