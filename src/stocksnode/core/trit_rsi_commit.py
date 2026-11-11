"""RSI-band trits next to trit_side_commit.py: Wilder RSI of closes -> balanced trits -> pack -> side_commit. Pure math.

RSI uses Wilder smoothing over `window` price changes. RSI > hi -> +1 (overbought side), RSI < lo -> -1 (oversold side), otherwise 0.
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


def rsi(prices, window: int = 5) -> list[float]:
    """Wilder RSI per index i >= window (needs window changes); 100.0 if no losses, 50.0 if flat."""
    p = list(prices)
    if window < 1 or len(p) < window + 1:
        return []
    ch = [b - a for a, b in zip(p, p[1:])]
    ag = sum(max(c, 0.0) for c in ch[:window]) / window
    al = sum(max(-c, 0.0) for c in ch[:window]) / window

    def val(g, l):
        if g == 0 and l == 0:
            return 50.0
        if l == 0:
            return 100.0
        return 100.0 - 100.0 / (1.0 + g / l)

    out = [val(ag, al)]
    for c in ch[window:]:
        ag = (ag * (window - 1) + max(c, 0.0)) / window
        al = (al * (window - 1) + max(-c, 0.0)) / window
        out.append(val(ag, al))
    return out


def rsi_trits(prices, window: int = 5, hi: float = 70.0, lo: float = 30.0) -> list[int]:
    return [1 if r > hi else (-1 if r < lo else 0) for r in rsi(prices, window)]


def rsi_commit(prices, text: str, window: int = 5, prev: str = GENESIS) -> dict:
    t = rsi_trits(prices, window)
    pk = pack(t)
    return {"trits": t, "pack": pk.hex(), "commit": side_commit(prev, pk, text)}


def port_commits(trits, text: str) -> dict:
    """One chain per port over the same trits; each port's text is suffixed with its name."""
    pk = pack(trits)
    return {p: side_commit(GENESIS, pk, f"{text}:{p}") for p in PORTS}


def rate_rsi(values) -> float:
    return RATE


def _pack_local(trits) -> bytes:
    bits = 0
    for t in trits:
        bits = (bits << 2) | (t + 1)
    n = len(trits)
    return n.to_bytes(4, "big") + bits.to_bytes((2 * n + 7) // 8 or 1, "big")


def _side_commit_local(prev: str, pk: bytes, text: str) -> str:
    return hashlib.sha256(prev.encode() + pk + text.encode()).hexdigest()[:16]


def engines_agree(trits, prev: str = GENESIS, text: str = "rsi") -> bool:
    a, b = pack(trits), _pack_local(trits)
    return a == b and unpack(a) == list(trits) and side_commit(prev, a, text) == _side_commit_local(prev, b, text)


if __name__ == "__main__":
    assert rsi([1.0]) == [] and rsi([], 5) == []
    assert rsi([100.0] * 6) == [50.0]
    up = [100.0, 101, 102, 103, 104, 105, 106]
    assert rsi(up)[-1] == 100.0 and rsi_trits(up)[-1] == 1
    down = [106.0, 105, 104, 103, 102, 101, 100]
    assert rsi(down)[-1] == 0.0 and rsi_trits(down)[-1] == -1
    t = rsi_trits(up)
    d = rsi_commit(up, "AAA")
    assert len(d["commit"]) == 16 and d["commit"] == side_commit(GENESIS, pack(t), "AAA")
    pc = port_commits(t, "AAA")
    assert tuple(pc) == PORTS and len(set(pc.values())) == 5
    assert engines_agree(t) and engines_agree([]) and engines_agree([-1, -1, 0, 1, 1, 0, -1])
    assert abs(rate_rsi([1]) - 0.05) < 1e-12
    assert RATE == 0.05 and not (MINT or SOCKET or LAYER_ONE or FETCH or UE5_LAUNCH)
    print({"trits": t, "pack": d["pack"], "commit": d["commit"], "agree": True, "ok": True})
