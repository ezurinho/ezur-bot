"""Ed25519 sign and verify with no extra packages.

Small pure Python version of RFC 8032. The app uses it to check the release
signature before an update is installed. The release tool uses it to sign
SHA256SUMS.txt. It is slow on purpose: one check per update is fine.
"""

from __future__ import annotations

import hashlib

P = 2**255 - 19
L = 2**252 + 27742317777372353535851937790883648493
D = (-121665 * pow(121666, P - 2, P)) % P
SQRT_M1 = pow(2, (P - 1) // 4, P)


def _sha512(data: bytes) -> bytes:
    return hashlib.sha512(data).digest()


def _inv(value: int) -> int:
    return pow(value, P - 2, P)


def _xrecover(y: int) -> int:
    xx = (y * y - 1) * _inv(D * y * y + 1)
    x = pow(xx, (P + 3) // 8, P)
    if (x * x - xx) % P != 0:
        x = (x * SQRT_M1) % P
    if x % 2 != 0:
        x = P - x
    return x


_BY = (4 * _inv(5)) % P
_BX = _xrecover(_BY)
_BASE = (_BX % P, _BY % P, 1, (_BX * _BY) % P)
_ZERO = (0, 1, 1, 0)


def _add(first: tuple[int, int, int, int], second: tuple[int, int, int, int]) -> tuple[int, int, int, int]:
    x1, y1, z1, t1 = first
    x2, y2, z2, t2 = second
    a = ((y1 - x1) * (y2 - x2)) % P
    b = ((y1 + x1) * (y2 + x2)) % P
    c = (t1 * 2 * D * t2) % P
    d = (z1 * 2 * z2) % P
    e = (b - a) % P
    f = (d - c) % P
    g = (d + c) % P
    h = (b + a) % P
    return ((e * f) % P, (g * h) % P, (f * g) % P, (e * h) % P)


def _mul(scalar: int, point: tuple[int, int, int, int]) -> tuple[int, int, int, int]:
    result = _ZERO
    while scalar > 0:
        if scalar & 1:
            result = _add(result, point)
        point = _add(point, point)
        scalar >>= 1
    return result


def _encode_point(point: tuple[int, int, int, int]) -> bytes:
    x, y, z, _ = point
    zi = _inv(z)
    x = (x * zi) % P
    y = (y * zi) % P
    bits = y | ((x & 1) << 255)
    return bits.to_bytes(32, "little")


def _decode_point(data: bytes) -> tuple[int, int, int, int]:
    if len(data) != 32:
        raise ValueError("bad point length")
    bits = int.from_bytes(data, "little")
    y = bits & ((1 << 255) - 1)
    sign = (bits >> 255) & 1
    if y >= P:
        raise ValueError("bad point")
    x = _xrecover(y)
    if (x & 1) != sign:
        x = P - x
    if (y * y - x * x - 1 - D * x * x * y * y) % P != 0:
        raise ValueError("point is not on the curve")
    return (x, y, 1, (x * y) % P)


def _clamp(digest: bytes) -> int:
    value = int.from_bytes(digest[:32], "little")
    value &= (1 << 254) - 8
    value |= 1 << 254
    return value


def public_key(seed: bytes) -> bytes:
    """The 32-byte public key for a 32-byte private seed."""
    if len(seed) != 32:
        raise ValueError("seed must be 32 bytes")
    digest = _sha512(seed)
    return _encode_point(_mul(_clamp(digest), _BASE))


def sign(seed: bytes, message: bytes) -> bytes:
    """The 64-byte Ed25519 signature of `message` with a 32-byte seed."""
    if len(seed) != 32:
        raise ValueError("seed must be 32 bytes")
    digest = _sha512(seed)
    scalar = _clamp(digest)
    prefix = digest[32:]
    pub = _encode_point(_mul(scalar, _BASE))
    r = int.from_bytes(_sha512(prefix + message), "little") % L
    big_r = _encode_point(_mul(r, _BASE))
    k = int.from_bytes(_sha512(big_r + pub + message), "little") % L
    s = (r + k * scalar) % L
    return big_r + s.to_bytes(32, "little")


def verify(public: bytes, message: bytes, signature: bytes) -> bool:
    """True only when `signature` is a valid Ed25519 signature by `public`."""
    try:
        if len(public) != 32 or len(signature) != 64:
            return False
        point_a = _decode_point(public)
        point_r = _decode_point(signature[:32])
        s = int.from_bytes(signature[32:], "little")
        if s >= L:
            return False
        k = int.from_bytes(_sha512(signature[:32] + public + message), "little") % L
        left = _mul(s, _BASE)
        right = _add(point_r, _mul(k, point_a))
        return _encode_point(left) == _encode_point(right)
    except (ValueError, ZeroDivisionError):
        return False
