"""Independent standard-library replay of the published tables (CPython 3.11)."""
from collections import Counter, defaultdict
from pathlib import Path
from statistics import fmean
import csv
import hashlib
import json
import math
import random
import sys

if not __debug__:
    raise SystemExit("Run without -O or -OO")

HERE = Path(__file__).resolve().parent
ROOT = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE.parents[1] / "reproduce"
DATA = ROOT / "data"
EXPECTED = json.loads((DATA / "expected.json").read_bytes())


def rows(name, count):
    with (DATA / (name + ".csv")).open(newline="") as stream:
        table = list(csv.DictReader(stream))
    assert len(table) == count, name
    return table


def check(value, target):
    assert math.isfinite(value) and abs(value - target) < 2e-10, (value, target)


def signs(values):
    return [sum(x < 1 for x in values), sum(x == 1 for x in values), sum(x > 1 for x in values)]


def interval(logs, samples, ref):
    draws = sorted(math.exp(x) for x in samples)
    assert len(draws) == 10000

    def quantile(p):
        a, b = divmod(p * (len(draws) - 1), 1)
        return draws[int(a)] * (1-b) + draws[int(a)+1] * b

    point = math.exp(fmean(logs))
    lo, hi = quantile(.025), quantile(.975)
    for k, v in zip(("ratio", "ratio_lo", "ratio_hi", "pct", "lo", "hi"),
                    (point, lo, hi, 100*(1-point), 100*(1-hi), 100*(1-lo))):
        check(v, ref[k])
    return dict(ratio=round(point, 12), bounds=[round(lo, 12), round(hi, 12)],
                signs=signs([math.exp(x) for x in logs]))


def a5000():
    table = {(r["case"], int(r["block"]), r["arm"]):float(r["value_s"])
             for r in rows("a5000_confirmation", 96)}
    assert len(table) == 96
    logs = {c:[math.log(table[c,b,"LOCAL"]/table[c,b,"SIMPLE"]) for b in range(1,13)]
            for c in ("negative","positive","C0","C1")}
    logs["interaction"] = [a-b for a,b in zip(logs["positive"], logs["negative"])]
    logs["equal_conversation_overall"] = [(a+b)/2 for a,b in zip(logs["C0"], logs["C1"])]
    rng = random.Random(20261117)
    draws = [[rng.randrange(12) for _ in range(12)] for _ in range(10000)]
    return {k:interval(v, (fmean(v[i] for i in draw) for draw in draws), EXPECTED["a5000"][k])
            for k,v in logs.items()}


def rtx():
    table = {(int(r["root_slot"]),int(r["round"]),r["arm"]):float(r["service_s"])
             for r in rows("rtx_confirmation", 864)}
    assert len(table) == 864
    draws = [json.loads(line) for line in (DATA/"rtx_bootstrap_indices.jsonl").read_text().splitlines()]
    assert all(len(d["roots"])==24 and len(d["blocks"])==6 and
               all(0<=x<24 for x in d["roots"]) and all(0<=x<6 for x in d["blocks"]) for d in draws)
    result = {}
    for key in ("C1/B","C4/C1","C4/B"):
        a,b = key.split("/")
        grid = [[fmean(math.log(table[i,2*j+k,a]/table[i,2*j+k,b]) for k in (0,1))
                 for j in range(6)] for i in range(24)]
        samples = (fmean(grid[i][j] for i in d["roots"] for j in d["blocks"]) for d in draws)
        result[key] = interval(list(map(fmean,grid)), samples, EXPECTED["rtx"][key])
    return result


def prior():
    data = defaultdict(lambda:defaultdict(list))
    for r in rows("prior_pairs",1134):
        data[r["study_pr"]+":"+r["contrast"]][r["root"]].append(
            math.log(float(r["candidate_s"])/float(r["control_s"])))
    assert data.keys()==EXPECTED["prior"].keys() and len(data)==27
    result = {}
    for k,roots in data.items():
        ref = EXPECTED["prior"][k]
        assert roots.keys()==ref["root_ratios"].keys()
        values = {i:math.exp(fmean(v)) for i,v in roots.items()}
        for i,v in values.items():
            check(v,ref["root_ratios"][i])
        point = math.exp(fmean(map(math.log,values.values())))
        check(point,ref["ratio"])
        check(100*(1-point),ref["reduction_pct"])
        result[k] = dict(signs=signs(list(values.values())), ratio=round(point,12))
    return result


def m1():
    groups = defaultdict(list)
    for r in rows("m1_requests",288):
        if r["kind"]=="measurement":
            groups[r["arm"],r["root"]].append(float(r["service_s"]))
    roots = sorted({i for a,i in groups})
    assert len(roots)==16 and len(groups)==64 and all(len(v)==4 for v in groups.values())
    totals = {k:math.fsum(v) for k,v in groups.items()}
    arms = {a:math.fsum(totals[a,i] for i in roots) for a in EXPECTED["m1"]["arm_total_s"]}
    for a,v in arms.items():
        check(v,EXPECTED["m1"]["arm_total_s"][a])
    result = {}
    for c in EXPECTED["m1"]["contrasts"]:
        a,b = c["candidate"],c["control"]
        ratios = [totals[a,i]/totals[b,i] for i in roots]
        for x,y in zip(sorted(ratios),sorted(c["root_ratios"]),strict=True):
            check(x,y)
        check(arms[a]/arms[b],c["ratio"])
        result[a+"/"+b] = dict(signs=signs(ratios),ratio=round(arms[a]/arms[b],12))
    interaction = math.exp(fmean(math.log((totals["L_P_D4",i]/totals["W_P_D4",i])/
                               (totals["L_L4_D4",i]/totals["W_L4_D4",i])) for i in roots))
    check(interaction,EXPECTED["m1"]["interaction"]["ratio"])
    result["interaction"] = round(interaction,12)
    return result


def replay():
    files = json.loads((ROOT/"SOURCE_MAP.json").read_bytes())["files"]
    assert {f["file"] for f in files} == {"data/"+p.name for p in DATA.iterdir() if p.is_file()}
    for f in files:
        assert hashlib.sha256((ROOT/f["file"]).read_bytes()).hexdigest()==f["sha256"]
    roles = Counter("|".join(r[k] for k in ("included","stage","role","exclusion_reason"))
                    for r in rows("rtx_request_roles",1764))
    return dict(a5000=a5000(),rtx=rtx(),roles=roles,prior=prior(),m1=m1())


if __name__=="__main__":
    result = replay()
    assert result==json.loads((HERE/"receipt.json").read_bytes())
    print("PASS", len(result["prior"]), "historical contrasts, 9 interval checks")
