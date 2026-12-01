"""Stochastic %K band trits next to trit_side_commit.py: close-only %K over a rolling window -> balanced trits -> pack -> side_commit. Pure math.

%K = 100 * (close - min(window)) / (max(window) - min(window)) over the last `window` closes (50.0 if the range is flat).
%K > hi -> +1 (upper band), %K < lo -> -1 (lower band), otherwise 0.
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


def stoch_k(prices, window: int = 5) -> list[float]:
    """Close-only stochastic %K per index i >= window-1; 50.0 when the window range is flat."""
    p = list(prices)
    if window < 1 or len(p) < window:
        return []
    out = []
    for i in range(window - 1, len(p)):
        w = p[i - window + 1 : i + 1]
        lo, hi = min(w), max(w)
        out.append(50.0 if hi == lo else 100.0 * (p[i] - lo) / (hi - lo))
    return out


def stoch_trits(prices, window: int = 5, hi: float = 80.0, lo: float = 20.0) -> list[int]:
    return [1 if k > hi else (-1 if k < lo else 0) for k in stoch_k(prices, window)]


def stoch_commit(prices, text: str, window: int = 5, prev: str = GENESIS) -> dict:
    t = stoch_trits(prices, window)
    pk = pack(t)
    return {"trits": t, "pack": pk.hex(), "commit": side_commit(prev, pk, text)}


def port_commits(trits, text: str) -> dict:
    """One chain per port over the same trits; each port's text is suffixed with its name."""
    pk = pack(trits)
    return {p: side_commit(GENESIS, pk, f"{text}:{p}") for p in PORTS}


def rate_stoch(values) -> float:
    return RATE


def _pack_local(trits) -> bytes:
    bits = 0
    for t in trits:
        bits = (bits << 2) | (t + 1)
    n = len(trits)
    return n.to_bytes(4, "big") + bits.to_bytes((2 * n + 7) // 8 or 1, "big")


def _side_commit_local(prev: str, pk: bytes, text: str) -> str:
    return hashlib.sha256(prev.encode() + pk + text.encode()).hexdigest()[:16]


def engines_agree(trits, prev: str = GENESIS, text: str = "stoch") -> bool:
    a, b = pack(trits), _pack_local(trits)
    return a == b and unpack(a) == list(trits) and side_commit(prev, a, text) == _side_commit_local(prev, b, text)


if __name__ == "__main__":
    assert stoch_k([1.0]) == [] and stoch_k([], 5) == []
    assert stoch_k([100.0] * 5) == [50.0]
    up = [100.0, 101, 102, 103, 104, 105]
    assert stoch_k(up)[-1] == 100.0 and stoch_trits(up)[-1] == 1
    down = [105.0, 104, 103, 102, 101, 100]
    assert stoch_k(down)[-1] == 0.0 and stoch_trits(down)[-1] == -1
    t = stoch_trits(up)
    d = stoch_commit(up, "AAA")
    assert len(d["commit"]) == 16 and d["commit"] == side_commit(GENESIS, pack(t), "AAA")
    pc = port_commits(t, "AAA")
    assert tuple(pc) == PORTS and len(set(pc.values())) == 5
    assert engines_agree(t) and engines_agree([]) and engines_agree([-1, -1, 0, 1, 1, 0, -1])
    assert abs(rate_stoch([1]) - 0.05) < 1e-12
    assert RATE == 0.05 and not (MINT or SOCKET or LAYER_ONE or FETCH or UE5_LAUNCH)
    print({"trits": t, "pack": d["pack"], "commit": d["commit"], "agree": True, "ok": True})
