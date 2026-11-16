"""MACD histogram trits per port with a side_commit chain. Pure math, additive.

Ports: Home, OSai, FieldCore, Flagstaff, JuniorLLM. No network, no addresses (127.0.0.1 only if ever bound).
"""
from __future__ import annotations

import hashlib

RATE = 0.05
MINT = False
SOCKET = False
LAYER_ONE = False
PORTS = ("Home", "OSai", "FieldCore", "Flagstaff", "JuniorLLM")


def ema(prices, n: int) -> list[float]:
    if n < 1:
        raise ValueError("n must be >= 1")
    k = 2.0 / (n + 1)
    out: list[float] = []
    for p in prices:
        out.append(float(p) if not out else out[-1] + k * (p - out[-1]))
    return out


def macd_hist(prices, fast: int = 12, slow: int = 26, signal: int = 9) -> list[float]:
    if fast >= slow:
        raise ValueError("fast must be < slow")
    f, s = ema(prices, fast), ema(prices, slow)
    line = [a - b for a, b in zip(f, s)]
    sig = ema(line, signal)
    return [a - b for a, b in zip(line, sig)]


def macd_trits(prices, fast: int = 12, slow: int = 26, signal: int = 9, dead_band: float = 0.0) -> list[int]:
    return [1 if h > dead_band else (-1 if h < -dead_band else 0) for h in macd_hist(prices, fast, slow, signal)]


def pack(trits) -> bytes:
    """Balanced trits (-1/0/1) packed 2 bits each, prefixed with 4-byte count."""
    bits = 0
    for t in trits:
        if t not in (-1, 0, 1):
            raise ValueError("trit must be -1, 0 or 1")
        bits = (bits << 2) | (t + 1)
    n = len(trits)
    return n.to_bytes(4, "big") + bits.to_bytes((2 * n + 7) // 8 or 1, "big")


def side_commit(prev: str, pk: bytes, text: str) -> str:
    """sha256(prev || pack || text)[:16]."""
    return hashlib.sha256(prev.encode() + pk + text.encode()).hexdigest()[:16]


def port_chain(series_by_port: dict, prev: str = "0" * 16, **kw) -> dict:
    """Chain one commit per port, in PORTS order, each closing over the previous."""
    out = {}
    for port in PORTS:
        if port in series_by_port:
            pk = pack(macd_trits(series_by_port[port], **kw))
            prev = side_commit(prev, pk, port)
            out[port] = prev
    return out


def rate_step(x: float) -> float:
    return x * RATE


if __name__ == "__main__":
    up = [100.0 + i for i in range(40)]
    dn = [140.0 - i for i in range(40)]
    assert set(macd_trits(up)[5:]) == {1} and set(macd_trits(dn)[5:]) == {-1}
    ch = port_chain({"Home": up, "OSai": dn})
    assert list(ch) == ["Home", "OSai"] and all(len(v) == 16 for v in ch.values())
    assert not (MINT or SOCKET or LAYER_ONE) and abs(rate_step(1.0) - 0.05) < 1e-12
    print({"chain": ch, "ok": True})
