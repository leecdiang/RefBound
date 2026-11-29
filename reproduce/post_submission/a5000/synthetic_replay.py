#!/usr/bin/env python3
"""CPU arithmetic witnesses. Synthetic operands only; no model or GPU needed.

The FMA path aligns exact integer significands before one ties-to-even binary32
rounding. The tested witnesses use finite normal numbers and zero; this is not a
general CUDA emulator for subnormals, NaNs, or unobserved dispatches.
"""
import json
import math
from pathlib import Path
import struct

HERE = Path(__file__).resolve().parent
if not __debug__:
    raise RuntimeError("Run without -O or -OO: evidence assertions are mandatory")

def f32(value):
    return struct.unpack("<f", struct.pack("<f", value))[0]

def half(value):
    return struct.unpack("<e", struct.pack("<e", value))[0]

def word(value):
    return struct.pack(">f", value).hex()

def value(bits):
    return struct.unpack(">f", bytes.fromhex(bits))[0]

def parts(x):
    bits = int(word(x), 16)
    exponent = (bits >> 23) & 255
    assert exponent != 255, "finite operands required"
    mantissa = (bits & 0x7fffff) + (0x800000 if exponent else 0)
    return (-mantissa if bits >> 31 else mantissa), (exponent - 150 if exponent else -149)

def nearest(n, exponent):
    if not n:
        return 0.0
    sign = -1 if n < 0 else 1
    magnitude = abs(n)
    quantum = max(magnitude.bit_length()-1+exponent, -126)-23
    drop = quantum-exponent
    units = magnitude
    if drop > 0:
        units, discarded = divmod(magnitude, 1 << drop)
        midpoint = 1 << (drop-1)
        if discarded > midpoint or (discarded == midpoint and units % 2):
            units += 1
    return sign*math.ldexp(units, max(quantum, exponent))

def fma(acc, v, p):
    if v == 0 or p == 0:
        return f32(acc+v*p)
    a, ae = parts(acc)
    b, be = parts(v)
    c, ce = parts(p)
    exponent = min(ae, be+ce)
    n = (a << (ae-exponent)) + ((b*c) << (be+ce-exponent))
    return nearest(n, exponent)

def block_for(extent):
    assert extent > 0 and extent % 2 == 0
    return min(range(32,257,32), key=lambda block: (extent+2*block-1)//(2*block))

def warp_reduce(values):
    lanes = list(values)+[0.0]*(32-len(values))
    for shift in (16,8,4,2,1):
        lanes = [f32(x+lanes[i ^ shift]) for i,x in enumerate(lanes)]
    return lanes[0]

def execute(extent, operand_words, mode, masked_value=1.0):
    live = {r["slot"]:(value(r["p_bits"]),value(r["v_bits"])) for r in operand_words}
    assert all(0 <= s < extent for s in live)
    threads = block_for(extent)
    lanes=[]
    for thread in range(threads):
        accumulator=0.0
        halves=[0.0,0.0]
        for pair in range(thread,extent//2,threads):
            for component in (0,1):
                p,v = live.get(2*pair+component,(0.0,masked_value))
                if mode=="f16":
                    halves[component] = half(halves[component]+half(half(v)*half(p)))
                elif mode=="f32-fused":
                    accumulator=fma(accumulator,v,p)
                elif mode=="f32-unfused":
                    accumulator=f32(accumulator+f32(v*p))
                else:
                    raise ValueError(mode)
        lanes.append(f32(sum(halves)) if mode=="f16" else accumulator)
    return warp_reduce([warp_reduce(lanes[i:i+32]) for i in range(0,threads,32)])

def run():
    witnesses=json.loads((HERE/"synthetic_witnesses.json").read_text())
    results={}
    comparisons=0
    for case in witnesses:
        arithmetic={}
        for mode,expected in case["expected_words"].items():
            actual=[word(execute(n,case["operands"],mode)) for n in case["extents"]]
            assert actual==expected, (case["case"],mode,actual,expected)
            assert actual==[word(execute(n,case["operands"],mode,-7.0)) for n in case["extents"]]
            arithmetic[mode]=actual
            comparisons+=len(actual)
        results[case["case"]]=arithmetic
    native=json.loads((HERE/"synthetic_native_observations.json").read_text())
    for case in native:
        mode="f16" if case["dtype"]=="f16" else "f32-fused"
        assert case["nonuniform"]==0
        assert block_for(case["extent"])==case["block_threads"]
        actual=word(execute(case["extent"],case["operand_words"],mode,value(case["masked_v_bits"])))
        assert actual==case["observed_word"], (case,actual)
    return {"level":"CPU synthetic operator replay; native observations are saved evidence",
            "synthetic_cpu_words_checked":comparisons,"synthetic_native_observations_matched":len(native),"witnesses":results}

if __name__=="__main__":
    print(json.dumps(run(),indent=2))
