"""Build a fixed sequence challenge using only the Python standard library.

Run in a fresh directory to reproduce the first set of archived inputs.
The generator is now public. New runs are regression tests.
"""

from hashlib import sha256
from itertools import count, permutations
import json
from math import comb, isqrt
from pathlib import Path


PREFIX = 96
HORIZON = 32
SIZE = PREFIX + HORIZON


def expand(rules):
    """Read the infinite word reached by repeatedly replacing each letter."""
    word = [0]
    while len(word) < SIZE:
        word = [next_letter for letter in word for next_letter in rules[letter]]
    return word[:SIZE]


def adjacent_pairs():
    """Report the parity of overlapping pairs of ones in binary."""
    return [bin(n & (n >> 1)).count("1") % 2 for n in range(SIZE)]


def hanoi():
    """Color the disks cyclically by size and report the disk moved each turn."""
    colors = []
    for turn in range(1, SIZE + 1):
        smallest_bit = turn & -turn
        disk = smallest_bit.bit_length() - 1
        colors.append(disk % 3)
    return colors


def growing_runs():
    """Cycle through three colors, giving each new run one extra term."""
    colors = []
    for length in count(1):
        colors.extend([(length - 1) % 3] * length)
        if len(colors) >= SIZE:
            return colors[:SIZE]


def feedback():
    """Start a seven-cell binary shift register with one cell set."""
    bits = [1, 0, 0, 0, 0, 0, 0]
    while len(bits) < SIZE:
        bits.append(bits[-7] ^ bits[-4])
    return bits


def square_game():
    """A player must remove a positive square of tokens. The last move wins."""
    wins = []
    for pile in range(SIZE):
        can_win = any(not wins[pile - k * k] for k in range(1, isqrt(pile) + 1))
        wins.append(int(can_win))
    return wins


def pascal():
    """Read the parity of the entries of Pascal's triangle in row order."""
    bits = []
    for row in count():
        bits.extend(comb(row, col) % 2 for col in range(row + 1))
        if len(bits) >= SIZE:
            return bits[:SIZE]


def ternary_count():
    """Concatenate positive integers written in base three without padding."""
    digits = []
    for n in count(1):
        backwards = []
        while n:
            n, digit = divmod(n, 3)
            backwards.append(digit)
        digits.extend(reversed(backwards))
        if len(digits) >= SIZE:
            return digits[:SIZE]


def self_counting():
    """Write alternating runs of ones and twos, reading lengths from the word."""
    word = [1, 2, 2]
    run_index = 2
    while len(word) < SIZE:
        symbol = 1 + run_index % 2
        word.extend([symbol] * word[run_index])
        run_index += 1
    return word[:SIZE]


def dial_readings():
    """Combine two binary dials with six and five positions into one reading."""
    slow = [0, 0, 1, 0, 1, 1]
    fast = [1, 0, 1, 0, 0]
    return [2 * slow[n % len(slow)] + fast[n % len(fast)] for n in range(SIZE)]


def inversion_residues():
    """List six-letter permutations in dictionary order and count inversions mod 3."""
    values = []
    for p in permutations(range(6)):
        inversions = sum(x > y for i, x in enumerate(p) for y in p[i + 1:])
        values.append(inversions % 3)
        if len(values) == SIZE:
            return values


def control_draws(domain, alphabet_size, reject_repeats=False):
    """Deterministic negative controls from separate SHA-256 byte streams."""
    values = []
    for block in count():
        digest = sha256(f"blind-v1/{domain}/{block}".encode("ascii")).digest()
        for byte in digest:
            # Both alphabets have power-of-two size.
            draw = byte % alphabet_size
            if reject_repeats and values and values[-1] == draw:
                continue
            values.append(draw)
            if len(values) == SIZE:
                return values


def cases():
    # The successive differences of floor(n sqrt(3)) use exact integer arithmetic.
    floors = [isqrt(3 * n * n) for n in range(SIZE + 1)]
    return {
        "a7c20f": pascal(),
        "d218be": expand(((0, 2, 1), (1, 0, 2), (2, 1, 1))),
        "14bce7": control_draws("unrestricted", 2),
        "7d80f1": [floors[n + 1] - floors[n] for n in range(SIZE)],
        "9d1c82": hanoi(),
        "3f560a": inversion_residues(),
        "ae6752": [n * (n + 1) // 2 for n in range(SIZE)],
        "653fc0": adjacent_pairs(),
        "c4bf3e": square_game(),
        "71d953": growing_runs(),
        "e1bb4a": dial_readings(),
        "5a8f1d": self_counting(),
        "bc2a94": control_draws("no-repeats", 4, reject_repeats=True),
        "29a86c": expand(((0, 1, 2), (0, 2), (1,))),
        "f84e50": feedback(),
        "182d6b": ternary_count(),
    }


def write_data():
    words = cases()
    assert len(words) == 16
    assert len({tuple(word[:PREFIX]) for word in words.values()}) == len(words)
    for word in words.values():
        assert len(word) == SIZE
        assert all(type(x) is int and 0 <= x <= 9999 for x in word)
        assert len(set(word[:PREFIX])) > 1
        assert len(set(word[PREFIX:])) > 1
    for name, part in (("prefix", slice(PREFIX)), ("keys", slice(PREFIX, None))):
        data = {code: word[part] for code, word in words.items()}
        path = Path(f"blind_{name}.json")
        with path.open("xb") as f:
            f.write((json.dumps(data, sort_keys=True, indent=2) + "\n").encode("ascii"))


if __name__ == "__main__":
    write_data()
