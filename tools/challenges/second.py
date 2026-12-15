"""Rebuild a blind finite-alphabet continuation challenge with Python 3.9+.

Run in a fresh directory to reproduce the second set of archived inputs.
The generator is now public. New runs are regression tests.
"""

import hashlib
import itertools
import json
import math
from pathlib import Path


PREFIX = 96
HORIZON = 32
SIZE = PREFIX + HORIZON


def growing_runs():
    """Positive control. Successive runs grow one place at a time."""
    for length in itertools.count(1):
        yield from itertools.repeat((length - 1) % 3, length)


def pulse_mix():
    """Positive control. Add two rectangular pulse trains with coprime periods."""
    for t in itertools.count():
        yield int((t + 2) % 11 < 5) + int((t + 8) % 13 < 6)


def diagonal_steps():
    """Vertical grid crossings above the obligatory one per horizontal step."""
    start = 20
    previous = math.isqrt(2 * start * start)
    for x in itertools.count(start + 1):
        height = math.isqrt(2 * x * x)
        yield height - previous - 1
        previous = height


def coastal_headings():
    """Traverse a recursively indented segment in units of sixty degrees."""
    headings = [0]
    while len(headings) < SIZE:
        headings = [(h + d) % 6 for h in headings for d in (0, 1, -1, 0)]
    yield from headings


def diagonal_paths():
    """Count square-grid walks with east, north and northeast steps, modulo 5."""
    previous = [1] * SIZE
    yield 1
    for y in range(1, SIZE):
        row = [1]
        for x in range(1, SIZE):
            row.append((row[-1] + previous[x] + previous[x - 1]) % 5)
        yield row[y]
        previous = row


def tile_strip():
    """Read the left end of a three-tile strip under unequal inflation."""
    rules = ((0, 1, 2), (2, 0), (0, 1, 1, 0))
    tiles = [0]
    while len(tiles) < SIZE:
        tiles = [child for tile in tiles for child in rules[tile]]
    yield from tiles


def prime_layers():
    """Count prime factors with multiplicity modulo three."""
    for n in itertools.count(1):
        factors = 0
        divisor = 2
        while divisor * divisor <= n:
            while n % divisor == 0:
                n //= divisor
                factors += 1
            divisor += 1
        yield (factors + int(n > 1)) % 3


def path_colors():
    """Concatenate proper colorings of paths, ordered by length then lexically."""
    for length in itertools.count(1):
        for word in itertools.product(range(3), repeat=length):
            if all(a != b for a, b in zip(word, word[1:])):
                yield from word


def turning_walk():
    """Record departures. A local arrow turns clockwise after each use.

    Initially each arrow points toward the origin along the coordinate
    of larger absolute value. Ties use the vertical axis, except at the
    origin where the first departure is east.
    """
    offsets = ((1, 0), (0, 1), (-1, 0), (0, -1))
    arrows = {(0, 0): 0}
    x = y = 0
    while True:
        if (x, y) not in arrows:
            if abs(x) > abs(y):
                arrows[x, y] = 2 if x > 0 else 0
            else:
                arrows[x, y] = 3 if y > 0 else 1
        direction = arrows[x, y]
        yield direction
        arrows[x, y] = (direction + 1) % 4
        dx, dy = offsets[direction]
        x += dx
        y += dy


def self_describing_runs():
    """Cycle through 1, 2, 3 using the output itself as the run-length list."""
    word = [1, 2, 2]
    run = 2
    while len(word) < SIZE:
        word.extend([1 + run % 3] * word[run])
        run += 1
    yield from word


def factorial_units():
    """Least significant nonzero digit of each factorial in base five."""
    unit = 1
    for n in itertools.count(1):
        while n % 5 == 0:
            n //= 5
        unit = (unit * n) % 5
        yield unit


def spiral_stripes():
    """Read a striped lattice along an outward square spiral."""
    x = y = 0
    yield 0
    for leg, (dx, dy) in enumerate(itertools.cycle(((1, 0), (0, 1), (-1, 0), (0, -1)))):
        for _ in range(1 + leg // 2):
            x += dx
            y += dy
            yield (x + 2 * y) % 5


def binary_partitions():
    """Count representations by powers of two used at most twice, modulo 3."""
    ways = [1] + [0] * (SIZE - 1)
    power = 1
    while power < SIZE:
        for total in range(SIZE - 1, power - 1, -1):
            ways[total] += ways[total - power]
            if total >= 2 * power:
                ways[total] += ways[total - 2 * power]
            ways[total] %= 3
        power *= 2
    yield from ways


def triangle_rows():
    """Concatenate binomial coefficients one complete row at a time, modulo 3."""
    for row in itertools.count():
        for col in range(row + 1):
            yield math.comb(row, col) % 3


def noise(bits):
    """Negative controls. Disjoint deterministic streams of uniform bit groups."""
    for block in itertools.count():
        seed = 'second/noise/{}/{}'.format(bits, block).encode('ascii')
        for byte in hashlib.sha256(seed).digest():
            for shift in range(0, 8, bits):
                yield (byte >> shift) & ((1 << bits) - 1)


def generate():
    sources = (
        growing_runs(), pulse_mix(), diagonal_steps(), coastal_headings(),
        diagonal_paths(), tile_strip(), prime_layers(), path_colors(),
        turning_walk(), self_describing_runs(), factorial_units(), spiral_stripes(),
        binary_partitions(), triangle_rows(), noise(1), noise(2),
    )
    prefixes = {}
    answers = {}
    for i, source in enumerate(sources):
        name = hashlib.sha256(('second/item/%d' % i).encode('ascii')).hexdigest()[:12]
        assert name not in prefixes
        values = list(itertools.islice(source, SIZE))
        assert len(values) == SIZE
        assert all(type(v) is int and 0 <= v <= 9999 for v in values)
        assert 2 <= len(set(values)) <= 6
        prefix = values[:PREFIX]
        assert set(prefix) == set(values)
        assert all(prefix[k:] != prefix[:-k] for k in range(1, PREFIX // 2 + 1))
        assert prefix not in prefixes.values()
        prefixes[name] = prefix
        answers[name] = values[PREFIX:]
    return prefixes, answers


def write_json(filename, obj):
    payload = (json.dumps(obj, sort_keys=True, separators=(',', ':')) + '\n').encode('ascii')
    with Path(filename).open("xb") as f:
        f.write(payload)
    return hashlib.sha256(payload).hexdigest()


if __name__ == '__main__':
    prefixes, answers = generate()
    print(len(prefixes))
    print('keys', write_json('second_keys.json', answers))
    print('prefix', write_json('second_prefix.json', prefixes))
