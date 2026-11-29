"""CPU-only discriminator for finite operands on the archived FP16 MMVF path.

Run with Python 3.8+ (standard library): python synthetic_pv.py
Printed binary32 bit patterns are software results, not measurements from CUDA.
"""
if not __debug__:
    raise SystemExit('Run without -O/-OO: this artifact uses mandatory assertions.')

import json
import struct
from pathlib import Path


def round_to(fmt, value):
    return struct.unpack("<" + fmt, struct.pack("<" + fmt, value))[0]


def f32bits(value):
    return struct.pack(">f", value).hex()


def block(extent):
    return min(range(32, 257, 32), key=lambda n: (extent + 2*n - 1)//(2*n))


def warp(values, zero, add):
    lanes = list(values) + [zero] * (32 - len(values))
    for distance in (16, 8, 4, 2, 1):
        lanes = [add(x, lanes[i ^ distance]) for i, x in enumerate(lanes)]
    return lanes[0]


def reduction(extent, threads, products, symbolic):
    # products are visible per-slot terms, already rounded to binary16.
    # For the numeric witness, omitted slots have finite positive V and +0 P.
    # The symbolic mode ignores neutral terms and allows operand exchange,
    # while preserving type, association, lane assignments and pair fold.
    def add(x, y, kind):
        if not symbolic:
            return round_to(kind, x+y)
        if x is None or y is None:
            return y if x is None else x
        lhs, rhs = sorted((x, y))
        return f"{kind}({lhs},{rhs})"

    zero = None if symbolic else 0.0
    lanes = [[zero, zero] for _ in range(threads)]
    for slot in range(extent):
        pair, component = divmod(slot, 2)
        acc = lanes[pair % threads]
        acc[component] = add(acc[component], products.get(slot, zero), "e")
    add32 = lambda x, y: add(x, y, "f")
    folded = [add32(lo, hi) for lo, hi in lanes]
    warps = [warp(folded[i:i+32], zero, add32) for i in range(0, threads, 32)]
    return warp(warps, zero, add32)


def compare(slots, extents, operands=None):
    slots = sorted(slots)
    symbols = {slot: str(i) for i, slot in enumerate(slots)}
    def execute(e, data, symbolic):
        return reduction(e, block(e), data, symbolic)
    result = {
        "live_tokens": len(slots),
        "pv_blocks": [block(e) for e in extents],
        "same_symbolic_tree": execute(extents[0], symbols, True) == execute(extents[1], symbols, True),
    }
    if operands is not None:
        probs, vals = operands
        assert len(probs) == len(vals) == len(slots) and sum(probs) == 1.0
        products = {slot: round_to("e", round_to("e", p)*round_to("e", v))
                    for slot,p,v in zip(slots,probs,vals)}
        values = [execute(e, products, False) for e in extents]
        result.update(output=values, binary32=[f32bits(v) for v in values])
    return result


def dense_sweep():
    # Source schedule, conditional on the same CUDA kernel families. This
    # extrapolation is separate from the actually admitted C3072 domain.
    edges = []
    for old in range(256, 40960, 256):
        wide = old + 256
        b0, b1 = block(old), block(wide)
        if b0 != b1:
            max_pairs = (old+1)//2
            moved = any((i % b0, i//b0) != (i % b1, i//b1) for i in range(max_pairs))
            edges.append([old, wide, b0, b1, moved])
    return edges


def run():
    out = {}
    for name, prefix, equal in [("opposite_component",382,True), ("same_component",383,False)]:
        rows = compare([prefix,767], (768,1024), ([0.5,0.5],[2.0,2**-10]))
        assert rows["same_symbolic_tree"] is equal
        assert rows["binary32"] == (["3f801000","3f801000"] if equal else ["3f800000","3f801000"])
        out[name] = rows
    for name, mid, equal in [("long_A",1344,True), ("long_B",1312,False), ("long_C",1280,False)]:
        prefix = list(range(512,528)) + list(range(mid,mid+16))
        out[name] = []
        for end in (1791,1792):
            live = prefix + list(range(1760,end))
            row = compare(live, (1792,2048))
            pairs = {i//2 for i in live}
            row["pair_owner_collisions"] = [len(pairs)-len({p % b for p in pairs}) for b in [224,256]]
            assert row["same_symbolic_tree"] is equal
            out[name].append(row)
        if name == "long_B":
            live = prefix + list(range(1760,1792))
            v = {1312:8.0, 1760:2**-8}
            w = compare(live,(1792,2048),([1/64]*64,[v.get(i,0.0) for i in live]))
            assert w["output"] == [0.125, 0.12506103515625]
            out[name][1]["operator_witness"] = w["output"]
        if name == "long_C":
            live = prefix + list(range(1760,1792))
            large = {512:32768.0, 1280:-32768.0, 1760:2**-10}
            others = [i for i in live if i not in large]
            extra = set(others[:19])
            probs = [1/8 if i in large else (2 if i in extra else 1)/128 for i in live]
            w = compare(live,(1792,2048),(probs,[large.get(i,0.0) for i in live]))
            assert w["output"] == [0.0,2**-13]
            out[name][1]["operator_witness"] = w["output"]
    out["dense_changes_through_model_max_conditional"] = dense_sweep()
    # Enumerate every disjoint middle run on the predeclared 16-slot grid.
    # Descriptive source analysis only; these are not GPU labels.
    family = {"same": [], "changed_without_pair_collision": [], "changed_with_pair_collision": []}
    for mid in range(544, 1729, 16):
        prefix = list(range(512,528)) + list(range(mid,mid+16))
        live = prefix + list(range(1760,1792))
        row = compare(live, (1792,2048))
        pairs = {i//2 for i in live}
        collided = any(len({p % b for p in pairs}) < len(pairs) for b in (224,256))
        label = "same" if row["same_symbolic_tree"] else (
            "changed_with_pair_collision" if collided else "changed_without_pair_collision")
        family[label].append(mid)
    assert [len(x) for x in family.values()] == [31,32,12]
    out["family_64_live_tokens"] = family
    observed = json.loads((Path(__file__).resolve().parent/'synthetic_native_observations.json').read_text())
    expected = {'382':{768:'3f801000',1024:'3f801000'},
                '383':{768:'3f800000',1024:'3f801000'},
                '1312':{1792:'3e000000',2048:'3e001000'},
                '1280':{1792:'00000000',2048:'39000000'}}
    assert len(observed) == 16
    for row in observed:
        assert row['masked_probability_bits'] == '00000000'
        assert row['output_binary32'] == expected[row['witness']][row['extent']]
        assert row['uniform_output'] and row['bit_exact'] and row['stock_dispatch']
    out['archived_synthetic_native_observations_consistent'] = len(observed)
    return out


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
