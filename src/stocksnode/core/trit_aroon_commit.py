"""Aroon oscillator trits next to trit_side_commit.py: bars since high/low in a trailing window -> balanced trits -> pack -> side_commit. Pure math.

Oscillator = Aroon-Up - Aroon-Down over the prior `window` bars plus the current one, range [-100, 100].
Oscillator > hi -> +1 (uptrend), < lo -> -1 (downtrend), otherwise 0.
Each port keeps its own commit chain over the same trits.
Ports (names only, no addresses): Home, OSai, FieldCore, Flagstaff, JuniorLLM.
"""
from __future__ import annotations

import hashlib

try:
    from .trit_side_commit import LAYER_ONE, MINT, RATE, SOCKET, pack, side_commit, unpack
except ImportError:
    from trit_side_commit import LAYER_ONE, MINT, RATE, SOCKET, pack, side_commit, unpack

FETCH = False
UE5_LAUNCH = False
PORTS = ("Home", "OSai", "FieldCore", "Flagstaff", "JuniorLLM")
GENESIS = "0" * 16


def aroon_osc(highs, lows, window: int = 5) -> list[float]:
    """Aroon oscillator per index i >= window: 100 * (since_low - since_high) / window over the last window+1 bars.

    since_high = bars since the highest high in the window (0 = current bar); ties take the most recent bar.
    Range [-100, 100]."""
    if window < 2:
        raise ValueError("need window >= 2")
    if len(highs) != len(lows):
        raise ValueError("highs, lows must be same length")
    out = []
    for i in range(window, len(highs)):
        hw = highs[i - window : i + 1]
        lw = lows[i - window : i + 1]
        hi_idx = max(range(window + 1), key=lambda k: (hw[k], k))
        lo_idx = min(range(window + 1), key=lambda k: (lw[k], -k))
        up = 100.0 * hi_idx / window
        dn = 100.0 * lo_idx / window
        out.append(up - dn)
    return out


def aroon_trits(highs, lows, window: int = 5, lo: float = -50.0, hi: float = 50.0) -> list[int]:
    """+1 when oscillator > hi (uptrend), -1 when < lo (downtrend), else 0."""
    if lo >= hi:
        raise ValueError("need lo < hi")
    return [1 if v > hi else (-1 if v < lo else 0) for v in aroon_osc(highs, lows, window)]


def aroon_commit(highs, lows, text: str, prev: str = GENESIS, window: int = 5, lo: float = -50.0, hi: float = 50.0) -> dict:
    t = aroon_trits(highs, lows, window, lo, hi)
    pk = pack(t)
    return {"prev": prev, "trits": t, "text": text, "pack": pk.hex(), "commit": side_commit(prev, pk, text)}


def port_commits(trits, text: str, prevs=None) -> dict:
    """One side_commit per port; text is tagged with the port name."""
    prevs = prevs or {}
    pk = pack(trits)
    return {p: side_commit(prevs.get(p, GENESIS), pk, f"{p}:{text}") for p in PORTS}


def rate_aroon(trits, s0: float = 0.0) -> float:
    """Same accumulator shape as trit_signal_chain.rate_signal: s <- (1 - RATE) * s + RATE * t."""
    s = s0
    for t in trits:
        s = (1.0 - RATE) * s + RATE * t
    return s


def _pack_local(trits) -> bytes:
    """Independent engine: 4-byte big-endian count + 2 bits per trit (t + 1)."""
    n = len(trits)
    bits = 0
    for t in trits:
        bits = (bits << 2) | (t + 1)
    return n.to_bytes(4, "big") + bits.to_bytes((2 * n + 7) // 8 or 1, "big")


def _side_commit_local(prev: str, pk: bytes, text: str) -> str:
    return hashlib.sha256(prev.encode() + pk + text.encode()).hexdigest()[:16]


def engines_agree(trits, prev: str = GENESIS, text: str = "stocks") -> bool:
    a, b = pack(trits), _pack_local(trits)
    return a == b and unpack(a) == list(trits) and side_commit(prev, a, text) == _side_commit_local(prev, b, text)


if __name__ == "__main__":
    flat = [100.0] * 6  # ties: high=most recent, low=most recent -> 0
    assert aroon_osc(flat, flat, 5) == [0.0] and aroon_trits(flat, flat, 5) == [0]
    up_h = [1, 2, 3, 4, 5, 6]
    up_l = [0, 1, 2, 3, 4, 5]
    assert aroon_osc(up_h, up_l, 5) == [100.0] and aroon_trits(up_h, up_l, 5) == [1]
    dn_h = [6, 5, 4, 3, 2, 1]
    dn_l = [5, 4, 3, 2, 1, 0]
    assert aroon_osc(dn_h, dn_l, 5) == [-100.0] and aroon_trits(dn_h, dn_l, 5) == [-1]
    mid_h = [1, 5, 3, 3, 3, 3]
    mid_l = [0, 4, 2, 2, 2, 2]
    assert aroon_trits(mid_h, mid_l, 5) == [0]
    assert aroon_osc([], [], 5) == [] and aroon_osc([1.0], [1.0], 2) == []
    hs = [1, 2, 3, 4, 5, 6, 5, 4, 3, 2, 1, 2]
    ls = [h - 1 for h in hs]
    t = aroon_trits(hs, ls, 5)
    d = aroon_commit(hs, ls, "AAA")
    assert len(t) == 7 and set(t) <= {-1, 0, 1}
    assert len(d["commit"]) == 16 and d["commit"] == side_commit(GENESIS, pack(t), "AAA")
    pc = port_commits(t, "AAA")
    assert tuple(pc) == PORTS and len(set(pc.values())) == 5
    assert engines_agree(t) and engines_agree([]) and engines_agree([-1, -1, 0, 1, 1, 0, -1])
    assert abs(rate_aroon([1]) - 0.05) < 1e-12
    assert RATE == 0.05 and not (MINT or SOCKET or LAYER_ONE or FETCH or UE5_LAUNCH)
    print({"trits": t, "pack": d["pack"], "commit": d["commit"], "agree": True, "ok": True})
