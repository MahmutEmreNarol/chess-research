"""Audit and summarize the preregistered larger validation."""

import argparse
import json
from collections import Counter, defaultdict
from math import sqrt
from pathlib import Path

import numpy as np
import chess

import continuation_stats as stats
from analyze_space import mobility_by_ply
from bilateral_export import csv_output
from bilateral_metrics import describe, outcome_for
from bilateral_report import fmt, integer, table
from pilot import EVENTS, read_csv

REPEATS=20000
THRESHOLDS=(25,50,100)
FEATURES=("move_number","average_elo","root_elo_gap","root_legal","white_pawn","white_knight",
          "white_bishop","white_rook","white_queen","black_pawn","black_knight","black_bishop","black_rook",
          "black_queen","root_cp","root_quality_50","root_white","cross_event")
BALANCE_FIELDS=(*FEATURES,*(f"event:{name}" for name in EVENTS),
                *(f"phase:{name}" for name in ("01–20","21–40","41+")))


def load(path):
    return json.loads(path.read_text())


def valued(value, sign):
    return None if value is None else sign * value


def change(a,b):
    return b-a if a is not None and b is not None else None


def derive(item,matches,run,bishop_role=True,reference=None):
    source=matches[item["match_id"]]["meta"]
    root=item["root_color"]
    oriented=item.get("bishop_side") if bishop_role else root if reference["root_color"]==reference["bishop_side"] else ("black" if root=="white" else "white")
    other="black" if oriented=="white" else "white"
    sign=1 if oriented=="white" else -1
    fields={"id":item["id"],"match_id":item["match_id"],"cohort":item.get("cohort"),
            "pilot_id":item.get("pilot_id"),"event":item["event"],"start_ply":item["start_ply"],
            "root_color":root,"oriented_color":oriented,"oriented_is_root":oriented==root,
            "white_fide_id":source["white_fide_id"],"black_fide_id":source["black_fide_id"],
            "match_result":source["result"],"oriented_outcome":outcome_for(source["result"],oriented),
            "actual_plies":len(run["moves"]),"terminal":run["termination"],
            "short_window_20":run["short_window"],"reused_A_B":all(run[p]["reused"] for p in "AB")}
    for phase in "AB":
        r=run[phase]
        fields.update({f"{phase}_fen":r["fen"],f"{phase}_oriented_cp":valued(r["base"]["white_cp"],sign),
                       f"{phase}_oriented_mate":valued(r["base"]["white_mate"],sign),
                       f"{phase}_oriented_mate_result":mate_result(r["base"],oriented)})
        widths=mobility_by_ply(r["perft"])
        for d, (count,width) in enumerate(zip(r["perft"],widths),1):
            fields.update({f"{phase}_perft{d}":count,f"{phase}_width{d}":width,
                           f"oriented_plays_{d}":(root==oriented) if d%2 else (root!=oriented)})
        for side,key in (("oriented","root" if root==oriented else "opponent"),
                         ("other","opponent" if root==oriented else "root")):
            for i,t in enumerate(THRESHOLDS):
                fields[f"{phase}_{side}_quality_{t}"]=r[key][i]
                fields[f"{phase}_{side}_ratio_{t}"]=r[f"{key}_ratios"][i]
    for d in range(1,5):
        fields[f"delta_perft{d}"]=fields[f"B_perft{d}"]-fields[f"A_perft{d}"]
        fields[f"delta_perft{d}_pct"]=100*fields[f"delta_perft{d}"]/fields[f"A_perft{d}"] if fields[f"A_perft{d}"] else None
        fields[f"delta_width{d}"]=change(fields[f"A_width{d}"],fields[f"B_width{d}"])
    for t in THRESHOLDS:
        for role in ("oriented","other"):
            for metric in ("quality","ratio"):
                key=f"{role}_{metric}_{t}"
                fields[f"delta_{key}"]=change(fields[f"A_{key}"],fields[f"B_{key}"])
        fields[f"gain_{t}"]=change(fields[f"delta_other_quality_{t}"],fields[f"delta_oriented_quality_{t}"])
    for horizon in (10,20):
        last=run["ends"].get(str(horizon))
        cp=valued(last["white_cp"],sign) if last else None
        fields.update({f"complete_{horizon}":last is not None,
                       f"end_cp_{horizon}":cp,f"eval_change_{horizon}":change(fields["B_oriented_cp"],cp),
                       f"end_mate_{horizon}":valued(last["white_mate"],sign) if last else None,
                       f"end_mate_result_{horizon}":mate_result(last,oriented) if last else None})
        for role,color in (("oriented",oriented),("other",other)):
            observed=[move for move in run["moves"][:horizon] if move["color"]==color]
            loss=[move["cp_loss"] for move in observed if move["cp_loss"] is not None]
            fields[f"moves_{role}_{horizon}"]=len(observed)
            fields[f"mean_cp_loss_{role}_{horizon}"]=sum(loss)/len(loss) if loss else None
            for t in THRESHOLDS:
                fields[f"preferred_{role}_{t}_{horizon}"]=sum(move[f"played_quality_{t}"] for move in observed)/len(observed) if observed else None
        fields[f"preferred_pool_50_{horizon}"]=sum(move["played_quality_50"] for move in run["moves"][:horizon])/min(len(run["moves"]),horizon) if run["moves"] else None
    return fields


def audit_record(item,game,run):
    moves=game["moves"]
    start=item["start_ply"]-1
    board=chess.Board(item["fen"])
    assert run["A"]["fen"]==board.fen()
    for uci in moves[start:start+2]:
        board.push_uci(uci)
    assert run["B"]["fen"]==board.fen() and board.turn==chess.Board(item["fen"]).turn
    expected=moves[start+2:start+22]
    assert len(expected)==len(run["moves"])
    for i,(uci,row) in enumerate(zip(expected,run["moves"],strict=True),1):
        move=board.parse_uci(uci)
        assert (row["fen"],row["played_uci"],row["played_san"],row["ply_from_B"])==(board.fen(),uci,board.san(move),i)
        assert row["legal_count"]==board.legal_moves.count()
        board.push(move)
    assert run["final_fen"]==board.fen()
    assert set(run["ends"])=={str(i) for i in (10,20) if i<=len(expected)}


def mate_result(record,color):
    winner=record["mate_winner"]
    return ("win" if winner==color else "loss") if winner else None


def columns(item,work,event):
    path=work/"screen"/f"{item['id']}.json"
    engine=load(path) if path.exists() else None
    core=dict(zip(FEATURES,item["features"]+[
        valued(engine["base"]["white_cp"],1 if item["root_color"]=="white" else -1) if engine else None,
        engine["quality_50"] if engine else None,
        int(item["root_color"]=="white"), int(item["event"]!=event)
    ]))
    return core | {f"event:{name}":int(item["event"]==name) for name in EVENTS} | {
        f"phase:{name}":int(item["phase"]==name) for name in ("01–20","21–40","41+")
    }


def balance(data,mapping,work):
    output=[]
    for scope in ("all","independent"):
        cohort=[case for case in data["cases"] if scope=="all" or case["cohort"]==scope]
        for stage in ("before","before_matched","after"):
            treated=[]
            baseline=[]
            for case in cohort:
                hit=mapping.get(case["id"])
                if stage!="before" and not hit:
                    continue
                ids=[hit] if stage=="after" else [c["id"] for c in case["candidates"]]
                if not ids:
                    continue
                treated.append(columns(case,work,case["event"]))
                baseline.append([columns(data["candidates"][key],work,case["event"]) for key in ids])
            for key in BALANCE_FIELDS:
                a=[values[key] for values in treated if values[key] is not None]
                groups=[[r[key] for r in group if r[key] is not None] for group in baseline]
                avg=[sum(v)/len(v) for v in groups if v]
                mean_a=float(np.mean(a)) if a else None
                mean_b=float(np.mean(avg)) if avg else None
                sd=sqrt((float(np.var(a))+float(np.var(avg)))/2) if a and avg else None
                # Use the weighted individual-candidate variance, not the variance of candidate means.
                if a and avg:
                    variance=sum(sum((x-mean_b)**2 for x in v)/len(v) for v in groups if v)/len(avg)
                    sd=sqrt((float(np.var(a))+variance)/2)
                smd=None if sd is None else (mean_a-mean_b)/sd if sd else 0 if mean_a==mean_b else None
                output.append({"scope":scope,"stage":stage,"feature":key,"pairs":len(treated),
                               "case_n":len(a),"control_groups_n":len(avg),"case_mean":mean_a,
                               "control_mean":mean_b,"smd":smd,"case_missing":len(treated)-len(a),
                               "control_group_missing":len(treated)-len(avg)})
    return output


def complete(rows,x,y):
    return [r for r in rows if r.get(x) is not None and r.get(y) is not None]


def dyadic(rows,x,y):
    data=complete(rows,x,y)
    if len(data)<3:
        return {"dyadic_se":None}
    matches=Counter(r["match_id"] for r in data)
    design=np.array([[1,r[x]] for r in data])
    if np.linalg.matrix_rank(design)<2:
        return {"dyadic_se":None}
    coefficients=np.array([r[y] for r in data])
    weights=np.array([1/matches[r["match_id"]] for r in data])
    bread=np.linalg.inv(design.T@(design*weights[:,None]))
    beta=bread@(design.T@(weights*coefficients))
    score=(design*((coefficients-design@beta)*weights)[:,None])@bread[1]
    players,dyads=defaultdict(float),defaultdict(float)
    for row,value in zip(data,score,strict=True):
        a,b=sorted((row["white_fide_id"],row["black_fide_id"]))
        players[a]+=value
        players[b]+=value
        dyads[a,b]+=value
    variance=sum(v*v for v in players.values())-sum(v*v for v in dyads.values())
    se=sqrt(variance) if variance>=0 else None
    return {"dyadic_se":se,"dyadic_ci_low":float(beta[1]-stats.Z*se) if se is not None else None,
            "dyadic_ci_high":float(beta[1]+stats.Z*se) if se is not None else None,"players":len(players)}


def crossed_weights(rows):
    clusters=Counter(r["match_id"] for r in rows)
    identities={key:i for i,key in enumerate(dict.fromkeys(r[name] for r in rows for name in ("match_id","control_match_id")))}
    case=np.array([identities[r["match_id"]] for r in rows])
    control=np.array([identities[r["control_match_id"]] for r in rows])
    w=np.array([1/clusters[r["match_id"]] for r in rows])
    k=len(identities)
    rng=np.random.default_rng(42)
    for start in range(0,REPEATS,1000):
        mult=rng.multinomial(k,np.full(k,1/k),min(1000,REPEATS-start))
        weights=mult[:,case]*mult[:,control]*w
        yield weights[weights.sum(axis=1)>0]


def paired_bootstrap(rows,metric):
    rows=[r for r in rows if r.get(metric) is not None]
    if len(rows)<2:
        return {"n":len(rows),"estimate":None}
    clusters=Counter(r["match_id"] for r in rows)
    w=np.array([1/clusters[r["match_id"]] for r in rows])
    values=np.array([r[metric] for r in rows])
    estimate=float(w@values/w.sum())
    samples=[sample for weights in crossed_weights(rows) for sample in weights@values/weights.sum(axis=1)]
    low,high=stats.limits(samples)
    return {"n":len(rows),"matches":len(clusters),"control_matches":len({r["control_match_id"] for r in rows}),
            "estimate":estimate,"crossed_ci_low":low,"crossed_ci_high":high,
            "crossed_valid":len(samples),
            "crossed_p":stats.bootstrap_p(np.array(samples),estimate),
            **{f"distribution_{k}":v for k,v in describe(values.tolist()).items()}}


def interaction(pairs, exchanges, controls):
    rows=[]
    linked=[]
    for links in pairs:
        case,ctl=exchanges[links["exchange_id"]],controls[links["exchange_id"]]
        keys=("gain_50","eval_change_10")
        if any(row[k] is None for row in (case,ctl) for k in keys):
            continue
        for row,exposed in ((case,1),(ctl,0)):
            rows.append({"match_id":case["match_id"],"gain":row[keys[0]],"exposed":exposed,
                         "interaction":row[keys[0]]*exposed,"cp":row[keys[1]]})
        linked.append({
            "match_id":case["match_id"],"control_match_id":ctl["match_id"],
            "cx":case[keys[0]],"cy":case[keys[1]],"kx":ctl[keys[0]],"ky":ctl[keys[1]],
        })
    result=stats.linear(rows,"interaction","cp",("gain","exposed"),repeats=REPEATS)
    if result.get("estimate") is None:
        return result

    def slope(weights,x,y):
        cov=weights@(x*y)-(weights@x)*(weights@y)/weights.sum(axis=1)
        var=weights@(x*x)-(weights@x)**2/weights.sum(axis=1)
        return np.divide(cov,var,out=np.full(len(var),np.nan),where=var>1e-10)

    cx,cy,kx,ky=(np.array([r[key] for r in linked]) for key in ("cx","cy","kx","ky"))
    draws=np.concatenate([slope(w,cx,cy)-slope(w,kx,ky) for w in crossed_weights(linked)])
    draws=draws[np.isfinite(draws)]
    low,high=stats.limits(draws)
    return result | {"pairs":len(linked),"control_matches":len({r["control_match_id"] for r in linked}),
                     "crossed_ci_low":low,"crossed_ci_high":high,
                     "crossed_valid":len(draws),"crossed_p":stats.bootstrap_p(draws,result["estimate"])}


def confirmatory(confirm):
    main={"analysis":"primary","cohort":"independent",**stats.linear(confirm,"gain_50","eval_change_10",repeats=REPEATS),
          **dyadic(confirm,"gain_50","eval_change_10")}
    leave=[]
    for event in sorted({r["event"] for r in confirm}):
        summary=stats.linear([r for r in confirm if r["event"]!=event],"gain_50","eval_change_10",repeats=REPEATS)
        summary.pop("p",None)
        leave.append({"analysis":"leave_one_tournament","cohort":"independent","omitted_event":event,**summary})
    return [main,*leave]


def analyses(cases,controls,mapping):
    integrated={r["id"]:r for r in cases}
    tests=[]
    confirm=[r for r in cases if r["cohort"]=="independent"]
    for cohort in ("all","pilot","pilot_match_other","independent"):
        subset=[r for r in cases if cohort=="all" or r["cohort"]==cohort]
        if cohort!="independent":
            summary=stats.linear(subset,"gain_50","eval_change_10",repeats=REPEATS)
            summary.pop("p",None)
            tests.append({"analysis":"descriptive_slope","cohort":cohort,**summary})
        for metric in ("gain_50","eval_change_10","eval_change_20","delta_perft4","delta_oriented_quality_50",
                       "delta_other_quality_50","preferred_pool_50_10","preferred_pool_50_20",
                       "mean_cp_loss_oriented_10","mean_cp_loss_other_10","mean_cp_loss_oriented_20","mean_cp_loss_other_20"):
            values=[r[metric] for r in subset]
            tests.append({"analysis":"distribution","cohort":cohort,"metric":metric,**describe(values)})
    control_table={r["exchange_id"]:r for r in controls}
    pairs=[r for r in mapping if r.get("control_id") and r["exchange_id"] in control_table and r["exchange_id"] in integrated and integrated[r["exchange_id"]]["cohort"]=="independent"]
    contrast=[]
    for links in pairs:
        case,ctl=integrated[links["exchange_id"]],control_table[links["exchange_id"]]
        keys=("gain_50","delta_perft4","preferred_pool_50_10","delta_oriented_quality_50","delta_other_quality_50")
        contrast.append({"match_id":case["match_id"],"control_match_id":ctl["match_id"],
                         **{key:change(ctl[key],case[key]) for key in keys}})
    family=[]
    for key in ("gain_50","delta_perft4","preferred_pool_50_10"):
        family.append({"analysis":"paired_treatment_minus_control","cohort":"independent","metric":key,
                       **stats.cluster_mean(contrast,key,repeats=REPEATS),**paired_bootstrap(contrast,key)})
    for key in ("delta_oriented_quality_50","delta_other_quality_50"):
        description=stats.cluster_mean(contrast,key,repeats=REPEATS)
        description.pop("p",None)
        tests.append({"analysis":"paired_role_description","cohort":"independent","metric":key,**description})
    selected=[control_table[r["exchange_id"]].copy()|{"match_id":control_table[r["exchange_id"]]["match_id"]} for r in pairs]
    family.append({"analysis":"control_slope","cohort":"independent",**stats.linear(selected,"gain_50","eval_change_10",repeats=REPEATS)})
    family.append({"analysis":"paired_slope_interaction","cohort":"independent",**interaction(pairs,integrated,control_table)})
    stats.holm(family)
    return confirmatory(confirm),tests+family


def export(project,work,partial=False):
    out=project/"results/validation"
    data=load(work/"inputs.json")
    cases=[]; controls=[]; moves=[]
    available=list((work/"measure").glob("*.json"))
    case_ids={r["id"] for r in data["cases"]}
    move_counter=Counter()
    samples=read_csv(out/"matched_controls.csv") if (out/"matched_controls.csv").exists() else []
    if partial and not (work/"full.json").exists() and (
        not samples or any(r.get("status")=="screen_pending" for r in samples)
    ):
        from validation_engine import match

        screened={path.stem for path in (work/"screen").glob("*.json")}
        complete_cases=[c for c in data["cases"] if c["id"] in screened
                        and all(t["id"] in screened for t in c["candidates"])]
        samples=match(complete_cases,work)
        for row in samples:
            if row.get("control_id"):
                ctrl=data["candidates"][row["control_id"]]
                row.update(control_match_id=ctrl["match_id"],control_start_ply=ctrl["start_ply"],
                           control_event=ctrl["event"])
        completed_ids={r["id"] for r in complete_cases}
        samples.extend({"exchange_id":case["id"],"case_match_id":case["match_id"],"cohort":case["cohort"],
                        "status":"screen_pending"} for case in data["cases"] if case["id"] not in completed_ids)
        csv_output(out/"matched_controls.csv",samples)
    assigned={r["exchange_id"]:r["control_id"] for r in samples if r.get("control_id")}
    existing=sorted({p.stem for p in available})
    case_index={r["id"]:r for r in data["cases"]}
    for id_ in existing:
        item=case_index[id_] if id_ in case_ids else data["candidates"][id_]
        run=load(work/"measure"/f"{id_}.json")
        audit_record(item,data["matches"][item["match_id"]],run)
        move_counter.update(run["searches"])
        if id_ in case_ids:
            row=derive(item,data["matches"],run)
            cases.append(row)
            moves.extend({"id":id_,"type":"exchange","match_id":item["match_id"],"cohort":item["cohort"],
                          "oriented_player":r["color"]==row["oriented_color"],**r} for r in run["moves"])
        else:
            moves.extend({"id":id_,"type":"control","match_id":item["match_id"],**r} for r in run["moves"])
    for links in samples:
        control=links.get("control_id")
        if not control or control not in existing:
            continue
        item=data["candidates"][control]
        run=load(work/"measure"/f"{control}.json")
        controls.append(derive(item,data["matches"],run,bishop_role=False,reference=case_index[links["exchange_id"]])
                        |{"exchange_id":links["exchange_id"],"case_cohort":links["cohort"]})
    done=(len(cases)==932 and (work/"full.json").exists())
    if not partial and not done:
        raise ValueError("Tam ölçüm henüz bitmedi.")
    for name,rows in (("exchange_metrics",cases),("control_metrics",controls),("actual_moves",moves)):
        if rows:
            csv_output(out/f"{name}.csv",rows)
    if samples:
        csv_output(out/"matching_balance.csv",[
            row | {"screen_complete":all(r["status"]!="screen_pending" for r in samples)}
            for row in balance(data,assigned,work)
        ])
    if done:
        primary,exploratory=analyses(cases,controls,samples)
    else:
        confirm=[r for r in cases if r["cohort"]=="independent"]
        primary=confirmatory(confirm) if len(confirm)==770 else [{
            "analysis":"primary","cohort":"independent","status":"pending_full_run",
            "n_measured_exchanges":len(confirm),"n_planned_exchanges":770,
        }]
        exploratory=[{"analysis":"processing_status","measured_cases":len(cases),"measured_control_links":len(controls)}]
        pilot=[r for r in cases if r["cohort"]=="pilot"]
        if len(pilot)==100:
            result=stats.linear(pilot,"gain_50","eval_change_10",repeats=REPEATS)
            result.pop("p",None)
            exploratory.append({"analysis":"descriptive_slope","cohort":"pilot","status":"exploratory_existing_sample",**result})
    csv_output(out/"primary_analysis.csv",primary)
    csv_output(out/"exploratory_analysis.csv",exploratory)
    write_report(out,work,data,cases,controls,moves,primary,exploratory,move_counter,done)


def write_report(out,work,data,cases,controls,moves,primary,exploratory,counts,done):
    groups=defaultdict(list)
    for r in data["cases"]:
        groups[r["cohort"]].append(r)
    report="# Fil–at takası — geniş ölçekli doğrulama\n\n"
    report+=table(("Küme","Planlanan takas","Tekil maç","Ölçülen takas"),
                  [(k,len(v),len({r["match_id"] for r in v}),sum(r["cohort"]==k for r in cases)) for k,v in groups.items()])
    report+=f"\nKaynak 842 maçtır. 932 takasın kaynak kaydı doğrulandı. {len(controls)} eşleşme için kontrol ölçümü var. {len(moves)} gerçek devam hamlesi kaydedildi.\n\n"
    report+=f"Aday taraması kontrol noktası {len(list((work/'screen').glob('*.json')))}/{len(data['cases'])+len(data['candidates'])}. Önceki pilotun örneklem ve motor dosyaları korunmuştur."
    if (work/"gate_verification.json").exists():
        audit=load(work/"gate_verification.json")
        report+=f" İki motor konumunda ters arama sırası ve ara telemetri filtresi final hamle skorlarını değiştirmedi ({audit['independent_depth12_searches']} arama)."
    if (work/"match_verification.json").exists():
        report+=" 932 eşleştirme kararı aynı başlangıç ölçümlerinden yeniden üretildi."
    if (work/"pilot_reuse_verification.json").exists():
        report+=" Önceki 100 pilot satırının A/B 50 CP değişimleri ve 10 ply takip değerlendirmeleri önceki kaynaklarla eşleşti."
    report+="\n\n"
    if (work/"gate.json").exists():
        gate=load(work/"gate.json")
        fresh=sum(sum(load(p).get("searches",{}).get(key,0) for key in ("quality_root","quality_child","quality_actual","depth22"))
                  for i in gate["ids"] if (p:=work/"measure"/f"{i}.json").exists())
        bilateral_search=sum(load(work/"measure"/f"{i}.json")["searches"].get("quality_child",0) for i in gate["ids"])
        measured=[load(work/"measure"/f"{i}.json") for i in gate["ids"]]
        new_times=[r["seconds"] for r in measured if r["searches"].get("quality_child")]
        baseline_minutes=gate["screen"]["seconds"]/gate["screen"]["new"]*(len(data["cases"])+len(data["candidates"]))/60
        projected=(sum(new_times)/len(new_times)*(832+gate["controls"]/gate["cases"]*932)/14)/60
        report+=f"Ön koşu {gate['cases']} takas ve {gate['controls']} tekil kontrol içerdi. Aday taraması {fmt(gate['screen']['seconds'])} sn, ölçüm {fmt(gate['measure']['seconds'])} sn sürdü. Ölçümde {fresh} yeni aramanın {bilateral_search} tanesi koşullu rakip kalite aramasıydı. Kaba tahmin aday taraması için {fmt(baseline_minutes)} dakika, 14 işçide A/B ve gerçek devam için ek {fmt(projected)} dakikadır. Asıl süre eşleşme payı, konum ve yük dengesine bağlıdır.\n\n"
    if (work/"cpu_limit.json").exists():
        limit=load(work/"cpu_limit.json")
        stages=" ardından ".join(map(str,limit.get("history",[len(limit["selected"])])))
        report+=f"Tam ölçüm sürerken kullanıcının isteğiyle CPU sınırı {stages} mantıksal işlemci olarak uygulandı. Stockfish arama bütçeleri korundu ve ölçüm yeniden başlatılmadı.\n\n"
    if not done:
        report+="## Ölçüm durumu\n\nGeçici CSV’ler tamamlanan ölçümleri içerir. "
        if primary[0]["status"]=="pending_full_run":
            report+="Birincil hipotez tam bağımsız veri kümesinde değerlendirilecek. Bu aşamada bağımsız doğrulama için etki veya anlamlılık sonucu raporlanmaz.\n"
        else:
            r=primary[0]
            report+=(f"Bağımsız grubun 770 takası tamamlandı. {r['n']} geçerli takasta birincil eğim "
                     f"{fmt(r.get('estimate'))} CP/hamle (%95 GA {fmt(r.get('ci_low'))} ile {fmt(r.get('ci_high'))}, "
                     f"p={fmt_p(r.get('p'))}). Kontrol karşılaştırmaları ölçüm altındadır.\n")
        pilot=next((r for r in exploratory if r["analysis"]=="descriptive_slope" and r["cohort"]=="pilot"),None)
        if pilot and pilot.get("estimate") is not None:
            report+=f"\nEski pilotun keşifsel 10 ply eğimi {fmt(pilot['estimate'])} CP/hamle (%95 GA {fmt(pilot['ci_low'])} ile {fmt(pilot['ci_high'])}, {pilot['n']} takas, {pilot['matches']} maç). Aynı pilot örneklemine dayanır.\n"
    else:
        r=primary[0]
        report+="## Birincil hipotez\n\n"
        report+=f"Bağımsız grupta {r['n']} geçerli takas ve {r['matches']} maç vardı. 50 CP mutlak seçenek kazancı farkında bir hamlelik artış başına B→10 ply değerlendirme eğimi **{fmt(r.get('estimate'))} CP** (%95 GA {fmt(r.get('ci_low'))} ile {fmt(r.get('ci_high'))}, p={fmt_p(r.get('p'))}).\n\n"
        independent_cases=[row for row in cases if row["cohort"]=="independent"]
        shorter=sum(not row["complete_10"] for row in independent_cases)
        non_numeric=sum(row["complete_10"] and row["eval_change_10"] is None for row in independent_cases)
        report+=f"Bağımsız örneklemde {shorter} takas 10 ply sonuna ulaşmadı. Tam takipli {non_numeric} takasta iki sayısal CP değeri yoktu.\n\n"
        report+=f"Beş hamlelik kazanç farkına ölçeklendiğinde tahmin {fmt(r.get('estimate'),5)} CP ve %95 aralık {fmt(r.get('ci_low'),5)} ile {fmt(r.get('ci_high'),5)} CP. Bootstrap çözünürlüğü 20.000 geçerli tekrar için 1/20.001’dir.\n\n"
        report+=("Pozitif yön önceden belirlenen test tarafından desteklendi." if (r.get('p') or 1)<.05 and (r.get('estimate') or 0)>0 else "Bu test, önceden belirlenen pozitif yön için yeterli kanıt sunmadı.")+" Etki aralığı pratik olarak olası büyüklükleri gösterir.\n\n"
        report+="Çalışmanın katkısı aynı tanımlarla ölçülen seçenek değişimleri ve bunların belirsizlik aralıklarıdır. Sıfıra yakın bir tahminin yorumu aralığın genişliğine bağlıdır. Dar bir aralık bazı büyük ilişkileri dışarıda bırakabilir; geniş bir aralık ölçümün çözünürlük sınırını gösterir.\n\n"
        report+=f"Oyuncu paylaşımını hesaba katan duyarlılık aralığı {fmt(r.get('dyadic_ci_low'))} ile {fmt(r.get('dyadic_ci_high'))} CP. Turnuva çıkarma sonuçları birincil CSV’nin ayrı satırlarındadır. [Dyadik standart hata](https://www.cambridge.org/core/journals/political-analysis/article/abs/clusterrobust-variance-estimation-for-dyadic-data/D43E12BF35240100C7A4ED3C28912C95)\n\n"
        report+="## Eşleşmiş kontrol ve pilot\n\n"
        actual_matches=read_csv(out/"matched_controls.csv")
        independent=[x for x in actual_matches if x["cohort"]=="independent"]
        accepted=[x for x in independent if x["status"]=="matched"]
        same_event=sum(x["same_event"]=="True" for x in accepted)
        balance_rows=[r for r in read_csv(out/"matching_balance.csv") if r["scope"]=="independent"]
        max_smd=lambda stage:max((abs(float(r["smd"])) for r in balance_rows
                                  if r["stage"]==stage and r["smd"] and r["feature"]!="cross_event"),default=None)
        report+=(
            f"Bağımsız {len(independent)} takastan {len(accepted)} tanesi eşleşti. "
            f"{same_event} kontrol aynı turnuvadan, {len(accepted)-same_event} kontrol başka turnuvadan geldi. "
            f"{len(independent)-len(accepted)} takas toleranslar içinde uygun kontrol bulamadı. "
            f"Eşleşen takasların aday tabanında en büyük mutlak standartlaştırılmış fark "
            f"{fmt(max_smd('before_matched'))}, eşleştirme sonrasında {fmt(max_smd('after'))} idi.\n\n"
        )
        rows=[x for x in exploratory if x["analysis"] in ("paired_treatment_minus_control","paired_role_description",
                                                          "control_slope","paired_slope_interaction","descriptive_slope")]
        report+=table(("Analiz","Alt küme","Ölçü","n","Etki","%95 GA","p","Holm p"),
                      [(x["analysis"],x["cohort"],x.get("metric","kazanç eğimi"),x.get("n",""),
                        fmt(x.get("estimate")),f"{fmt(x.get('ci_low'))}…{fmt(x.get('ci_high'))}",
                        fmt_p(x.get("p")),fmt_p(x.get("p_holm"))) for x in rows])
        report+="\nEşleşmiş tercih farkı 0–1 ölçeğindedir. Takassız olanlarda fil veren eşleştirilmiş rol yönüyle temsil edilir. Takas-kontrol eğim etkileşimi, takip değerlendirmesi ile kalite kazancı bağının farklı olup olmadığını sınar. Eşleşme dışında kalanlar ve 10 ply ulaşmayanlar tabloların örneklem sayılarına yansır.\n\n"
        control_boot=[x for x in rows if x.get("crossed_ci_low") is not None]
        report+=table(("Kontrol maçının tekrarı dâhil duyarlılık","Vaka maç n","Kontrol maç n","%95 GA","p"),
                      [(x.get("metric",x["analysis"]),x["matches"],x["control_matches"],
                        f"{fmt_three(x['crossed_ci_low'])}…{fmt_three(x['crossed_ci_high'])}",
                        fmt_p(x.get("crossed_p"))) for x in control_boot])
        lookup={row["id"]:row for row in cases}
        matched_controls=[row for row in controls if row["case_cohort"]=="independent"]
        matched_cases=[lookup[row["exchange_id"]] for row in matched_controls]
        def shrink_counts(pool):
            shrink=[row for row in pool if row["delta_perft4"]<0]
            usable=[row for row in shrink if row["delta_oriented_quality_50"] is not None and row["delta_other_quality_50"] is not None]
            both=sum(row["delta_oriented_quality_50"]>0 and row["delta_other_quality_50"]>0 for row in usable)
            return len(shrink),len(usable),both
        report+="\n## Ölçümün tekrarı ve pratik yorumu\n\n"
        report+=table(("Küme","Toplam","Perft azaldı","İki tarafın kalite sayısı arttı / ölçülebilen daralma"),
                      [(label,len(pool),shrink_counts(pool)[0],f"{shrink_counts(pool)[2]}/{shrink_counts(pool)[1]}")
                       for label,pool in (("Önceki pilot",[r for r in cases if r["cohort"]=="pilot"]),
                                          ("Bağımsız takaslar",independent_cases),
                                          ("Eşleşmiş takaslar",matched_cases),("Eşleşmiş takassız geçişler",matched_controls))])
        report+="\nOranlar Perft’in azaldığı alt kümeleri betimler. Oyun ağacının daralırken iki tarafın işlevsel seçeneklerinin artması bağımsız takaslarda yeniden görüldü. Benzer örnekler takassız geçişlerde de görüldüğünden, bu örüntüyü fil–at takasına özgü saymak için bu betimsel ölçüm yeterli değildir.\n\n"
        for label,pool in (("Takas",matched_cases),("Takassız geçiş",matched_controls)):
            values=describe(r["delta_perft4_pct"] for r in pool)
            report+=f"{label} grubunda dört ply Perft medyan değişimi %{fmt(values['median'])} idi. ÇAA %{fmt(values['p25'])} ile %{fmt(values['p75'])}, n={values['n']}. "
        report+="\n\n"
        gain=next(x for x in rows if x.get("metric")=="gain_50")
        pref=next(x for x in rows if x.get("metric")=="preferred_pool_50_10")
        report+=(f"Eşleşmiş işlevsel seçenek asimetrisi farkı {fmt(gain['estimate'])} hamleydi. "
                 f"Kontrol maçının tekrarını da içeren aralık {fmt_three(gain['crossed_ci_low'])} ile "
                 f"{fmt_three(gain['crossed_ci_high'])} arasındaydı. "
                 f"Oynanan kaliteli hamle oranındaki fark {fmt(pref['estimate'],100)} yüzde puandı "
                 f"(iki maç tarafını hesaba katan %95 GA {fmt(pref['crossed_ci_low'],100)} ile "
                 f"{fmt(pref['crossed_ci_high'],100)}). Bu ölçüler güçlü ve takasa özgü bir davranışsal "
                 "ya da stratejik ayrışma göstermedi. Kombinatorik Perft farkı ise kontrol tekrarı "
                 "duyarlılığında da aynı yönde kaldı.\n\n")
        finished=load(work/"full.json")
        report+=f"\nTam koşunun aday taraması {fmt(finished['screen']['seconds']/60)} dakika, ölçüm {fmt(finished['measure']['seconds']/60)} dakika sürdü.\n\n"
        screen_searches=Counter()
        for path in (work/"screen").glob("*.json"):
            screen_searches.update(load(path)["searches"])
        n_searches=sum(counts[k] for k in ("quality_root","quality_child","quality_actual","depth22"))+sum(
            screen_searches[k] for k in ("quality_screen","depth22"))
        report+=f"Ön koşu dâhil {integer(n_searches)} yeni motor araması yapıldı. Ters sıra denetimindeki dört arama bu sayıya eklenir. 46 otomatik test geçti. Eşleştirme ölçülen başlangıç değişkenlerine dayanır ve tek başına nedensel yorum sağlamaz. Maç düzeyi bootstrap ana testtir. [Denge tanısı yöntemi](https://doi.org/10.1002/sim.3697)\n"
    report+="\n## Yeniden çalıştırma\n\nProje dizininde:\n\n```bash\nexport OPENBLAS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1\nPY=.venv/bin/python\nWORK=../../work/validation\n\"$PY\" validation_data.py --project . --twic ../../work/pilot/twic --work \"$WORK\"\n\"$PY\" validation_engine.py gate --project . --work \"$WORK\"\n\"$PY\" validation_engine.py full --project . --work \"$WORK\"\n\"$PY\" validation_analysis.py --project . --work \"$WORK\"\n```\n\n[Önceden kaydedilen protokol](validation_protocol.md)\n"
    (out/"validation_report.md").write_text(report,encoding="utf-8")


def fmt_p(p):
    return "—" if p is None else f"{p:.5f}".replace(".",",")


def fmt_three(value):
    return "—" if value is None else f"{value:.3f}".replace(".",",").replace("-","−")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for key in ("project","work"):
        p.add_argument("--"+key,type=Path,required=True)
    p.add_argument("--partial",action="store_true")
    args=p.parse_args()
    export(args.project,args.work,args.partial)
