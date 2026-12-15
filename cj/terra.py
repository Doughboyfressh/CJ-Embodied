"""A tabletop, a two-axis arm and a single parcel. No policy lives here.

The world advances one tick per command. The body senses a local image,
its own joints and the last physical event. The learner receives only
the integer channels returned by sense().
"""

from dataclasses import dataclass, replace
from random import Random


EDGE = 8
CAPACITY = 96
MOTORS = "abcd"
ACTIONS = (*MOTORS, "grip", "open", "rest")
_DELTA = {"a": (-1, 0), "b": (1, 0), "c": (0, -1), "d": (0, 1)}
_QUIET, _SLIDE, _LATCH, _RELEASE, _IMPACT, _STRAIN, _MISS = range(7)
Point = tuple[int, int]


def _valid(point):
    return len(point) == 2 and all(type(v) is int and 0 <= v <= EDGE for v in point)


@dataclass(frozen=True)
class World:
    hand: Point
    parcel: Point
    dock: Point
    wiring: str = MOTORS
    held: bool = False
    energy: int = CAPACITY
    tone: int = _QUIET

    def __post_init__(self):
        if any(type(p) is not tuple or not _valid(p) for p in (self.hand, self.parcel, self.dock)):
            raise ValueError("Each position needs two integer coordinates from 0 to 8")
        if type(self.wiring) is not str or sorted(self.wiring) != list(MOTORS):
            raise ValueError("Wiring must be a permutation of abcd")
        if type(self.held) is not bool or (self.held and self.parcel != self.hand):
            raise ValueError("A carried parcel must follow the hand")
        if type(self.energy) is not int or not 0 <= self.energy <= CAPACITY:
            raise ValueError("Invalid energy reserve")
        if type(self.tone) is not int or not _QUIET <= self.tone <= _MISS:
            raise ValueError("Invalid sound")
        if ((self.bump and not any(v in (0, EDGE) for v in self.hand))
                or (self.tone == _LATCH and not self.held)
                or (self.tone == _RELEASE and (self.held or self.hand != self.parcel))
                or (self.tone == _MISS and self.hand == self.parcel)
                or (self.tone == _STRAIN and self.energy > int(self.held))):
            raise ValueError("Physical event inconsistent with body state")

    @property
    def placed(self):
        return not self.held and self.parcel == self.dock

    @property
    def bump(self):
        return self.tone == _IMPACT


def new(seed: int = 0, *, hand=None, parcel=None, dock=None, wiring=None) -> World:
    """Pick distinct interior defaults. Explicit positions may coincide.

    Each letter in wiring names the physical motion made by the motor
    at that index. For example, wiring='bcda' makes motor a move right.
    """
    if type(seed) is not int:
        raise ValueError("Expected an integer seed")
    if wiring is None:
        wiring = MOTORS
    if type(wiring) in (tuple, list) and all(type(v) is str and len(v) == 1 for v in wiring):
        wiring = "".join(wiring)
    positions = [hand, parcel, dock]
    for i, p in enumerate(positions):
        if p is not None:
            if type(p) not in (tuple, list) or not _valid(p):
                raise ValueError("Invalid starting position")
            positions[i] = tuple(p)
    cells = [(x, y) for y in range(1, EDGE) for x in range(1, EDGE)
             if (x, y) not in positions]
    locations = iter(Random(seed).sample(cells, positions.count(None)))
    return World(*(next(locations) if p is None else p for p in positions), wiring=wiring)


def _image(hand, target, lifted=False):
    # Rectified pinhole pair, two cells apart, focal length 12. The
    # tabletop lies four cells below the eyes, a lifted parcel three.
    scale = 4 if lifted else 3
    dx, dy = target[0] - hand[0], target[1] - hand[1]
    return scale * (dx + 1), scale * (dx - 1), scale * dy


def _offset(left, right, vertical):
    disparity = left - right
    return (left + right) // disparity, (2 * vertical) // disparity


def sense(world: World) -> dict[str, int]:
    """Return one detached observation. All visual offsets are hand-relative."""
    eyes = _image(world.hand, world.parcel, world.held)
    ox, oy = _offset(*eyes)
    gx, gy = _offset(*_image(world.hand, world.dock))
    contact = int(world.hand == world.parcel)
    return dict(ox=ox, oy=oy, gx=gx, gy=gy, held=int(world.held), placed=int(world.placed),
                contact=contact, energy=world.energy, bump=int(world.bump), tone=world.tone,
                pressure=contact + int(world.held) + 3 * int(world.bump),
                hx=world.hand[0], hy=world.hand[1], left=eyes[0], right=eyes[1], vertical=eyes[2])


def step(world: World, action: str) -> World:
    """Apply one physical command without modifying the input snapshot."""
    if type(action) is not str or action not in ACTIONS:
        raise ValueError("Unknown motor command")
    if action == "rest":
        return replace(world, energy=min(CAPACITY, world.energy + 8), tone=_QUIET)
    cost = 2 if world.held and action in MOTORS else 1
    if world.energy < cost:
        return replace(world, tone=_STRAIN)
    energy = world.energy - cost
    if action == "grip":
        held = world.hand == world.parcel
        return replace(world, energy=energy, held=held, tone=_LATCH if held else _MISS)
    if action == "open":
        return replace(world, energy=energy, held=False, tone=_RELEASE if world.held else _QUIET)
    dx, dy = _DELTA[world.wiring[MOTORS.index(action)]]
    point = world.hand[0] + dx, world.hand[1] + dy
    if not _valid(point):
        return replace(world, energy=energy, tone=_IMPACT)
    return replace(world, hand=point, parcel=point if world.held else world.parcel,
                   energy=energy, tone=_SLIDE)


def pack(world: World) -> dict:
    """A private simulation checkpoint, separate from the public observation."""
    return dict(hand=list(world.hand), parcel=list(world.parcel), dock=list(world.dock),
                wiring=world.wiring, held=world.held, energy=world.energy, tone=world.tone)


def unpack(data: dict) -> World:
    fields = {"hand", "parcel", "dock", "wiring", "held", "energy", "tone"}
    if type(data) is not dict or set(data) != fields:
        raise ValueError("Invalid tabletop checkpoint")
    if any(type(data[k]) is not list for k in ("hand", "parcel", "dock")):
        raise ValueError("Expected JSON coordinate arrays")
    return World(**{k: tuple(v) if k in ("hand", "parcel", "dock") else v
                    for k, v in data.items()})
