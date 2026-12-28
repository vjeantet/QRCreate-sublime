"""Encodeur QR Code (ISO/IEC 18004) et sortie PNG, bibliothèque standard seule.

Mode octet uniquement. Correction d'erreur M, ou L si le texte ne tient pas en M.
Indépendant du module `sublime`. Compatible Python 3.8.
"""

import struct
import zlib

QUIET_ZONE = 4  # modules, minimum imposé par la norme

# niveau : (bits de format, octets de correction par bloc, nombre de blocs), par version
_LEVELS = {
    "M": (0, (
        10, 16, 26, 18, 24, 16, 18, 22, 22, 26, 30, 22, 22, 24, 24, 28, 28, 26, 26, 26,
        26, 28, 28, 28, 28, 28, 28, 28, 28, 28, 28, 28, 28, 28, 28, 28, 28, 28, 28, 28,
    ), (
        1, 1, 1, 2, 2, 4, 4, 4, 5, 5, 5, 8, 9, 9, 10, 10, 11, 13, 14, 16,
        17, 17, 18, 20, 21, 23, 25, 26, 28, 29, 31, 33, 35, 37, 38, 40, 43, 45, 47, 49,
    )),
    "L": (1, (
        7, 10, 15, 20, 26, 18, 20, 24, 30, 18, 20, 24, 26, 30, 22, 24, 28, 30, 28, 28,
        28, 28, 30, 30, 26, 28, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30,
    ), (
        1, 1, 1, 1, 1, 2, 2, 2, 2, 4, 4, 4, 4, 4, 6, 6, 6, 6, 7, 8,
        8, 9, 9, 10, 12, 12, 12, 13, 14, 15, 16, 17, 18, 19, 19, 20, 21, 22, 24, 25,
    )),
}

_MASKS = (
    lambda x, y: (x + y) % 2 == 0,
    lambda x, y: y % 2 == 0,
    lambda x, y: x % 3 == 0,
    lambda x, y: (x + y) % 3 == 0,
    lambda x, y: (x // 3 + y // 2) % 2 == 0,
    lambda x, y: x * y % 2 + x * y % 3 == 0,
    lambda x, y: (x * y % 2 + x * y % 3) % 2 == 0,
    lambda x, y: ((x + y) % 2 + x * y % 3) % 2 == 0,
)


def encode(text):
    """Matrice du QR code de `text` : liste de lignes de 0/1 (1 = module noir)."""
    data = text.encode("utf-8")
    # Sans déclaration ECI, certains lecteurs devinent un autre jeu de caractères.
    eci = any(byte > 127 for byte in data)
    for level in ("M", "L"):
        for version in range(1, 41):
            if len(data) <= capacity(version, level, eci):
                codewords = _codewords(data, version, level, eci)
                return min(
                    (_matrix(codewords, version, level, mask) for mask in range(8)),
                    key=_penalty,
                )
    raise ValueError("texte trop long pour un QR code : {} octets, maximum {}".format(
        len(data), capacity(40, "L", eci)))


def capacity(version, level, eci=False):
    """Nombre maximal d'octets de texte."""
    header = 4 + _length_bits(version) + (12 if eci else 0)
    return (_data_size(version, level) * 8 - header) // 8


# --- Données et correction d'erreur ------------------------------------------

def _length_bits(version):
    return 8 if version <= 9 else 16


def _raw_size(version):
    """Nombre d'octets du symbole, correction comprise."""
    modules = (16 * version + 128) * version + 64
    if version >= 2:
        n = version // 7 + 2
        modules -= (25 * n - 10) * n - 55
        if version >= 7:
            modules -= 36
    return modules // 8


def _data_size(version, level):
    _, ecc, blocks = _LEVELS[level]
    return _raw_size(version) - ecc[version - 1] * blocks[version - 1]


def _codewords(data, version, level, eci):
    bits = "0111" + "00011010" if eci else ""  # ECI 26 = UTF-8
    bits += "0100" + format(len(data), "0{}b".format(_length_bits(version)))
    bits += "".join(format(byte, "08b") for byte in data)
    size = _data_size(version, level)
    bits += "0" * min(4, size * 8 - len(bits))
    bits += "0" * (-len(bits) % 8)
    payload = [int(bits[i:i + 8], 2) for i in range(0, len(bits), 8)]
    payload += [(0xEC, 0x11)[i % 2] for i in range(size - len(payload))]

    # Les derniers blocs portent un octet de données de plus que les premiers.
    ecc_size = _LEVELS[level][1][version - 1]
    count = _LEVELS[level][2][version - 1]
    short, longer = divmod(size, count)
    generator = _generator(ecc_size)
    blocks, start = [], 0
    for i in range(count):
        end = start + short + (1 if i >= count - longer else 0)
        blocks.append(payload[start:end])
        start = end
    eccs = [_remainder(block, generator) for block in blocks]

    out = [block[i] for i in range(short + 1) for block in blocks if i < len(block)]
    out += [ecc[i] for i in range(ecc_size) for ecc in eccs]
    return out


def _gf_mul(a, b):
    result = 0
    while b:
        if b & 1:
            result ^= a
        a = a << 1 ^ (0x11D if a & 0x80 else 0)
        b >>= 1
    return result


def _generator(degree):
    """Coefficients du polynôme générateur de Reed-Solomon, sans le terme dominant."""
    poly, root = [0] * (degree - 1) + [1], 1
    for _ in range(degree):
        poly = [_gf_mul(c, root) ^ (poly[i + 1] if i + 1 < degree else 0)
                for i, c in enumerate(poly)]
        root = _gf_mul(root, 2)
    return poly


def _remainder(data, generator):
    result = [0] * len(generator)
    for byte in data:
        factor = byte ^ result[0]
        result = [r ^ _gf_mul(g, factor) for r, g in zip(result[1:] + [0], generator)]
    return result


# --- Matrice ------------------------------------------------------------------

def _alignment_positions(version):
    if version == 1:
        return []
    count = version // 7 + 2
    step = (version * 8 + count * 3 + 5) // (count * 4 - 4) * 2
    last = version * 4 + 10
    return [6] + [last - i * step for i in reversed(range(count - 1))]


def _bch(value, poly, length):
    """`value` suivi de ses `length` bits de contrôle."""
    rest = value
    for _ in range(length):
        rest = rest << 1 ^ (rest >> length - 1) * poly
    return value << length | rest


def _matrix(codewords, version, level, mask):
    size = version * 4 + 17
    grid = [[None] * size for _ in range(size)]  # None = réservé aux données

    for i in range(size):  # lignes de synchronisation
        grid[6][i] = grid[i][6] = 1 - i % 2

    for cx, cy in ((3, 3), (size - 4, 3), (3, size - 4)):  # repères et séparateurs
        for y in range(max(0, cy - 4), min(size, cy + 5)):
            for x in range(max(0, cx - 4), min(size, cx + 5)):
                grid[y][x] = int(max(abs(x - cx), abs(y - cy)) not in (2, 4))

    centers = _alignment_positions(version)
    for cy in centers:
        for cx in centers:
            if (cx, cy) in ((6, 6), (6, size - 7), (size - 7, 6)):
                continue  # sous un repère
            for y in range(cy - 2, cy + 3):
                for x in range(cx - 2, cx + 3):
                    grid[y][x] = int(max(abs(x - cx), abs(y - cy)) != 1)

    fmt = _bch(_LEVELS[level][0] << 3 | mask, 0x537, 10) ^ 0x5412
    first = [(8, 0), (8, 1), (8, 2), (8, 3), (8, 4), (8, 5), (8, 7), (8, 8), (7, 8),
             (5, 8), (4, 8), (3, 8), (2, 8), (1, 8), (0, 8)]
    second = ([(size - 1 - i, 8) for i in range(8)]
              + [(8, size - 7 + i) for i in range(7)])
    for i in range(15):
        for x, y in (first[i], second[i]):
            grid[y][x] = fmt >> i & 1
    grid[size - 8][8] = 1

    if version >= 7:
        info = _bch(version, 0x1F25, 12)
        for i in range(18):
            a, b = size - 11 + i % 3, i // 3
            grid[a][b] = grid[b][a] = info >> i & 1

    bits = [byte >> i & 1 for byte in codewords for i in range(7, -1, -1)]
    masked, position, upward = _MASKS[mask], 0, True
    for right in list(range(size - 1, 6, -2)) + [5, 3, 1]:  # saute la colonne 6
        for y in (range(size - 1, -1, -1) if upward else range(size)):
            for x in (right, right - 1):
                if grid[y][x] is None:
                    bit = bits[position] if position < len(bits) else 0
                    grid[y][x] = bit ^ masked(x, y)
                    position += 1
        upward = not upward
    return grid


def _penalty(grid):
    """Score de lisibilité de la norme, le plus bas est le meilleur."""
    size = len(grid)
    rows = ["".join(map(str, row)) for row in grid]
    score = 0
    for line in rows + ["".join(column) for column in zip(*rows)]:
        for run in line.replace("01", "0 1").replace("10", "1 0").split():
            if len(run) >= 5:
                score += len(run) - 2
        for pattern in ("10111010000", "00001011101"):
            start = line.find(pattern)
            while start >= 0:
                score += 40
                start = line.find(pattern, start + 1)
    for above, below in zip(grid, grid[1:]):
        for x in range(size - 1):
            if above[x] == above[x + 1] == below[x] == below[x + 1]:
                score += 3
    dark = sum(map(sum, grid))
    return score + abs(dark * 20 - size * size * 10) // (size * size) * 10


# --- PNG ----------------------------------------------------------------------

def to_png(matrix, scale):
    """PNG noir sur blanc, `scale` pixels par module, marge comprise."""
    side = (len(matrix) + 2 * QUIET_ZONE) * scale
    blank = [0] * len(matrix)
    margin = [blank] * QUIET_ZONE
    raw = bytearray()
    for row in margin + matrix + margin:
        cells = [0] * QUIET_ZONE + row + [0] * QUIET_ZONE
        line = "".join(("0" if cell else "1") * scale for cell in cells)
        line += "0" * (-side % 8)
        raw += (b"\0" + int(line, 2).to_bytes(len(line) // 8, "big")) * scale
    return (b"\x89PNG\r\n\x1a\n"
            + _chunk(b"IHDR", struct.pack(">IIBBBBB", side, side, 1, 0, 0, 0, 0))
            + _chunk(b"IDAT", zlib.compress(bytes(raw)))
            + _chunk(b"IEND", b""))


def _chunk(tag, data):
    return (struct.pack(">I", len(data)) + tag + data
            + struct.pack(">I", zlib.crc32(tag + data)))
