"""Moving-average envelope trits per port with a side_commit chain. Pure math.

Per window: close above SMA*(1+band) -> +1, below SMA*(1-band) -> -1, else 0.
Ports: Home, OSai, FieldCore, Flagstaff, JuniorLLM. Rate 0.05; mint/socket/layer_one false.
"""
from __future__ import annotations

import hashlib

RATE = 0.05
MINT = False
SOCKET = False
LAYER_ONE = False
HOST = "127.0.0.1"
PORTS = ("Home", "OSai", "FieldCore", "Flagstaff", "JuniorLLM")


def envelope_trits(prices, window: int = 5, band: float = 0.01) -> list[int]:
    if window < 1:
        raise ValueError("window must be >= 1")
    out = []
    for i in range(window - 1, len(prices)):
        sma = sum(prices[i - window + 1 : i + 1]) / window
        p = prices[i]
        out.append(1 if p > sma * (1 + band) else (-1 if p < sma * (1 - band) else 0))
    return out


def pack(trits) -> bytes:
    """Balanced trits packed 2 bits each, prefixed with 4-byte count."""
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


def port_chain(series_by_port: dict, window: int = 5, band: float = 0.01, prev: str = "0" * 16) -> dict:
    out = {}
    for port in PORTS:
        if port in series_by_port:
            pk = pack(envelope_trits(series_by_port[port], window, band))
            prev = side_commit(prev, pk, port)
            out[port] = prev
    return out


def rate_step(x: float) -> float:
    return x * RATE


if __name__ == "__main__":
    t = envelope_trits([100, 100, 100, 100, 103, 100, 96], window=5, band=0.01)
    assert t == [1, 0, -1], t
    ch = port_chain({p: [100, 100, 100, 100, 103, 100, 96] for p in PORTS})
    assert list(ch) == list(PORTS) and all(len(v) == 16 for v in ch.values())
    assert not (MINT or SOCKET or LAYER_ONE) and HOST == "127.0.0.1" and abs(rate_step(1.0) - 0.05) < 1e-12
    print({"trits": t, "chain": ch, "ok": True})
