#!/usr/bin/env python3
"""Recompute the released A5000 post-submission panels using CPU only."""
import argparse
from collections import Counter, defaultdict
import csv
import json
import math
from pathlib import Path
import random
from statistics import mean, median
import sys

import numpy as np
sys.dont_write_bytecode = True
from synthetic_replay import run as replay_synthetic

HERE = Path(__file__).resolve().parent
if not __debug__:
    raise RuntimeError("Run without -O or -OO: evidence assertions are mandatory")

def read(name):
    return list(csv.DictReader((HERE/name).open(newline="")))

def validate_schema():
    schema=json.loads((HERE/"DATA_SCHEMA.json").read_text())
    sources=json.loads((HERE/"source_fingerprints.json").read_text())
    source_ids={s["source_id"] for s in sources}
    assert len(source_ids)==len(sources)==45
    for name,contract in schema["tables"].items():
        records=read(name)
        assert len(records)==contract["rows"], name
        assert all(list(r)==contract["fields"] for r in records), name
        assert all(r.get("source_id") in source_ids for r in records if "source_id" in r), name
    return {"tables":len(schema["tables"]),"source_fingerprints":len(sources)}

def minima(passing):
    return [mask for mask in passing if not any(other != mask and other & mask == other for other in passing)]

def f32_value_holdout():
    matrix=read("f32v_masks.csv")
    rules=read("f32v_frozen_predictions.csv")
    stages=read("f32v_layer0.csv")
    byroot=defaultdict(list)
    for row in matrix:
        byroot[row["root"]].append(row)
    assert len(byroot)==8 and len(matrix)==64
    actual={}
    for root,rows in byroot.items():
        assert sorted(int(r["mask"]) for r in rows)==list(range(8))
        assert all(int(r["control_pass"]) for r in rows)
        passing=[int(r["mask"]) for r in rows if int(r["pass"])]
        actual[root]={"passing_masks":passing,"minimum_masks":minima(passing)}
    totals=defaultdict(Counter)
    for r in rules:
        record=actual[r["root"]]
        mask=int(r["mask"])
        totals[r["rule"]]["roots"]+=1
        totals[r["rule"]]["exact_minimum"]+=mask in record["minimum_masks"]
        totals[r["rule"]]["over_repaired"]+=mask in record["passing_masks"] and mask not in record["minimum_masks"]
        totals[r["rule"]]["missed_keep"]+=mask not in record["passing_masks"]
        totals[r["rule"]]["false_release_arms"]+=sum(candidate & mask==mask and candidate not in record["passing_masks"] for candidate in range(8))
    stage_by_root=defaultdict(list)
    for r in stages:
        assert int(r["diagnostic_preserves_reference"]) and int(r["diagnostic_preserves_candidate"])
        stage_by_root[r["root"]].append(r)
    matches=0
    for root,rows in stage_by_root.items():
        rows.sort(key=lambda r:int(r["row"]))
        assert [int(r["row"]) for r in rows]==list(range(4))
        first=next((stage for r in rows for stage in ("QK","softmax","PV") if int(r[stage+"_differences"])),"none")
        prediction=next(r["predicted_first_stage"] for r in rules if r["root"]==root and r["rule"]=="f32_fused")
        matches+=first==prediction
        actual[root]["observed_layer0_first"]=first
        actual[root]["predicted_layer0_first"]=prediction
    propagation=read("f32v_propagation.csv")
    prop=defaultdict(lambda:Counter())
    for r in propagation:
        root=r["root"]
        prop[root]["rows"]+=1
        prop[root]["PV_components_different"]+=int(r["kqv_differences"])
        prop[root]["WO_components_different"]+=int(r["WO_differences"])
        prop[root]["layer_output_components_different"]+=int(r["l_out_differences"])
        assert all(int(r[k+"_differences"])==0 for k in ("kq","kq_soft_max","WO","residual","ffn_inp","l_out"))
    for root,rows in prop.items():
        assert rows["rows"]==36*4 and rows["PV_components_different"]>0
    dual=read("f32v_dual_reference.csv")
    passing=sum(int(r["pass"]) for r in matrix)
    assert passing==50 and matches==8
    assert {k:v["exact_minimum"] for k,v in totals.items()}=={"f32_fused":5,"length_table":3,"old_f16_placement":6,"block_only":3}
    assert all(v["missed_keep"]==0 and v["false_release_arms"]==0 for v in totals.values())
    assert len(dual)==4 and sum(int(r["direct_gather_matches_exclusive"]) for r in dual)==4
    assert sum(int(r["shared_q1_matches_exclusive"]) for r in dual)==0
    return {"roots":8,"mask_cells":64,"passing_mask_cells":passing,"layer0_first_stage_matches":matches,
        "rules":dict(totals),"roots_detail":actual,"propagation":dict(prop),"direct_owner_gather_exclusive_matches":4,
        "dual_reference_denominator":4,"ordinary_shared_exclusive_matches":0,
        "scope":"Controlled real-model forward and fixed proposals; no natural-rate or speed estimate. W_O input/output observed, internal quantization and dot product not separated."}

def prior_stage_matrix():
    rows=read("stage_masks.csv")
    groups=defaultdict(list)
    for r in rows:
        groups[r["panel"],r["root"],int(r["position"])].append(r)
    result=defaultdict(lambda:{"windows":0,"mask_cells":0,"passing_mask_cells":0,"passing_with_controls":0,"cells_with_controls":0,"LOCAL_pass":0,"minimum_by_position":{},"frozen_minimum_matches":0,"length_table_minimum_matches":0})
    for (panel,root,position),records in groups.items():
        byarm={r["arm"]:r for r in records}
        assert len(byarm)==10
        passing=[i for i in range(8) if int(byarm[f"keep{i}"]["pass"])]
        minimum=minima(passing)
        out=result[panel]
        out["windows"]+=1
        out["mask_cells"]+=8
        out["passing_mask_cells"]+=len(passing)
        out["cells_with_controls"]+=len(records)
        out["passing_with_controls"]+=sum(int(r["pass"]) for r in records)
        out["LOCAL_pass"]+=int(byarm["LOCAL"]["pass"])
        prior=out["minimum_by_position"].setdefault(str(position),minimum)
        assert prior==minimum
        if records[0]["frozen_mask"]:
            out["frozen_minimum_matches"]+=int(records[0]["frozen_mask"]) in minimum
            out["length_table_minimum_matches"]+=int(records[0]["length_table_mask"]) in minimum
    assert result["32B-F16K-F16V"]["passing_mask_cells"]==56
    assert result["8B-F32K-F16V"]["passing_mask_cells"]==64
    assert result["8B-F32K-F16V"]["frozen_minimum_matches"]==12
    return dict(result)

def ablation():
    rows=read("ablation_timings.csv")
    strata=defaultdict(set)
    for r in rows:strata[r["stratum"]].add(r["root"])
    assert {k:len(v) for k,v in strata.items()}=={"code":6,"math":6}
    groups=defaultdict(dict)
    for r in rows:
        if r["kind"]!="sample":continue
        key=(r["root"],int(r["block"]))
        arms=groups[r["panel"],r["geometry"]].setdefault(key,{})
        assert r["arm"] not in arms
        arms[r["arm"]]=int(r["transaction_ns"])
    output={}
    for (panel,geometry),cells in groups.items():
        roots=sorted({r for r,b in cells})
        blocks=sorted({b for r,b in cells})
        assert len(roots)==12 and len(blocks)==(3 if panel=="auxiliary" else 6)
        contrasts=[("LOCAL","U_full")] if panel=="uniform" else [("SIMPLE","LOCAL")]
        if panel=="primary":contrasts.append(("F","LOCAL"))
        for base,arm in contrasts:
            a=np.asarray([[cells[r,b][base] for b in blocks] for r in roots],dtype=float)
            z=np.asarray([[cells[r,b][arm] for b in blocks] for r in roots],dtype=float)
            logs=np.log(z/a)
            rng=np.random.default_rng(32220261124)
            ri=rng.integers(len(roots),size=(10000,len(roots),1))
            bi=rng.integers(len(blocks),size=(10000,1,len(blocks)))
            saving=100*(1-np.exp(logs[ri,bi].mean(axis=(1,2))))
            output[f"{panel}/{geometry}/{arm}_vs_{base}"]={"independent_roots":len(roots),"blocks":blocks,
                "reduction_pct":float(100*(1-np.exp(logs.mean()))),"crossed_95_pct":np.quantile(saving,[.025,.975]).tolist(),
                "baseline_mean_ms":float(a.mean()/1e6),"candidate_mean_ms":float(z.mean()/1e6),"paired_mean_reduction_ms":float((a-z).mean()/1e6)}
    primary=groups["primary","3p1"]
    decomposition={f"{a}_minus_{b}_ms":mean((r[a]-r[b])/1e6 for r in primary.values()) for a,b in (("SIMPLE","LOCAL"),("SIMPLE","F"),("F","LOCAL"))}
    assert sum(r["kind"]=="sample" for r in rows)==576
    assert sum(r["kind"]=="warmup" for r in rows)==576
    return {"samples":576,"warmups":576,"bootstrap":{"seed":32220261124,"draws":10000,"unit":"independent root and whole time block"},"comparisons":output,"millisecond_decomposition":decomposition}

def opportunity():
    rows=read("natural_opportunity.csv")
    x=np.asarray([[int(r["affected_baseline_verifier_ns"]),int(r["resident_ns"])] for r in rows],dtype=float)
    indices=np.random.default_rng(32220261124).integers(len(rows),size=(10000,len(rows)))
    draws=x[indices].sum(axis=1)
    outputs={"requests":len(rows),"logical_cycles":sum(int(r["logical_cycles"]) for r in rows),"fragmented_cycles":sum(int(r["fragmented_cycles"]) for r in rows),
        "resident_s":float(x[:,1].sum()/1e9),"optimistic_verifier_time_share_pct":float(100*x[:,0].sum()/x[:,1].sum()),
        "root_bootstrap_95_pct":np.quantile(100*draws[:,0]/draws[:,1],[.025,.975]).tolist(),
        "verify_through_commit_time_share_pct":100*sum(int(r["affected_verify_to_commit_ns"]) for r in rows)/x[:,1].sum(),
        "scope":"Opportunity upper bound on this SIMPLE census, not a measured request speedup"}
    assert outputs["requests"]==11 and outputs["logical_cycles"]==445 and outputs["fragmented_cycles"]==4
    return outputs

def crossed(cells):
    roots=sorted({root for root,block in cells})
    blocks=sorted({block for root,block in cells})
    if len(roots)<2 or len(blocks)<2 or len(cells)!=len(roots)*len(blocks):
        return None
    rng=random.Random(341)
    draws=[]
    for _ in range(10000):
        rs=rng.choices(roots,k=len(roots)); bs=rng.choices(blocks,k=len(blocks))
        draws.append(mean(cells[r,b] for r in rs for b in bs))
    draws.sort()
    return [draws[249],draws[9749]]

def service():
    rows=read("service_timings.csv")
    geometry=read("service_case_geometry.csv")
    lookup={(r["panel"],r["pair"]):r for r in geometry}
    assert len(lookup)==52
    assert set(lookup)=={(r["panel"],r["pair"]) for r in rows}
    panels=defaultdict(list)
    for r in rows:panels[r["panel"]].append(r)
    output={}
    for panel,records in panels.items():
        names=(("elastic","elastic"),("elastic","private"),("elastic","direct")) if panel=="elastic" else (("private","private"),("private","collect"),("private","direct"),("collect","direct"))
        if panel=="pilot":names+=(("private1","private4"),)
        comparisons={}
        for number,(base,arm) in enumerate(names):
            groups=defaultdict(list)
            for r in records:
                if int(r["contrast"])==number:groups[r["pair"],int(r["block"])].append(r)
            logs={};differences={};adjacent=[]
            for key,visits in groups.items():
                visits.sort(key=lambda r:int(r["visit"]))
                assert len(visits)==4 and [r["arm"] for r in visits] in ([base,arm,arm,base],[arm,base,base,arm])
                log=[];delta=[]
                for left,right in zip(visits[::2],visits[1::2],strict=True):
                    if number and left["arm"]!=base:left,right=right,left
                    log.append(math.log(int(right["pair_ns"])/int(left["pair_ns"])))
                    delta.append((int(right["pair_ns"])-int(left["pair_ns"]))/1e6)
                logs[key]=mean(log);differences[key]=mean(delta);adjacent.extend(log)
            ci=crossed(logs)
            comparisons[arm+"/"+base]={"complete_cells":len(logs),"independent_pairs":len({r for r,b in logs}),"blocks":len({b for r,b in logs}),
                "time_change_pct":100*math.expm1(mean(logs.values())),"crossed_95_pct":[100*math.expm1(x) for x in ci] if ci else None,
                "paired_mean_delta_ms":mean(differences.values()),
                "aa_median_absolute_adjacent_log_pct":100*median(abs(x) for x in adjacent) if number==0 else None,
                "per_block_change_pct":{b:100*math.expm1(mean(v for (r,t),v in logs.items() if t==b)) for b in sorted({b for r,b in logs})}}
        reservation={arm:sorted({int(r["target_kv_bytes"])/1048576 for r in records if r["arm"]==arm}) for arm in sorted({r["arm"] for r in records})}
        output[panel]={"observations":len(records),"comparisons":comparisons,"target_kv_reserved_MiB":reservation,"completed_counts":sorted({int(r["completed"]) for r in records}),
            "pair_geometries":{pair:lookup[panel,pair]["geometry"] for pair in sorted({r["pair"] for r in records})}}
    assert len(rows)==3264 and output["confirm"]["observations"]==2560
    c=output["confirm"]["comparisons"]
    assert c["direct/private"]["complete_cells"]==160
    assert round(c["direct/private"]["time_change_pct"],2)==42.46
    assert round(c["direct/collect"]["time_change_pct"],2)==-3.79
    assert output["confirm"]["target_kv_reserved_MiB"]=={"collect":[432.0],"direct":[432.0],"private":[864.0]}
    assert output["capacity"]["completed_counts"]==[2] and output["elastic"]["completed_counts"]==[2]
    assert all(int(r["target_kv_bytes"])<=432*1048576 for r in rows if r["panel"] in ("capacity","elastic"))
    return {"bootstrap":{"draws":10000,"seed":341,"units":"independent pair and whole time block; four ABBA/BAAB visits per cell","interval":"sorted draws [249], [9749]"},"panels":output}

def layout_qualification():
    rows=read("layout_qualification.csv")
    totals=defaultdict(lambda:Counter())
    for r in rows:
        t=totals[r["arm"]]
        t["frozen_layouts"]+=int(r["reference"]=="exclusive")
        if int(r["measured"]):
            t[r["reference"]+"_measured"]+=1
            t[r["reference"]+"_pass"]+=int(r["pass"])
            if int(r["pass"]):t[r["reference"]+"_matching_score_rows"]+=int(r["score_rows"])
    assert totals["shared-q1"]["exclusive_pass"]==0 and totals["shared-q1"]["shared_pass"]==15
    assert totals["direct-q4"]["exclusive_pass"]==15 and totals["direct-q4"]["exclusive_matching_score_rows"]==13641
    assert totals["collect-q1"]["exclusive_measured"]==4 and totals["collect-q1"]["exclusive_pass"]==0
    service=read("service_qualification.csv")
    svc=defaultdict(lambda:Counter())
    for r in service:
        if int(r["measured"]):
            key=r["panel"]+"/"+r["arm"]
            svc[key]["requests"]+=1;svc[key]["requests_pass"]+=int(r["pass"])
            svc[key]["full_score_rows"]+=int(r["score_rows"])
    assert svc["confirm/direct-q4"]["requests"]==80 and svc["confirm/direct-q4"]["full_score_rows"]==5622
    live=read("live_draft_qualification.csv")
    live_totals=defaultdict(lambda:Counter())
    for r in live:
        t=live_totals[r["arm"]];t["roots"]+=1;t["pass"]+=int(r["pass"]);t["score_rows"]+=int(r["score_rows"])
    return {"layouts":dict(totals),"service":dict(svc),"live_draft":dict(live_totals),
        "level":"CPU aggregation of anonymized saved numerical comparisons; full vectors/KV are not distributed"}

def joined():
    rows=read("joined_timings.csv")
    ranks=defaultdict(list)
    for r in rows:ranks[r["root"],r["position"],r["arm"]].append(int(r["rank"]))
    assert all(sorted(v)==[0,0,1,1,2,2] for v in ranks.values())
    result={}
    for arm,base in (("P_join","LOCAL"),("P_join","keep4"),("keep4","LOCAL")):
        for panel,positions in (("all",(509,511,765,767)),("low",(509,511)),("high",(765,767))):
            groups=defaultdict(lambda:defaultdict(dict))
            for r in rows:
                if int(r["position"]) in positions:groups[r["root"],int(r["block"])][r["position"]][r["arm"]]=int(r["transaction_ns"])
            cells={k:mean(math.log(v[arm]/v[base]) for v in g.values()) for k,g in groups.items()}
            roots=sorted({r for r,b in cells});blocks=list(range(1,7));rng=random.Random(32720261125)
            # One independent root in each frozen input family. Preserve the
            # original stratified draws, including their RNG consumption.
            draws=[]
            for _ in range(10000):
                rs=[r for root in roots for r in rng.choices([root],k=1)]
                bs=rng.choices(blocks,k=6)
                draws.append(-100*math.expm1(sum(cells[r,b] for r in rs for b in bs)/(len(rs)*6)))
            draws.sort()
            result[f"{arm}/{base}/{panel}"]={"reduction_pct":-100*math.expm1(sum(cells.values())/len(cells)),"crossed_95_pct":[draws[249],draws[9749]],"independent_roots":len(roots),"blocks":6}
    assert len(rows)==144 and round(result["P_join/LOCAL/all"]["reduction_pct"],3)==.471
    return {"samples":len(rows),"full_order_balance":True,"bootstrap_seed":32720261125,"comparisons":result}

def run():
    return {"status":"PASS","level":"CPU statistical reconstruction and synthetic operator replay",
        "schema_validation":validate_schema(),
        "f32_value_holdout":f32_value_holdout(),"stage_matrices":prior_stage_matrix(),"projection_ablation":ablation(),
        "natural_opportunity":opportunity(),"owner_gather":service(),"reference_qualification":layout_qualification(),
        "joined_stages":joined(),"synthetic":replay_synthetic()}

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",type=Path,help="Optional result JSON outside the source tree")
    args=parser.parse_args()
    text=json.dumps(run(),indent=2)+"\n"
    if args.output:
        args.output.parent.mkdir(parents=True,exist_ok=True)
        args.output.write_text(text)
    else:
        print(text,end="")
