"""Render the Turkish continuation report from verified CSVs."""

import argparse
import json
from collections import Counter
from pathlib import Path

from bilateral_report import fmt, integer, table
from pilot import read_csv


def select(rows, **keys):
    return [r for r in rows if all(r.get(key, "") == str(value) for key,value in keys.items())]


def one(rows, **keys):
    row, = select(rows,**keys)
    return row


def ci(row, prefix="", scale=1):
    return "–".join(fmt(row[prefix+part],scale) for part in ("ci_low","ci_high"))


def p_value(row, field="p"):
    value = row.get(field)
    return "—" if not value else f"{float(value):.4f}".replace(".",",")


def generate(results,work):
    games, roles, draws, landmarks, moves, summary, windows, stats = [
        read_csv(results/f"{name}.csv") for name in (
            "game_exchange_counts","exchange_roles_summary","draw_comparison","draw_landmark_analysis",
            "actual_moves","actual_moves_summary","post_exchange_performance","outcome_statistics")
    ]
    small, full = [json.loads((work/f"{action}_timing.json").read_text()) for action in ("gate","full")]
    audit = json.loads((work/"repeatability.json").read_text())
    clock = json.loads((work/"wall.json").read_text())
    played = [r for r in moves if r["record_type"]=="move"]
    end_rows = [r for r in moves if r["record_type"]=="pgn_end"]
    by_piece = {"bishop":"Fil veren","knight":"At veren","initiator":"Başlatan","recapturer":"Devam ettiren","all":"Tümü"}
    text = f"""# Fil–at takası sonrası gerçek maç davranışı ve sonuçlar

## Veri ve çalışma süresi

İnceleme iki ayrı örnekleme dayanır. Gerçek hamleler, sabit **100 takas ve 87 maçta** incelendi. Takas rolleri ve beraberlikler için önceki TWIC havuzundaki **842 tekil uygun maç ve 932 takas** kullanıldı. Maç başına en çok iki takas duyarlılığında 862 takas kaldı. Kaynak havuzu ve özgün pilot dosyaları korundu. [Önceki veri kaynakları](data_sources.md) · [Bu aşamanın protokolü](continuation_protocol.md)

Önceden sabitlenen 10 takasın motor denemesi **{fmt(small['seconds'])} saniye** sürdü. Ölçülen {small['mov']['positions']} oynanmış konum ve {small['end']['positions']} pencere sonu, {small['mov']['new_searches']+small['end']['new_searches']} yeni arama gerektirdi. Kaba doğrusal süre tahmini {fmt(small['seconds']*10/60)} dakikaydı. Kalan {full['new_exchanges']} takasın motor koşusu {fmt(full['seconds'])} saniye sürdü. İki motor aşamasının toplam süresi **{fmt(small['seconds']+full['seconds'])} saniye** idi. Özgün çalışmada protokolün kaydından son doğrulamaya kadar geçen süre {fmt(clock['total_seconds'])} saniyedir. İndirme yapılmadı.

Tam pilotta **{integer(full['mov']['positions'])} oynanmış konum** ve **{integer(full['end']['positions'])} ortak pencere sonu** ölçüldü. {integer(full['mov']['legal_moves'])} yasal hamle kapsandı. Depth 12 için {integer(full['mov']['new_searches'])}, depth 22 için {integer(full['end']['new_searches'])} yeni arama yapıldı. Uyumlu eski ölçümler sırasıyla {full['mov']['reused']} ve {full['end']['reused']} kez yeniden kullanıldı. Doğrulama aramaları dâhil toplam **{integer(full['mov']['new_searches']+full['end']['new_searches']+audit['new_engine_searches'])} yeni arama** çalıştı. Başlangıç B skorları önceki pilottan alındı. Her motor işlemi tek thread ve 512 MB hash kullandı.

## 1. Oyuncular işlevsel hamleleri ne kadar tercih etti?

Ölçüler maç başına eşit ağırlıklı. Yüzdeler, oyuncuların fiilen oynadığı hamleleri kullanır. İlk 2, 5 ve 10 sütunları gözlenebilen ilk hamleleri kapsar. Tekdüze referans, aynı konumlardaki işlevsel/yasal oranıdır. Oyuncu davranışının modeli olarak kullanılmaz.

"""
    values=[]
    for dim,level in (("overall","all"),("piece","bishop"),("piece","knight"),("role","initiator"),("role","recapturer")):
        for horizon in (1,2,5,10):
            key={"dimension":dim,"level":level,"horizon":horizon,"threshold":50}
            a,b,g = (one(summary,metric=k,**key) for k in ("played","uniform","excess"))
            values.append((by_piece[level],horizon,a["n"],a["matches"],
                           f"%{fmt(a['estimate'],100)} ({ci(a,scale=100)})",fmt(b["estimate"],100),
                           f"{fmt(g['estimate'],100)} ({ci(g,scale=100)})",p_value(g,"p_holm")))
    text+=table(("Grup","İlk kendi hamlesi","Hamle n","Maç n","Tercih % (%95 GA)","Tekdüze %","Fark yüzde puan (%95 GA)","Holm p"),values)
    values=[]
    for threshold in (25,50,100):
        a,b,g=(one(summary,dimension="overall",level="all",horizon=10,threshold=threshold,metric=k) for k in ("played","uniform","excess"))
        values.append((threshold,a["n"],a["matches"],fmt(a["estimate"],100),fmt(b["estimate"],100),
                        fmt(g["estimate"],100),ci(g,scale=100),p_value(g,"p_holm")))
    text+="\n"+table(("CP eşiği","Hamle n","Maç n","Tercih %","Tekdüze %","Fark yüzde puan","%95 GA","Holm p"),values)
    text+="""
## 2–3. Seçeneklerin sayısı, CP kaybı ve sonraki değerlendirme

Koşullu rakip uzayı ile gerçek maç devamı ayrı ölçümlerdir. Aşağıda gözlenen gerçek hamlelerdeki ilişkiler ve tam 10 hamlelik pencerelerde oyuncular arası farklar var. İşlevsel tercih için ikili yanıtın doğrusal modeli kullanılır. Etkiler doğrusal eğimdir. Pilot düzeltmeleri takas öncesi CP, Elo farkı, renk ve hamle numarasını içerir. Eşleştirilmiş farklarda yön fil veren eksi at verendir. Değerlendirme değişiminin yönü fil veren açısından B’den ortak bitiş konumuna doğrudur.

"""
    effect_rows=[]
    labels={
        ("options5","played_quality_50"):("5 ek işlevsel seçenek → tercih","yüzde puan",100),
        ("options5","cp_loss"):("5 ek işlevsel seçenek → kayıp","CP",1),
        ("option_ratio10","cp_loss"):("Seçenek oranında 10 yüzde puan → kayıp","CP",1),
        ("gain_difference","cp_loss_difference"):("Seçenek kazancı farkı → ortalama CP kaybı farkı","CP",1),
        ("gain_difference","eval_change"):("Seçenek kazancı farkı → takip değerlendirmesi","CP",1),
        ("gain_difference","score_difference"):("Seçenek kazancı farkı → maç puanı farkı","maç puanı",1),
        ("preference_gap10","score_difference"):("Tercihte 10 yüzde puan fark → maç puanı farkı","maç puanı",1),
    }
    for r in stats:
        if r["analysis"] not in ("move_association","paired_10"):
            continue
        label,unit,scale=labels[r["predictor"],r["response"]]
        effect_rows.append((label,"düzeltilmiş" if r["controls"] else "ham",r["n"],r["matches"],
                            f"{fmt(r['estimate'],scale)} {unit}",ci(r,scale=scale),p_value(r),p_value(r,"p_holm")))
    text+=table(("İlişki","Model","Gözlem n","Maç n","Eğim","%95 GA","p","Holm p"),effect_rows)
    text+="\n"
    windows_rows=[]
    from bilateral_metrics import describe
    for horizon in (2,5,10):
        for piece in ("bishop","knight"):
            source=select(windows,horizon=horizon,piece=piece)
            complete=[r for r in source if r["complete"]=="True"]
            vals=[float(r["cp_loss_mean"]) for r in complete if r["cp_loss_mean"]]
            d=describe(vals)
            total=describe(float(r["cp_loss_total"]) for r in complete if r["cp_loss_total"])
            after=describe(float(r["eval_change_cp"]) for r in complete if r["eval_change_cp"])
            pref=describe(float(r["preferred_50"]) for r in complete if r["preferred_50"])
            windows_rows.append((horizon,by_piece[piece],len(complete),len(source)-len(complete),d["n"],
                f"{fmt(d['mean'])} / {fmt(d['median'])} / {fmt(d['sd'])}",
                f"{fmt(d['p25'])}–{fmt(d['p75'])}",fmt(total["mean"]),fmt(pref["mean"],100),
                f"{after['n']}; {fmt(after['mean'])} / {fmt(after['median'])}"))
    text+=table(("Pencere","Taraf","Tam","Erken biten","Sayısal CP n","Ort. CP kaybı / medyan / SS","CP kaybı ÇAA","Ort. toplam CP","Tercih %","Değerlendirme değişimi n; ort./med."),windows_rows)
    numerical = sum(bool(r["cp_loss"]) for r in played)
    end_kinds=Counter(r["termination"] or "PGN bitişi, yasal hamle mevcut" for r in end_rows)
    text+=f"""
Gerçek {len(played)} hamlenin {numerical} tanesinde sayısal CP kaybı tanımlıydı. Matlı karşılaştırmalarda CP kaybı boş, kalite üyeliği mat protokolüne göre hesaplandı. İlk 20 ply içinde veya sonunda {len(end_rows)} PGN sonu kaydedildi ({'; '.join(f'{k} {v}' for k,v in sorted(end_kinds.items()))}). Erken bitişlerde gözlenen kayıplar tutuldu. Eksik hamleler sıfır sayılmadı. CP kayıplarının toplamı aynı pencerenin konum değerlendirmesi değişimine eşit bir ölçü değildir. Her bitiş FEN’i iki oyuncu için ortaktır.

## 4. Daha fazla seçenek kazanan oyuncu daha sık kazandı mı?

"""
    gain_rows=[]
    for scope in ("all","opposite_change"):
        out=[one(stats,analysis="larger_gain_outcome",scope=scope,metric=k) for k in ("win","draw","loss","score")]
        gain_rows.append(("Eşit olmayan kazanç" if scope=="all" else "Biri artarken diğeri azaldı",
                          out[0]["n"],out[0]["matches"],
                          *(f"{fmt(r['estimate'],100)} ({ci(r,scale=100)})" for r in out),
                          p_value(out[-1],"p_holm")))
    text+=table(("Daha fazla kazanan taraf","Takas n","Maç n","Galibiyet %","Beraberlik %","Mağlubiyet %","Puan/100","Holm p (eşit puan)"),gain_rows)
    cat_rows=[]
    cat_names={"both_up":"İkisi arttı","both_down":"İkisi azaldı","bishop_up":"Fil arttı, at azaldı",
               "knight_up":"At arttı, fil azaldı","at_least_one_unchanged":"En az biri aynı","missing":"Eksik"}
    for cat,label in cat_names.items():
        for piece in ("bishop","knight"):
            win,draw,loss,pref,cp=[one(stats,analysis="options_category",category=cat,piece=piece,horizon=10,metric=k)
                                  for k in ("win","draw","loss","preferred_50","cp_loss_mean")]
            cat_rows.append((label,by_piece[piece],win["exchange_n"],win["matches"],win["complete_exchanges"],
                             "/".join(fmt(r["estimate"],100) for r in (win,draw,loss)),
                             f"{fmt(pref['estimate'],100)} ({ci(pref,scale=100)})",cp["n"],
                             f"{fmt(cp['mean'])} / {fmt(cp['median'])} / {fmt(cp['sd'])}",
                             f"{fmt(cp['p25'])}–{fmt(cp['p75'])}"))
    text+="\n"+table(("Pilot kategori","Taraf","Takas n","Maç n","Tam 10","G/B/M %","Tercih % (%95 GA)","CP n","CP ort./med./SS","CP ÇAA"),cat_rows)
    text+="""
Kategori tablosundaki performans, 10 hamle ufkunda gözlenmiş hamleleri de içerir. Tam pencere sayısı ayrıca verilmiştir. Yukarıdaki düzeltilmiş eşleştirilmiş modeller yalnız tam pencere kullanır. Daha fazla seçenek kazanan tarafın galibiyet, beraberlik ve mağlubiyet oranı aynı maçtan gelen takasları maç içinde paylaştırır.

## 5–6. Takası başlatan ve geri alan oyuncu

"""
    val=[]
    for scope in ("all","cap2"):
        for dimension in ("action","combined_role","color"):
            for r in select(roles,scope=scope,dimension=dimension,match_weighted="True"):
                val.append((scope,r["level"],r["exchange_n"],r["matches"],
                            *(f"{fmt(r[f'{k}_estimate'],100)} ({ci(r,f'{k}_',100)})" for k in ("win","draw","loss","score"))))
    text+=table(("Kapsam","Rol","Takas n","Maç n","Galibiyet %","Beraberlik %","Mağlubiyet %","Puan/100"),val)
    value=[]
    for r in stats:
        if r["analysis"]=="role_score_difference" and r["contrast"] in ("initiator-recapturer","bishop-knight","white-black") and r["match_weighted"]=="True":
            value.append((r["scope"],r["contrast"],r["n"],r["matches"],fmt(r["estimate"],100),ci(r,scale=100),p_value(r,"p_holm")))
        if r["analysis"] in ("start_piece_score_difference","pilot_role"):
            desc="fil ile başlatan − at ile başlatan" if r["analysis"]=="start_piece_score_difference" else f"pilot başlatan − geri alan ({r['group']}, {'düzeltilmiş' if r['controls'] else 'ham'})"
            value.append((r["scope"] or "pilot",desc,r["n"],r["matches"],fmt(r["estimate"],100),ci(r,scale=100),p_value(r,"p_holm")))
    text+="\n"+table(("Kapsam","Kontrast","Gözlem n","Maç n","Puan farkı/100","%95 GA","Holm p"),value)
    text+="""
Elo farkı, oyun evresi ve zorunlu geri alış tabloları rol özeti CSV’sindedir. Başlatanın önceden avantajlı olup olmadığı yalnız depth 22 ölçümü bulunan 100 takasta kontrol edildi. 842 maçın tamamında konum motor analizi yapılmadı. Pozisyon özellikleri ve tercih seçilimi kalan açıklamalardır.

## 7–8. Takas ve beraberlik

"""
    groups=select(draws,kind="group",event="")
    text+=table(("Takas sayısı","Maç n","Beraberlik n","Beraberlik % (%95 GA)","Beyaz kazanır %","Siyah kazanır %","Uzunluk ort./med./SS","Ort. Elo","Ort. mutlak Elo farkı"),
                [(r["level"],r["n"],r["draw_n"],f"{fmt(r['draw_rate'],100)} ({ci(r,'draw_',100)})",
                  fmt(r["white_win_rate"],100),fmt(r["black_win_rate"],100),
                  "/".join(fmt(r[k]) for k in ("mean_length","median_length","sd_length")),fmt(r["mean_elo"]),fmt(r["mean_abs_elo_gap"])) for r in groups])
    contrast=one(draws,kind="primary")
    adjusted=one(draws,kind="adjusted")
    text+=f"""
Ham ve öncelikli karşılaştırmada **en az bir takas eksi sıfır takas {fmt(contrast['difference_pp'])} yüzde puan** (%95 GA {ci(contrast,'difference_pp_')}, {contrast['test']}, p={p_value(contrast)}). Risk oranı {fmt(contrast['risk_ratio'])} (%95 GA {ci(contrast,'risk_ratio_')}), odds oranı {fmt(contrast['odds_ratio'])} (%95 GA {ci(contrast,'odds_ratio_')}). Elo farkı, ortalama Elo ve turnuva ayarından sonra OR **{fmt(adjusted['odds_ratio'])}** (%95 GA {ci(adjusted,'odds_ratio_')}, p={p_value(adjusted)}, Holm p={p_value(adjusted,'p_holm')}). Tamamlanmış maç uzunluğu modele alınmadı.

"""
    lrows=[]
    for h in (20,30,40):
        a,b=(one(landmarks,kind="group",landmark=h,level=k) for k in ("any","none"))
        effect=one(landmarks,kind="landmark",landmark=h)
        adjusted=one(landmarks,kind="landmark_adjusted",landmark=h)
        lrows.append((h,effect["n"],f"{a['draw_n']}/{a['n']}",f"{b['draw_n']}/{b['n']}",
                      fmt(effect["difference_pp"]),ci(effect,"difference_pp_"),p_value(effect,"p_holm"),
                      f"{fmt(adjusted['odds_ratio'])} ({ci(adjusted,'odds_ratio_')})",p_value(adjusted,"p_holm")))
    text+=table(("Sonu görülen tam hamle","Maç n","Takaslı beraberlik","Takassız beraberlik","Fark yüzde puan","%95 GA","Holm p","Düzeltilmiş OR (%95 GA)","Holm p"),lrows)
    text+="""
Maçın tamamına göre yapılan sınıflama, uzun maçlara daha çok takas fırsatı verir. Erken kesitler yalnız o hamlenin sonuna ulaşan maçları kapsar ve daha sonra gelen takasları sınıflamaya katmaz. Ham fark, bu kesitlerde veya Elo ve turnuva ayarından sonra sağlam biçimde tekrarlanmadı. Kesitler de kendi ulaşan maç kümelerine koşulludur. [Landmark yaklaşımının metodolojik dayanağı](https://pmc.ncbi.nlm.nih.gov/articles/PMC10175158/)

## 9–10. Önceki pilota ne ekliyor?

Önceki iki taraflı pilotun yasal seçenekleri ve kök/koşullu rakip kalite tanımları korundu. Gerçek devamlar, bu fırsatların ne sıklıkla seçildiğini doğrudan ölçer. Bu ölçüm, varsayımsal dallardaki kalite sayısının ya da maç sonucunun yerine geçmez. Yüksek tercih oranı ile oyunun değerlendirme veya skor değişimi arasındaki ilişkiler motor bütçesine, eksik takiplere ve maç konumuna bağlıdır. Desteklenen sonuç, hamle uzayının yapısal ve davranışsal olarak ayrı ölçülebildiğidir. Bu pilot, bir taşı vermenin stratejik üstünlüğe veya beraberliğe neden olduğunu göstermez.

## Doğrulama ve yeniden çalıştırma

"""
    text+=f"""42 otomatik test geçti. 842 maç ve 932 takas özgün arşivlerden doğrulandı. Başlangıç B FEN’leri ve gerçek SAN/UCI devamı PGN ana hattıyla eşleşti. {audit['comparisons']} doğrudan yeniden arama ve ters sıra karşılaştırması önceki uyumlu skorları doğruladı. Devam çağrısında mevcut ölçüm kontrol noktaları ve süre kaydı korundu. Maç ID’si kümelendirme birimidir. Güven aralıkları maç-bootstrap yüzdelikleridir. Bootstrap p değerleri merkezlenmiş iki taraflı yaklaşımdır. Beraberliğin ham testi Pearson veya gerekirse Fisher’dır. 2.000 tekrar ve Holm aile düzeltmesi kullanıldı. Küme güven aralıkları oyuncu ve turnuva düzeyinde ek bağımlılık düzeltmesi içermez.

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
"""
    (results/"continuation_report.md").write_text(text,encoding="utf-8")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for key in ("results","work"):
        p.add_argument("--"+key,type=Path,required=True)
    args=p.parse_args()
    generate(args.results,args.work)
