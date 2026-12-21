"""mulberry32, bit-for-bit identical to the JS version in the MVP so the same seed gives the same sample data."""


def _i32(x: int) -> int:
    x &= 0xFFFFFFFF
    return x - 0x100000000 if x & 0x80000000 else x


def _imul(a: int, b: int) -> int:
    return _i32((a & 0xFFFFFFFF) * (b & 0xFFFFFFFF))


class Rng:
    def __init__(self, seed: int):
        self.seed = _i32(seed)

    def __call__(self) -> float:
        self.seed = _i32(self.seed + 0x6D2B79F5)
        s = self.seed
        t = _imul(s ^ ((s & 0xFFFFFFFF) >> 15), 1 | s)
        t = _i32(_i32(t + _imul(t ^ ((t & 0xFFFFFFFF) >> 7), 61 | t)) ^ t)
        return ((t ^ ((t & 0xFFFFFFFF) >> 14)) & 0xFFFFFFFF) / 4294967296
