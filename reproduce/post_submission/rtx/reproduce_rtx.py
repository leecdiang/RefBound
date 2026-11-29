#!/usr/bin/env python3
"""CPU reconstruction from anonymous RTX measurements (Python 3.10+, stdlib)."""
if not __debug__:
    raise SystemExit('Run without -O/-OO: this artifact uses mandatory assertions.')

import argparse
from collections import Counter, defaultdict
import json
import math
from pathlib import Path
import random
import statistics as st
import sys
sys.dont_write_bytecode = True

HERE = Path(__file__).resolve().parent


def read(name):
    return json.loads((HERE / name).read_text())


def read_rows(name):
    return [json.loads(line) for line in (HERE / name).read_text().splitlines()]



def validate_schema(value, schema, path):
    allowed = schema.get('type', [])
    kind = ('null' if value is None else 'boolean' if isinstance(value, bool)
            else 'integer' if isinstance(value, int) else 'number' if isinstance(value, float)
            else 'string' if isinstance(value, str) else 'array' if isinstance(value, list) else 'object')
    assert kind in allowed or (kind == 'integer' and 'number' in allowed), (path, kind, allowed)
    if isinstance(value, dict):
        assert set(schema['required']) <= set(value), (path, 'missing fields')
        assert schema['additionalProperties'] is False
        assert set(value) <= set(schema['properties']), (path, 'unapproved fields')
        for k,v in value.items(): validate_schema(v, schema['properties'][k], path+'.'+k)
    if isinstance(value, list):
        for i,v in enumerate(value): validate_schema(v, schema['items'], f'{path}[{i}]')


def validate_inputs():
    contract = read('DATA_SCHEMA.json')
    assert contract['format_version'] == 1
    for name,spec in contract['files'].items():
        rows = read_rows(name) if spec['format'] == 'jsonl' else [read(name)]
        for i,row in enumerate(rows): validate_schema(row,spec['schema'],f'{name}:{i}')

def quantile(values, p):
    values = sorted(values)
    x = p * (len(values) - 1)
    i = int(x)
    w = x - i
    return values[i] * (1 - w) + values[min(i + 1, len(values) - 1)] * w


def binomial_cdf(k, n, p):
    return sum(math.comb(n, i) * p**i * (1-p)**(n-i) for i in range(k+1))


def inverse_binomial_cdf(k, n, target):
    low, high = 0., 1.
    for _ in range(55):
        mid = (low + high) / 2
        if binomial_cdf(k, n, mid) > target:
            low = mid
        else:
            high = mid
    return (low + high) / 2


def census_group(rows, interval=False):
    counts = [sum(o['first_published_position'] is not None for o in r['owners']) for r in rows]
    n = len(rows)
    k = sum(v > 0 for v in counts)
    req = [o for r in rows for o in r['owners']]
    out = {'pairs': n, 'requests': 2*n, 'pair_forks': k, 'request_forks': sum(counts),
           'zero_fork_pairs': n-k, 'zero_fork_requests': 2*n-sum(counts)}
    out['arithmetic'] = {phase: {field: sum(o[phase][field] for o in req)
                                    for field in ['rows', 'score_diff', 'argmax_diff']}
                         for phase in ['prefill_internal', 'prefill_last', 'generation']}
    out['prefill_argmax_change_without_published_fork_requests'] = sum(
        o['prefill_internal']['argmax_diff'] > 0 and o['first_published_position'] is None for o in req)
    out['published_event_kinds'] = dict(Counter(o['first_publish_kind'] for o in req if o['first_publish_kind']))
    if interval:
        lower = inverse_binomial_cdf(k-1, n, .975) if k else 0.
        upper = inverse_binomial_cdf(k, n, .025) if k < n else 1.
        rng = random.Random(20261129)
        boot = [sum(rng.choices(counts, k=n))/(2*n) for _ in range(20000)]
        # Inclusive 2.5/97.5 percentiles match the frozen analysis implementation.
        ci = st.quantiles(boot, n=40, method='inclusive')[0::38]
        out['pair_exact_95'] = [lower, upper]
        out['request_pair_bootstrap_95'] = ci
    return out


def q4_summary(rows):
    executed = [r for r in rows if r['q4_executed']]
    owners = [o['q4'] for r in executed for o in r['owners']]
    return {'selected_pairs': len(rows), 'executed_pairs': len(executed),
            'both_owners_executed_q4_pairs': sum(all(o['q4']['transactions'] > 0 for o in r['owners']) for r in executed),
            'publication_equal_pairs': sum(all(o['q4']['publication_match'] for o in r['owners']) for r in executed),
            'score_equal_pairs': sum(all(o['q4']['score_match'] for o in r['owners']) for r in executed),
            'requests_with_q4': sum(o['transactions'] > 0 for o in owners)}


def census():
    rows = read_rows('census_pairs.jsonl')
    assert [r['run_order'] for r in rows] == list(range(166))
    assert len({r['pair'] for r in rows}) == 166
    assert all([o['owner'] for o in r['owners']] == [0, 1] for r in rows)
    assert all(r['historically_exposed'] == any(o['historically_exposed'] for o in r['owners']) for r in rows)
    primary = [r for r in rows if not r['historically_exposed']]
    result = {'primary': {}, 'original_cohort': {}, 'exposed': {}, 'q4_revised_blind': {}, 'q4_original_blind': {}}
    for layer in ['ordinary', 'long_short']:
        result['primary'][layer] = census_group([r for r in primary if r['layer'] == layer], True)
        result['original_cohort'][layer] = census_group([r for r in rows if r['layer'] == layer])
        result['exposed'][layer] = census_group([r for r in rows if r['layer'] == layer and r['historically_exposed']])
        result['q4_revised_blind'][layer] = q4_summary([r for r in rows if r['layer'] == layer and r['revised_blind_q4']])
        result['q4_original_blind'][layer] = q4_summary([r for r in rows if r['layer'] == layer and r['original_blind_q4']])
    result['pooled_descriptive'] = census_group(primary)
    result['q4_posthoc_primary_forks'] = q4_summary([r for r in primary if r['posthoc_fork_q4']])
    result['q4_blind_posthoc_overlap_pairs'] = sum(r['revised_blind_q4'] and r['posthoc_fork_q4'] for r in primary)
    return result


def matched_context():
    rows = read_rows('matched_pairs.jsonl')
    design = read('matched_design.json')
    assert design['context'] == {'n_ctx':3072,'n_ctx_seq':3072,'n_seq_max':2,'n_batch':32,'n_ubatch':32}
    assert design['width'] == 1 and design['observed'] and not design['forced']
    assert len(design['common_program_sha256']) == 64
    assert all(m['sha256'] == m['census_sha256'] for m in design['mathematics_modules'])
    assert len(design['runs']) == 64
    assert {(r['pair'],r['arm']) for r in design['runs']} == {(p['pair'],a) for p in rows for a in ['private','shared','repeat-private','repeat-shared']}
    assert all(r['contexts'] == (2 if r['arm'].endswith('private') else 1) for r in design['runs'])
    events = read_rows('matched_first_fork_events.jsonl')
    census_rows = {r['pair']: r for r in read_rows('census_pairs.jsonl')}
    assert [r['panel_order'] for r in rows] == list(range(16))
    assert len({r['pair'] for r in rows}) == 16
    for r in rows:
        c = census_rows[r['pair']]
        assert c['original_blind_q4'] and c['historically_exposed'] == r['historically_exposed']
        assert [o['historically_exposed'] for o in c['owners']] == [o['historically_exposed'] for o in r['owners']]
        assert [o['first_published_position'] for o in c['owners']] == [o['first_published_position'] for o in r['owners']]
        for check in ['private_repeat_equal','shared_repeat_equal','private_old_reference_equal','shared_old_reference_equal']:
            owner_checks = all(all(o['checks'][check].values()) for o in r['owners'])
            if check.endswith('repeat_equal'):
                owner_checks = owner_checks and r['repeat_event_stream_equal'][check.split('_')[0]]
            assert r['checks'][check] == owner_checks
    req = [o for r in rows for o in r['owners']]
    fork_requests = {(r['pair'], o['owner']) for r in rows for o in r['owners'] if o['first_published_position'] is not None}
    assert {(e['pair'], e['owner']) for e in events} == fork_requests and len(events) == len(fork_requests)
    early = [e for e in events if e['first_cross_owner_reuse_event'] is None or e['score_event'] < e['first_cross_owner_reuse_event']]
    owner_positions = {(r['pair'], o['owner']): o['first_published_position'] for r in rows for o in r['owners']}
    for e in events:
        assert e['first_published_position'] == owner_positions[e['pair'], e['owner']]
        assert e['score_event'] < e['publication_event']
        assert e['first_cross_owner_reuse_event'] is None or e['first_cross_owner_reuse_slot'] is not None
        if e['first_cross_owner_reuse_event'] is not None:
            assert e['reuse_new_owner'] != e['reuse_previous_owner']
            assert e['reuse_previous_owner_release_event'] < e['first_cross_owner_reuse_event']
    late = [e for e in events if e not in early]
    assert len(late) == 1
    e = late[0]
    assert [e[k] for k in ['peer_release_event', 'first_cross_owner_reuse_event', 'score_event', 'publication_event']] == [998, 999, 1027, 1028]
    assert (e['first_cross_owner_reuse_slot'], e['score_slot'], e['first_published_position']) == (0, 28, 47)
    def sub(rs):
        os = [o for r in rs for o in r['owners']]
        k = sum(any(o['first_published_position'] is not None for o in r['owners']) for r in rs)
        t = sum(o['first_published_position'] is not None for o in os)
        return {'pairs':len(rs), 'requests':len(os), 'pair_forks':k, 'request_forks':t,
                'zero_fork_pairs':len(rs)-k, 'zero_fork_requests':len(os)-t}
    return {'all': sub(rows), 'unexposed_original_blind': sub([r for r in rows if not r['historically_exposed']]),
            'exposed': sub([r for r in rows if r['historically_exposed']]),
            'checks': {k: sum(r['checks'][k] for r in rows) for k in rows[0]['checks']},
            'old_first_positions_match_pairs': sum(all(o['first_published_position'] == o['old_first_published_position'] and o['old_fork_identity_matches'] for o in r['owners']) for r in rows),
            'first_forks_before_cross_owner_reuse': len(early), 'first_forks':len(events),
            'exception_event_sequence': e,
            'arithmetic':{p:{k:sum(o[p][k] for o in req) for k in ['rows','score_changes','argmax_changes']} for p in ['prefill','generation']}}


def effect(values):
    return -100 * math.expm1(st.fmean(values))


def log_ratio(row, baseline='ROW-CROP', candidate='RUN-LOCAL'):
    t = row['milliseconds']
    assert all(math.isfinite(v) and v > 0 for v in t.values())
    return math.log(t[candidate] / t[baseline])


def grouped_matrix(rows, baseline='ROW-CROP', candidate='RUN-LOCAL'):
    domains = defaultdict(set)
    table = {}
    for r in rows:
        domains[r['stratum']].add(r['case'])
        key = (r['case'],r['block'])
        assert key not in table
        table[key] = log_ratio(r, baseline, candidate)
    blocks = sorted({r['block'] for r in rows})
    assert len(table) == sum(map(len,domains.values()))*len(blocks)
    return [[[table[root,b] for b in blocks] for root in sorted(roots)] for _,roots in sorted(domains.items())]


def crossed(rows, count, seed, baseline='ROW-CROP', candidate='RUN-LOCAL'):
    groups = grouped_matrix(rows,baseline,candidate)
    nb = len(groups[0][0]); rng = random.Random(seed); draws=[]
    for _ in range(count):
        sampled = [r for g in groups for r in rng.choices(g,k=len(g))]
        blocks = rng.choices(range(nb),k=nb)
        draws.append(effect(r[b] for r in sampled for b in blocks))
    return {'independent_inputs':sum(map(len,groups)), 'blocks':nb, 'paired_observations':len(rows),
            'baseline':baseline, 'candidate':candidate,
            'saved_pct':effect(log_ratio(r,baseline,candidate) for r in rows),
            'crossed_95_pct':[quantile(draws,.025),quantile(draws,.975)]}


def first_draw(groups,rng):
    blocks = rng.choices(range(len(groups[0][0])),k=len(groups[0][0]))
    return st.fmean(r[b] for g in groups for r in rng.choices(g,k=len(g)) for b in blocks)


def timing():
    rows = read_rows('timing_pairs.jsonl'); design=read('timing_design.json')
    fixed = [r for r in rows if r['panel']=='transaction']
    initial = [r for r in rows if r['panel']=='request_initial']
    extension = [r for r in rows if r['panel']=='request_extension']
    out={'fixed_transaction':{}}
    for length in [253,254,255,249]:
        rs=[r for r in fixed if r['history_length']==length]
        contrasts=[('ROW-CROP','RUN-LOCAL')]
        if length==253:contrasts.extend([('ROW-CROP','WHOLE'),('WHOLE','RUN-LOCAL')])
        out['fixed_transaction'][str(length)] = [crossed(rs,design['transaction']['replicates'],design['transaction']['seed'],b,c) for b,c in contrasts]
    out['request_initial']=crossed(initial,design['request_initial']['replicates'],design['request_initial']['seed'])
    groups=grouped_matrix(initial)
    # Regenerate the pre-frozen extension weight from centered first-panel variance.
    matrix=[r for g in groups for r in g];n,m=len(matrix),len(matrix[0]);mean=st.fmean(v for r in matrix for v in r)
    rowmeans=[st.fmean(r) for r in matrix];cols=[st.fmean(r[j] for r in matrix) for j in range(m)]
    residual=sum((matrix[i][j]-rowmeans[i]-cols[j]+mean)**2 for i in range(n) for j in range(m))/((n-1)*(m-1))
    rootvar=max(0,st.variance(rowmeans)-residual/m);blockvar=max(0,st.variance(cols)-residual/n)
    centered=[[[v-mean for v in r] for r in g] for g in groups]
    rng=random.Random(design['extension_planning_seed'])
    var0=st.variance(sorted(first_draw(centered,rng) for _ in range(10000)))
    cohortvar=rootvar/8+blockvar/2+residual/16
    needed=math.ceil(cohortvar*(1/((.01/1.96)**2)-1/var0));var1=cohortvar/needed
    weight=var1/(var0+var1)
    assert needed==design['request_extension']['cohorts']==13
    assert math.isclose(weight,design['request_extension']['first_weight'],rel_tol=0,abs_tol=1e-14)
    assert len({r['case'] for r in initial})==32 and len({r['case'] for r in extension})==104
    assert not ({r['case'] for r in initial}&{r['case'] for r in extension})
    cohorts=[]
    for c in range(13):
        rs=[r for r in extension if r['cohort']==c]
        assert len(rs)==16 and len({r['case'] for r in rs})==8 and len({r['block'] for r in rs})==2
        cohorts.append(st.fmean(log_ratio(r) for r in rs))
    rng=random.Random(design['request_extension']['seed']);supp=[];joint=[]
    for _ in range(design['request_extension']['bootstrap']):
        a=first_draw(groups,rng);b=st.fmean(rng.choices(cohorts,k=len(cohorts)))
        supp.append(-100*math.expm1(b));joint.append(-100*math.expm1(weight*a+(1-weight)*b))
    out['request_extension']={'independent_inputs':104,'cohorts':13,'blocks':26,'paired_observations':208,
                              'saved_pct':effect(cohorts),'crossed_95_pct':[quantile(supp,.025),quantile(supp,.975)]}
    out['request_combined']={'independent_inputs':136,'paired_observations':400,'first_weight':weight,
        'saved_pct':-100*math.expm1(weight*mean+(1-weight)*st.fmean(cohorts)),
        'crossed_95_pct':[quantile(joint,.025),quantile(joint,.975)]}
    return out


def minimum_masks(passing):
    sets={m:set() if m=='000' else set(m) for m in passing}
    return [m for m,s in sets.items() if not any(t<s for t in sets.values())]


def placement():
    rows=read_rows('placement_masks.jsonl');layouts=defaultdict(list)
    for r in rows:layouts[r['layout']].append(r)
    detail={};rule_counts=defaultdict(Counter)
    for layout,rs in layouts.items():
        local=[r for r in rs if r['retained_mask']=='LOCAL'];assert len(local)==1
        masks=[r for r in rs if r['retained_mask']!='LOCAL'];assert len(masks)==8
        valid=[r['retained_mask'] for r in masks if r['shared_reference_pass']]
        minima=minimum_masks(valid)
        detail[layout]={'root':rs[0]['root'],'group':rs[0]['group'],'geometry':rs[0]['history_slot_or_middle'],
                        'passing_masks':valid,'minimal_masks':minima,'local_shared_match':local[0]['shared_reference_pass']}
        if rs[0]['rules']:
            for rule,decision in rs[0]['rules'].items():
                verdict='abstain' if decision=='ABSTAIN' else 'miss' if decision not in valid else 'minimal' if decision in minima else 'over_repair'
                rule_counts[rule][verdict]+=1
    deep=read('placement_deep_difference.json')
    assert deep['first_layer']==deep['earlier_layers_equal']==11
    assert [r['different_words']['PV'] for r in deep['rows']]==[1,0,0,0]
    assert all(r['same_visible_v'] and r['same_visible_probability'] for r in deep['rows'])
    return {'layouts':len(layouts),'mechanism_layouts':sum(x['group']!='control' for x in detail.values()),
            'independent_mechanism_roots':len({x['root'] for x in detail.values() if x['root'] is not None}),
            'local_shared_passes':sum(x['local_shared_match'] for x in detail.values()),
            'layout_details':detail,'rule_counts':{k:dict(v) for k,v in rule_counts.items()},'deep_difference':deep}


def dual_reference():
    rows=read_rows('dual_reference_owners.jsonl');out={}
    for impl in sorted({r['implementation'] for r in rows}):
        out[impl]={}
        for reference in sorted({r['reference'] for r in rows if r['implementation']==impl}):
            rs=[r for r in rows if r['implementation']==impl and r['reference']==reference]
            grouped=defaultdict(list)
            for r in rs:
                assert r['combined_equal']==(r['scores_equal'] and r['states_equal'])
                grouped[r['layout']].append(r)
            assert all(sorted(r['owner'] for r in x)==[0,1] for x in grouped.values())
            joint=sum(all(r['combined_equal'] for r in x) for x in grouped.values())
            assert all(r['layout_pass']==all(x['combined_equal'] for x in grouped[r['layout']]) for r in rs)
            out[impl][reference]={'layouts':len(grouped),'joint_passes':joint,'score_vectors':sum(r['score_rows'] for r in rs),
               'owner_passes':{str(o):sum(r['combined_equal'] for r in rs if r['owner']==o) for o in [0,1]}}
    return out


def check_subset(actual,expected,path='result'):
    if isinstance(expected,dict):
        for k,v in expected.items():check_subset(actual[k],v,path+'.'+k)
    elif isinstance(expected,list):
        assert len(actual)==len(expected),(path,len(actual),len(expected))
        for i,(a,b) in enumerate(zip(actual,expected)):check_subset(a,b,f'{path}[{i}]')
    elif isinstance(expected,float):
        assert math.isclose(actual,expected,abs_tol=1e-10,rel_tol=1e-10),(path,actual,expected)
    else:assert actual==expected,(path,actual,expected)


def run():
    validate_inputs()
    from synthetic_pv import run as synthetic_run
    result={'census':census(),'matched_context':matched_context(),'timing':timing(),
            'placement':placement(),'dual_reference':dual_reference(),'synthetic_pv':synthetic_run()}
    check_subset(result,read('EXPECTED.json'))
    result['status']='PASS'
    return result


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path);args=p.parse_args()
    result=run();text=json.dumps(result,indent=2)+'\n'
    if args.output:args.output.parent.mkdir(parents=True,exist_ok=True);args.output.write_text(text)
    else:print(text,end='')


if __name__=='__main__':main()
