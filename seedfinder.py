"""Seed finder for SCP - Containment Breach Ultimate Edition Reborn v2.2 Beta.

A Python port of the layout part of CreateMap() (Source Code\\Map_Core.bb) and of
Blitz3D's random number generator. It works out where the hand-placed rooms
(SCP-914, gates, checkpoints, ...) end up for a seed, without running the game.

    python seedfinder.py show SEED
    python seedfinder.py search --route silverkey [--tries 300000] [--workers 12]
    python seedfinder.py search --route myroute.txt      (your own route file)
    python seedfinder.py routes            (list the route files in routes/)
    python seedfinder.py search --route silverkey --all   (every map the game can make)
    python seedfinder.py makeseed catdotdesk13            (other seeds for the same map)
    add --version 1 to show/search for UER 1.5.6 (default: 2 = UER 2.2 Beta)
    python seedfinder.py search --to 914 --to gate_a [--tries 200000] [--top 15]
    python seedfinder.py rooms             (list room names usable with --to/--avoid)

Not modelled: which random filler room goes on the other tiles, items, and the
rare overlap fix-up (PreventRoomOverlap) that can swap two rooms of the same shape
in the same zone after placement.
"""
import argparse
import multiprocessing
import os
import queue
import random
import string
import struct
import sys
import time
import heapq
from collections import deque

# ------------------------------------------------------------ Blitz3D runtime


def f32(x):
    """Round to a 32-bit float, like Blitz3D's Float type."""
    return struct.unpack("<f", struct.pack("<f", x))[0]


class BlitzRandom:
    """bbmath.cpp: Park-Miller minimal standard generator (Schrage's method)."""

    def __init__(self, seed):
        seed &= 0x7FFFFFFF
        self.state = seed if seed else 1

    def _rnd(self):
        s = self.state
        s = 48271 * (s % 44488) - 3399 * (s // 44488)
        if s < 0:
            s += 2147483647
        self.state = s
        return (s & 65535) / 65536.0 + 0.5 / 65536.0

    def rand(self, a, b=None):
        if b is None:
            a, b = 1, a
        if b < a:
            a, b = b, a
        return int(self._rnd() * (b - a + 1)) + a


def to_int32(v):
    v &= 0xFFFFFFFF
    return v - 0x100000000 if v & 0x80000000 else v


def generate_seed_number(seed):
    temp, shift = 0, 0
    for ch in seed:
        temp ^= (ord(ch) << shift)
        shift = (shift + 1) % 24
    return to_int32(temp)


def idiv(a, b):
    """Blitz integer division truncates toward zero."""
    q = abs(a) // abs(b)
    return q if (a >= 0) == (b >= 0) else -q


# ------------------------------------------------------------ map generator

G = 21                          # MapGridSize
ROOM1, ROOM2, ROOM2C, ROOM3, ROOM4 = 0, 1, 2, 3, 4
CHECKPOINT = 255
ZONES = ("LCZ", "HCZ", "EZ")
TRANSITION = (int(f32(G * f32(2.0 / 3.0))) + 1, int(f32(G * f32(1.0 / 3.0))) + 1)


def get_zone(y):
    return min(int(f32(f32(f32(G - y) / G) * 3) // 1), 2)


# Forced room assignments, in the order CreateMap() makes them.
FORCED = [
    (0, ROOM1, "cont1_173", 0.0), (0, ROOM1, "cont1_005", 0.15),
    (0, ROOM1, "room1_storage", 0.35), (0, ROOM1, "cont1_914", 0.5),
    (0, ROOM1, "cont1_205", 0.65),
    (0, ROOM2, "room2_closets", 0.0), (0, ROOM2, "room2_test_lcz", 0.1),
    (0, ROOM2, "cont2_427_714_860_1025", 0.2), (0, ROOM2, "room2_storage", 0.3),
    (0, ROOM2, "room2_gw_2", 0.4), (0, ROOM2, "cont2_012", 0.5),
    (0, ROOM2, "room2_sl", 0.55), (0, ROOM2, "cont2_500_1499", 0.6),
    (0, ROOM2, "room2_closets_2", 0.675), (0, ROOM2, "cont2_1123", 0.75),
    (0, ROOM2, "room2_js", 0.85), (0, ROOM2, "room2_elevator", 0.9),
    (0, ROOM2C, "cont2c_066_1162_arc", 0.0), (0, ROOM2C, "room2c_gw_lcz", 0.5),
    "LCZ_ROOM3",
    (0, ROOM4, "room4_ic", 0.3),
    (1, ROOM1, "cont1_079", 0.15), (1, ROOM1, "cont1_106", 0.3),
    (1, ROOM1, "cont1_035", 0.45), (1, ROOM1, "cont1_895", 0.7),
    (1, ROOM2, "room2_nuke", 0.1), (1, ROOM2, "cont2_409", 0.15),
    (1, ROOM2, "room2_mt", 0.25), (1, ROOM2, "cont2_008", 0.35),
    (1, ROOM2, "room2_tesla_2_hcz", 0.45), (1, ROOM2, "room2_shaft", 0.5),
    (1, ROOM2, "cont2_049", 0.6), (1, ROOM2, "room2_test_hcz", 0.7),
    (1, ROOM2, "room2_servers_hcz", 0.9),
    (1, ROOM2C, "cont2c_096", 0.5),
    (1, ROOM3, "cont3_009", 0.2), (1, ROOM3, "cont3_966", 0.8),
    (1, ROOM4, "room4_gw", 0.3),
    (2, ROOM1, "gate_b_entrance", 1.0), (2, ROOM1, "gate_a_entrance", 1.0),
    (2, ROOM1, "room1_cmr", 1.0), (2, ROOM1, "room1_lifts", 0.0),
    (2, ROOM2, "room2_scientists", 0.1), (2, ROOM2, "room2_cafeteria", 0.2),
    (2, ROOM2, "room2_6_ez", 0.25), (2, ROOM2, "room2_office_3", 0.3),
    (2, ROOM2, "room2_servers_ez", 0.4), (2, ROOM2, "room2_office", 0.5),
    (2, ROOM2, "room2_office_2", 0.55), (2, ROOM2, "cont2_860_1", 0.6),
    (2, ROOM2, "room2_medibay", 0.7), (2, ROOM2, "room2_scientists_2", 0.8),
    (2, ROOM2, "room2_ic", 0.9),
    (2, ROOM2C, "room2c_ec", 0.0), (2, ROOM2C, "room2c_research", 0.0),
    (2, ROOM3, "room3_2_ez", 0.3), (2, ROOM3, "room3_office", 0.5),
    (2, ROOM3, "room3_3_ez", 0.7),
]
LCZ_ROOM3_ORDERS = {
    1: [("room3_storage", 0.2), ("cont3_513", 0.5), ("cont3_372", 0.8)],
    2: [("cont3_372", 0.2), ("cont3_513", 0.5), ("room3_storage", 0.8)],
    3: [("cont3_372", 0.2), ("room3_storage", 0.5), ("cont3_513", 0.8)],
}
# KEY2_SPAWNRATE -> room holding the White Key
WHITE_KEY_ROOMS = {1: "cont1_173", 2: "room2_gw_2", 3: "room2_closets",
                   4: "cont2c_066_1162_arc", 5: "room2_storage", 6: "cont2_1123"}

# UER v1.5.6 (Jabka666/scpcb-ue-my tag v1.5.6) differs from 2.2 Beta in CreateMap only here:
# room3_storage gets a random weight Rnd(0.2, 0.6) and there is no Rand(3) order, SCP-513 is
# in HCZ, one EZ corner room has another name, and each zone needs only one ROOM4.
def _forced_v15():
    out = []
    for e in FORCED:
        if e == "LCZ_ROOM3":
            out.append("LCZ_ROOM3_V15")
        elif e == (1, ROOM3, "cont3_966", 0.8):
            out += [(1, ROOM3, "cont3_513", 0.5), e]
        elif e == (2, ROOM2C, "room2c_research", 0.0):
            out.append((2, ROOM2C, "room2c_2_ez", 0.0))
        else:
            out.append(e)
    return out


VERSIONS = {
    # forced rooms, minimum ROOM4 per zone, tesla share of random LCZ hallways (rooms.ini)
    2: {"name": "UER 2.2 Beta", "forced": FORCED, "min_room4": 2, "tesla_p": 60 / 320},
    1: {"name": "UER 1.5.6", "forced": _forced_v15(), "min_room4": 1, "tesla_p": 70 / 345},
}
DEFAULT_VERSION = 2

ALL_ROOMS = sorted({e[2] for v in VERSIONS.values() for e in v["forced"] if isinstance(e, tuple)}
                   | {n for o in LCZ_ROOM3_ORDERS.values() for n, _ in o}
                   | {"checkpoint_lcz_hcz", "checkpoint_hcz_ez"})


class Layout:
    def __init__(self, seed, number=None, version=DEFAULT_VERSION):
        self.seed = seed
        self.version = version
        self.tesla_p = VERSIONS[version]["tesla_p"]
        self.number = generate_seed_number(seed) if number is None else number
        self.grid = [0] * ((G + 1) ** 2)     # PowTwo(MapGridSize + 1)
        self.rooms = {}                      # name -> (x, y)
        self.tiles = {}                      # (x, y) -> name or shape glyph
        self._generate()
        self._place_white_key()

    def _place_white_key(self):
        """Loading_Core.bb reseeds, then: I_005\\ChanceToSpawn = Rand(3), KEY2_SPAWNRATE = Rand(6).
        KEY2_SPAWNRATE picks the one room that gets the White Key (Map_Rooms_Core.bb)."""
        rng = BlitzRandom(self.number)
        self.scp005 = rng.rand(3)               # I_005\ChanceToSpawn
        self.key2 = rng.rand(6)
        room = WHITE_KEY_ROOMS[self.key2]
        self.white_key_room = room
        if room in self.rooms:
            self.rooms["white_key"] = self.rooms[room]

    # -- helpers on the flat grid, same indexing as the game (x + y * 21)
    def g(self, x, y):
        return self.grid[x + y * G]

    def s(self, x, y, v):
        self.grid[x + y * G] = v

    def m(self, x, y):
        return min(self.g(x, y), 1)

    def _generate(self):
        rng = BlitzRandom(self.number)
        g, s, m = self.g, self.s, self.m

        x, y = idiv(G, 2), G - 2
        for i in range(y, G):
            s(x, i, 1)

        temp = 0
        while True:
            x2 = int(G * f32(0.6))
            width = rng.rand(x2, int(G * f32(0.85)))
            if x > x2:
                width = -width
            elif x > int(G * f32(0.4)):
                x = x - idiv(width, 2)
            if x + width > G - 3:
                width = G - 3 - x
            elif x + width < 2:
                width = -x + 2
            x = min(x, x + width)
            width = abs(width)
            for i in range(x, x + width + 1):
                s(min(i, G), y, 1)

            height = rng.rand(3, 4)
            if y - height < 1:
                height = y - 1
            y_hallways = rng.rand(4, 5)
            if get_zone(y - height) != get_zone(y - height + 1):
                height -= 1

            for i in range(1, y_hallways + 1):
                x2 = max(2, min(G - 2, rng.rand(x, x + width - 1)))
                while g(x2, y - 1) or g(x2 - 1, y - 1) or g(x2 + 1, y - 1):
                    x2 += 1
                if x2 < x + width:
                    if i == 1:
                        temp_h = height
                        x2 = x if rng.rand(2) == 1 else x + width
                    else:
                        temp_h = rng.rand(height)
                    for y2 in range(y - temp_h, y + 1):
                        s(x2, y2, CHECKPOINT if get_zone(y2) != get_zone(y2 + 1) else 1)
                    if temp_h == height:
                        temp = x2
            x = temp
            y = y - height
            if y < 2:
                break

        amount = [[0] * 4 for _ in range(6)]
        for y in range(1, G):
            zone = get_zone(y)
            for x in range(1, G):
                if g(x, y) > 0:
                    t = m(x + 1, y) + m(x - 1, y) + m(x, y + 1) + m(x, y - 1)
                    if g(x, y) != CHECKPOINT:
                        s(x, y, t)
                    v = g(x, y)
                    if v == 1:
                        amount[ROOM1][zone] += 1
                    elif v == 2:
                        if m(x + 1, y) + m(x - 1, y) == 2 or m(x, y + 1) + m(x, y - 1) == 2:
                            amount[ROOM2][zone] += 1
                        else:
                            amount[ROOM2C][zone] += 1
                    elif v == 3:
                        amount[ROOM3][zone] += 1
                    elif v == 4:
                        amount[ROOM4][zone] += 1

        # force more ROOM1
        for i in range(3):
            temp = 5 - amount[ROOM1][i]
            if temp <= 0:
                continue
            y_min = 1 if i == 2 else TRANSITION[i]
            y_max = G - 2 if i == 0 else TRANSITION[i - 1] - 1
            done = False
            for y in range(y_min, y_max + 1):
                for x in range(1, G - 1):
                    if g(x, y) == 0 and m(x + 1, y) + m(x - 1, y) + m(x, y + 1) + m(x, y - 1) == 1:
                        if g(x + 1, y):
                            x2, y2 = x + 1, y
                        elif g(x - 1, y):
                            x2, y2 = x - 1, y
                        elif g(x, y + 1):
                            x2, y2 = x, y + 1
                        else:
                            x2, y2 = x, y - 1
                        placed = False
                        v = g(x2, y2)
                        if 1 < v < 4 and (y < y_max or y2 < y or i == 0):
                            if v == 2:
                                if m(x2 + 1, y2) + m(x2 - 1, y2) == 2 or m(x2, y2 + 1) + m(x2, y2 - 1) == 2:
                                    amount[ROOM2][i] -= 1
                                    amount[ROOM3][i] += 1
                                    placed = True
                            elif v == 3:
                                amount[ROOM3][i] -= 1
                                amount[ROOM4][i] += 1
                                placed = True
                            if placed:
                                s(x2, y2, v + 1)
                                s(x, y, 1)
                                amount[ROOM1][i] += 1
                                temp -= 1
                    if temp == 0:
                        done = True
                        break
                if done:
                    break

        # force more ROOM4 and ROOM2C
        for i in range(3):
            y_min = 2 if i == 2 else TRANSITION[i]
            y_max = G - 2 if i == 0 else TRANSITION[i - 1] - 2
            x_min, x_max = 1, G - 2

            if amount[ROOM4][i] < VERSIONS[self.version]["min_room4"]:
                temp = 0
                for y in range(y_min, y_max + 1):
                    for x in range(x_min, x_max + 1):
                        if g(x, y) == 3:
                            if not (g(x + 1, y) or g(x + 1, y + 1) or g(x + 1, y - 1) or g(x + 2, y) or x == x_max):
                                s(x + 1, y, 1); temp = 1
                            elif not (g(x - 1, y) or g(x - 1, y + 1) or g(x - 1, y - 1) or g(x - 2, y) or x == x_min):
                                s(x - 1, y, 1); temp = 1
                            elif not (g(x, y + 1) or g(x + 1, y + 1) or g(x - 1, y + 1) or g(x, y + 2) or (i == 0 and y == y_max)):
                                s(x, y + 1, 1); temp = 1
                            elif not (g(x, y - 1) or g(x + 1, y - 1) or g(x - 1, y - 1) or g(x, y - 2) or (i < 2 and y == y_min)):
                                s(x, y - 1, 1); temp = 1
                            if temp == 1:
                                s(x, y, 4)
                                amount[ROOM4][i] += 1
                                amount[ROOM3][i] -= 1
                                amount[ROOM1][i] += 1
                        if temp == 1:
                            break
                    if temp == 1:
                        break

            if amount[ROOM2C][i] < 2:
                temp = 0
                for y in range(y_max, y_min - 1, -1):
                    for x in range(x_min, x_max + 1):
                        if g(x, y) == 1:
                            if g(x - 1, y) > 0:
                                if g(x + 1, y - 1) + g(x + 1, y + 1) + g(x + 2, y) == 0 and x < x_max:
                                    if g(x + 1, y - 2) + g(x + 2, y - 1) == 0 and (y > y_min or i == 2):
                                        s(x, y, 2); s(x + 1, y, 2); s(x + 1, y - 1, 1); temp = 1
                                    elif g(x + 1, y + 2) + g(x + 2, y + 1) == 0 and (y < y_max or i > 0):
                                        s(x, y, 2); s(x + 1, y, 2); s(x + 1, y + 1, 1); temp = 1
                            elif g(x + 1, y) > 0:
                                if g(x - 1, y - 1) + g(x - 1, y + 1) + g(x - 2, y) == 0 and x > x_min:
                                    if g(x - 1, y - 2) + g(x - 2, y - 1) == 0 and (y > y_min or i == 2):
                                        s(x, y, 2); s(x - 1, y, 2); s(x - 1, y - 1, 1); temp = 1
                                    elif g(x - 1, y + 2) + g(x - 2, y + 1) == 0 and (y < y_max or i > 0):
                                        s(x, y, 2); s(x - 1, y, 2); s(x - 1, y + 1, 1); temp = 1
                            elif g(x, y - 1) > 0:
                                if g(x - 1, y + 1) + g(x + 1, y + 1) + g(x, y + 2) == 0 and (y < y_max or i > 0):
                                    if g(x - 2, y + 1) + g(x - 1, y + 2) == 0 and x > x_min:
                                        s(x, y, 2); s(x, y + 1, 2); s(x - 1, y + 1, 1); temp = 1
                                    elif g(x + 2, y + 1) + g(x + 1, y + 2) == 0 and x < x_max:
                                        s(x, y, 2); s(x, y + 1, 2); s(x + 1, y + 1, 1); temp = 1
                            elif g(x, y + 1) > 0:
                                if g(x - 1, y - 1) + g(x + 1, y - 1) + g(x, y - 2) == 0 and (y > y_min or i == 2):
                                    if g(x - 2, y - 1) + g(x - 1, y - 2) == 0 and x > x_min:
                                        s(x, y, 2); s(x, y - 1, 2); s(x - 1, y - 1, 1); temp = 1
                                    elif g(x + 2, y - 1) + g(x + 1, y - 2) == 0 and x < x_max:
                                        s(x, y, 2); s(x, y - 1, 2); s(x + 1, y - 1, 1); temp = 1
                            if temp == 1:
                                amount[ROOM2C][i] += 1
                                amount[ROOM2][i] += 1
                        if temp == 1:
                            break
                    if temp == 1:
                        break

        max_rooms = max(sum(amount[t][:3]) for t in range(5))
        map_room = [[""] * (max_rooms + 1) for _ in range(6)]

        def set_room(zone, rtype, name, weight):
            min_pos = sum(amount[rtype][z] for z in range(zone))
            max_pos = min_pos + amount[rtype][zone] - 1
            if max_pos < min_pos:
                return
            weight = f32(max(0.0, min(1.0, f32(weight))))
            pos = min_pos + int(f32(weight * (max_pos - min_pos)) // 1)
            if map_room[rtype][pos] == "":
                map_room[rtype][pos] = name
                return
            for off in range(1, max(max_pos - pos, pos - min_pos) + 1):
                if pos + off <= max_pos and map_room[rtype][pos + off] == "":
                    map_room[rtype][pos + off] = name
                    return
                if pos - off >= min_pos and map_room[rtype][pos - off] == "":
                    map_room[rtype][pos - off] = name
                    return

        for entry in VERSIONS[self.version]["forced"]:
            if entry == "LCZ_ROOM3":
                for name, w in LCZ_ROOM3_ORDERS[rng.rand(3)]:
                    set_room(0, ROOM3, name, w)
            elif entry == "LCZ_ROOM3_V15":     # SetRoom(0, ROOM3, "room3_storage", Rnd(0.2, 0.6))
                w = f32(f32(rng._rnd() * f32(f32(0.6) - f32(0.2))) + f32(0.2))
                set_room(0, ROOM3, "room3_storage", w)
                set_room(0, ROOM3, "cont3_372", 0.8)
            else:
                set_room(*entry)

        # walk the grid in the game's order and hand out the assigned rooms
        counter = [0] * 5
        glyph = {ROOM1: "1", ROOM2: "2", ROOM2C: "c", ROOM3: "3", ROOM4: "4"}
        for y in range(G - 1, 0, -1):
            for x in range(1, G - 1):
                v = g(x, y)
                if v == CHECKPOINT:
                    name = "checkpoint_lcz_hcz" if y > G // 2 else "checkpoint_hcz_ez"
                elif v > 0:
                    t = m(x + 1, y) + m(x - 1, y) + m(x, y + 1) + m(x, y - 1)
                    if t == 2 and not ((g(x - 1, y) and g(x + 1, y)) or (g(x, y - 1) and g(x, y + 1))):
                        shape = ROOM2C
                    else:
                        shape = {1: ROOM1, 2: ROOM2, 3: ROOM3, 4: ROOM4}.get(t)
                    if shape is None:
                        continue
                    name = ""
                    if counter[shape] < max_rooms:
                        name = map_room[shape][counter[shape]]
                    counter[shape] += 1
                    name = name or glyph[shape]
                else:
                    continue
                self.tiles[(x, y)] = name
                if len(name) > 1:
                    self.rooms.setdefault(name, (x, y))

    # -- analysis
    def distances(self, start, blocked=frozenset()):
        """Rooms walked from start to every reachable tile, never entering `blocked` tiles."""
        dist = {start: 0}
        q = deque([start])
        while q:
            x, y = q.popleft()
            for n in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                if n in self.tiles and n not in dist and n not in blocked:
                    dist[n] = dist[(x, y)] + 1
                    q.append(n)
        return dist

    def find(self, query):
        """Room position by full name or by a unique fragment ('914', 'gate_a')."""
        if query in self.rooms:
            return self.rooms[query]
        hits = [n for n in self.rooms if query in n]
        return self.rooms[hits[0]] if len(hits) == 1 else None

    def render(self, highlight=()):
        marks = {}
        for q in highlight:
            p = self.find(q)
            if p:
                marks[p] = q
        lines = []
        for y in range(G):                   # same orientation as the in-game debug map
            row = []
            for x in range(G - 1, -1, -1):   # the game draws x mirrored
                name = self.tiles.get((x, y))
                if name is None:
                    row.append(" .")
                elif (x, y) == self.rooms.get("cont1_173"):
                    row.append(" S")
                elif (x, y) in marks:
                    row.append(" *")
                elif (x, y) in getattr(self, "tesla_marks", ()):
                    row.append(" t")
                elif (x, y) in getattr(self, "path_marks", ()):
                    row.append(" o")
                elif name.startswith("checkpoint"):
                    row.append(" =")
                elif name.startswith("gate_"):
                    row.append(" G")
                elif len(name) > 1:
                    row.append(" #")
                else:
                    row.append(" " + name)
            zone = ZONES[get_zone(y)] if 0 < y < G else ""
            lines.append("".join(row) + "   " + zone)
        return "\n".join(lines)


# ------------------------------------------------------------ CLI


def report(lay, targets):
    start = lay.rooms.get("cont1_173")
    dist = lay.distances(start)
    print(f'Seed "{lay.seed}"  [{VERSIONS[lay.version]["name"]}]   (S = start / 173, * = your targets, G = gate, '
          f'= checkpoint, # other named room, o = room on your path, '
          f't = hallway that may be a tesla, '
          f'1/2/c/3/4 = filler room shapes)\n')
    print(lay.render(targets))
    print("\nRooms one step = one room tile, counted from the 173 chamber:")
    for name in sorted(lay.rooms, key=lambda n: dist.get(lay.rooms[n], 999)):
        x, y = lay.rooms[name]
        tag = " <-" if any(t in name for t in targets) else ""
        print(f"  {dist.get((x, y), '?'):>3}  {name:<26} {ZONES[get_zone(y)]}{tag}")
    print(f"\nSCP-005: {SCP005_SPOTS[lay.scp005]}")


# I_005\ChanceToSpawn = Rand(3), rolled just before the White Key (Loading_Core.bb).
SCP005_SPOTS = {
    1: "in its chamber (cont1_005). Walking up to it springs SCP-106's trap: the floor drops "
       "you into the pocket dimension's labyrinth (map: tools/pd_labyrinth_map.py).",
    2: "crystallized, in SCP-409's chamber (cont2_409). No 106 trap.",
    3: "in room2_scientists (EZ). No 106 trap.",
}


def score(lay, targets, avoid):
    start = lay.rooms.get("cont1_173")
    if start is None:
        return None
    dist = lay.distances(start)
    total = 0
    for t in targets:
        p = lay.find(t)
        if p is None or p not in dist:
            return None
        total += dist[p]
    for a in avoid:
        p = lay.find(a)
        if p is not None and p in dist:
            total -= dist[p] / 4          # small reward for being far away
    return total


# Routes live in text files (routes/*.txt). Each step lists the rooms that satisfy it;
# the closest one is used. Steps marked TESLA want a tesla gate nearby (see tesla_chance).
TESLA = "tesla"
# Steps marked TELEPORT cost no walking: you are moved there (e.g. leaving the pocket
# dimension through its exit room puts you in room2_shaft, Event_Scripts_Core.bb).
TELEPORT = "teleport"
FLAGS = (TESLA, TELEPORT)
ROUTES_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "routes")
ROUTE_ROOMS = set(ALL_ROOMS) | {"white_key"}


class RouteError(Exception):
    pass


def resolve_room(word, where):
    """Full room name, or a fragment that matches exactly one room ('914' -> cont1_914)."""
    if word in ROUTE_ROOMS:
        return word
    hits = sorted(n for n in ROUTE_ROOMS if word in n)
    if len(hits) == 1:
        return hits[0]
    if hits:
        raise RouteError(f"{where}: '{word}' could be {', '.join(hits)}. Write the full name.")
    raise RouteError(f"{where}: no room called '{word}'. "
                     f"Run 'python seedfinder.py rooms' to see the names.")


def load_route_file(path):
    """Read a route file. Returns (name, steps, never).

        # notes start with #
        never = room3_storage              rooms the route must never walk through
        SCP-914 = 914 tesla                Label = room [room ...] [tesla] [teleport]
    """
    steps, never = [], []
    with open(path, encoding="utf-8-sig") as f:
        for num, raw in enumerate(f, 1):
            line = raw.split("#", 1)[0].strip()
            if not line:
                continue
            where = f"{os.path.basename(path)} line {num}"
            if "=" not in line:
                raise RouteError(f"{where}: expected 'Label = room', got '{line}'")
            label, rest = (s.strip() for s in line.split("=", 1))
            words = rest.replace(",", " ").split()
            if label.lower() == "never":
                never += [resolve_room(w, where) for w in words]
                continue
            flags = [w.strip("[]()").lower() for w in words
                     if w.strip("[]()").lower() in FLAGS]
            rooms = [resolve_room(w, where) for w in words
                     if w.strip("[]()").lower() not in FLAGS]
            if not rooms:
                raise RouteError(f"{where}: step '{label}' has no room")
            steps.append((label or rooms[0], rooms, *flags))
    if not steps:
        raise RouteError(f"{os.path.basename(path)}: no steps in the file")
    name = os.path.splitext(os.path.basename(path))[0]
    return name, steps, never


def route_names():
    if not os.path.isdir(ROUTES_DIR):
        return []
    return sorted(os.path.splitext(f)[0] for f in os.listdir(ROUTES_DIR) if f.endswith(".txt"))


def find_route(arg):
    """--route takes a file path or the name of a file in routes/ ('silverkey')."""
    for path in (arg, os.path.join(ROUTES_DIR, arg), os.path.join(ROUTES_DIR, arg + ".txt")):
        if os.path.isfile(path):
            return load_route_file(path)
    raise RouteError(f"no route '{arg}'. Routes in routes/: {', '.join(route_names()) or 'none'}"
                     f" (or give the path to your own route file)")

# Random straight hallways in LCZ: room2_tesla_lcz has commonness 60 of 320 (rooms.ini).
# Which filler goes where can't be predicted, so each one counts as an independent 60/320.
TESLA_P = 60 / 320             # 2.2 Beta; each Layout carries its version's value
TESLA_RADIUS = 2               # "near" = within this many rooms


def tesla_tiles(lay, pos):
    """Random LCZ straight-hallway tiles within TESLA_RADIUS rooms of pos."""
    dist = lay.distances(pos)
    return {p for p, d in dist.items()
            if d <= TESLA_RADIUS and lay.tiles[p] == "2" and get_zone(p[1]) == 0}


def tesla_chance(lay, positions):
    """Chance that every position has at least one tesla gate near it (inclusion-exclusion)."""
    sets = [tesla_tiles(lay, p) for p in positions]
    q = 1 - lay.tesla_p
    total = 0.0
    n = len(sets)
    for mask in range(1 << n):                   # P(all) = sum over subsets of (-1)^k q^|union|
        union = set()
        bits = 0
        for i in range(n):
            if mask >> i & 1:
                union |= sets[i]
                bits += 1
        total += (-1) ** bits * q ** len(union)
    return total, [len(s) for s in sets]


def leg_paths(lay, start, blocked, visited, nasty=None):
    """Dijkstra from start; every room entered costs 1. Among the shortest paths it prefers
    the one that backtracks least, or with `nasty` (diabolical) the one that walks through
    the most nasty rooms, then backtracks the most.
    Returns {tile: (rooms, backtracks, nasty rooms)}, a parent map, and the compare key."""
    if nasty is None:
        key = lambda c: (c[0], c[1])
    else:
        key = lambda c: (c[0], -c[2], -c[1])
    best = {start: (0, 0, 0)}
    parent = {start: None}
    heap = [(key(best[start]), start)]
    while heap:
        k, (x, y) = heapq.heappop(heap)
        d, b, g = best[(x, y)]
        if k != key(best[(x, y)]):
            continue
        for n in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            if n not in lay.tiles or n in blocked:
                continue
            cost = (d + 1, b + (n in visited),
                    g + (nasty is not None and n in nasty and n not in visited))
            if n not in best or key(cost) < key(best[n]):
                best[n] = cost
                parent[n] = (x, y)
                heapq.heappush(heap, (key(cost), n))
    return best, parent, key


def walk_route(lay, steps, never=(), nasty=None):
    """Visit the steps in order from the 173 chamber, never entering the `never` rooms.
    Each leg is a shortest walk; `nasty` (a set of tiles) only changes which of several
    equally short walks is taken. Returns (total, legs, tesla, backtrack, path) or None.
    legs: (label, room, rooms walked, position, backtracks, flags); tesla: (chance, counts) or None;
    backtrack: times you walk back into a room you already went through."""
    pos = lay.rooms.get("cont1_173")
    if pos is None:
        return None
    blocked = frozenset(lay.rooms[n] for n in never if n in lay.rooms)
    visited = {pos}
    path = [pos]
    total, backtrack, legs, tesla_at = 0, 0, [], []
    for step in steps:
        label, options, flags = step[0], step[1], step[2:]
        cost, parent, key = leg_paths(lay, pos, blocked, visited, nasty)
        best = None
        for name in options:
            p = lay.rooms.get(name)
            if p is not None and p in cost and (best is None or key(cost[p]) < key(best[0])):
                best = (cost[p], name, p)
        if best is None:
            return None
        (d, b, _), name, p = best
        if TELEPORT in flags:
            d, b = 0, 0                          # moved there, nothing walked
            path.append(None)                    # break in the walked path
            path.append(p)
        else:
            leg, t = [], p
            while t != pos:
                leg.append(t)
                t = parent[t]
            path.extend(reversed(leg))
        visited.add(p)
        visited.update(t for t in path if t is not None)
        total += d
        backtrack += b
        legs.append((label, name, d, p, b, flags))
        if TESLA in flags:
            tesla_at.append(p)
        pos = p
    tesla = tesla_chance(lay, tesla_at) if tesla_at else None
    return total, legs, tesla, backtrack, path


# --diabolical: rooms you'd rather NOT walk through. The route is not forced through them;
# seeds whose normal shortest route happens to pass through more of them rank higher.
# (SCP-680 is not in this version of the game, and SCP-682's roar plays in a random filler
# room that can't be predicted, so neither can be counted.)
DIABOLICAL_ROOMS = [
    "room3_storage",                                  # SCP-939
    "cont2_049", "cont3_966",                         # SCP-049, SCP-966
    "cont2c_096", "room2_test_hcz",                   # HCZ rooms full of black smoke
    # (cont1_035 also smokes, but it's a dead end: a route never passes through it)
    "room2_servers_ez",                               # EZ server room
]


def nasty_tiles(lay):
    return {lay.rooms[n] for n in DIABOLICAL_ROOMS if n in lay.rooms}


def nasty_on_path(lay, path):
    """Diabolical rooms the walked path goes through, in the order they are entered."""
    where = {lay.rooms[n]: n for n in DIABOLICAL_ROOMS if n in lay.rooms}
    seen = []
    for t in path:
        if t in where and where[t] not in seen:
            seen.append(where[t])
    return seen


def route_score(res, lay=None, diabolical=False):
    """Sort key (smallest is kept): fewest rooms walked, then fewest backtracks, then best
    tesla chance. Diabolical: most nasty rooms walked through, then most rooms, most
    backtracks and worst tesla chance."""
    total, _, tesla, backtrack, path = res
    t = round(tesla[0], 4) if tesla else 0.0
    if diabolical:
        return (-len(nasty_on_path(lay, path)), -total, -backtrack, t)
    return (total, backtrack, -t)


def make_diabolical(route):
    """Same steps, but the route's 'never' rooms are allowed."""
    name, steps, _ = route
    return name + " (diabolical)", steps, []


def print_route(lay, steps, never=(), diabolical=False):
    res = walk_route(lay, steps, never, nasty_tiles(lay) if diabolical else None)
    if res is None:
        print("Route not possible on this seed"
              + (f" without entering {', '.join(never)}." if never else "."))
        return
    total, legs, tesla, backtrack, _ = res
    print(f'Route for seed "{lay.seed}"  (rooms walked through, from the 173 chamber):')
    for label, name, d, (x, y), b, flags in legs:
        extra = f"  (backtrack {b})" if b else ""
        if TESLA in flags:
            n = len(tesla_tiles(lay, (x, y)))
            extra += f"  ({n} random hallway(s) within {TESLA_RADIUS} rooms that could be a tesla)"
        if name == "white_key":
            name = lay.white_key_room
        print(f"  +{d:<3} {label:<42} {name:<18} {ZONES[get_zone(y)]}{extra}")
    print(f"  = {total} rooms total, {backtrack} backtrack(s) "
          f"(walking back into a room you already went through)")
    if tesla:
        print(f"  Chance of a tesla gate near every marked step: {tesla[0] * 100:.0f}%"
              f"  (each random LCZ hallway is a tesla {lay.tesla_p * 100:.0f}% of the time)")
    if diabolical:
        hit = nasty_on_path(lay, res[4])
        print(f"  Nasty rooms walked through: {len(hit)} of {len(DIABOLICAL_ROOMS)}"
              + (f"  ({', '.join(hit)})" if hit else ""))


def random_seed(rng):
    n = rng.randint(4, 8)
    return "".join(rng.choice(string.ascii_letters + string.digits) for _ in range(n))


# Short, easy words for --words seeds (all lowercase, so there is no case to remember).
WORDS = """
ant ape axe bag bat bean bear bee bell big bird blob blue boat bone boot box bread
brick bug bun bus cake cat chef chip clam cloud clown coin cold cook cool corn cow crab
crow cup cute dark deer desk dino dog doll door dot duck dust egg elf eye fan fast fat
fig fire fish flag fox frog fun fuzzy gem ghost goat gold goose gum hair ham hat hero
hill hog honey hot ice jam jar jelly key king kite lamp leaf lemon lime lion log loud
mad mango map milk mint mole moon moss mouse mud mug nacho night ninja nose nut oak owl
pan panda pea pear pen pig pink pizza plum pond pop pug queen rain rat red rice robot
rock roof rope rose ruby salt sand sea seal shark sheep shoe silly sky slime slow snail
snow soap sock soup spoon star sun taco tea tiger toad toast toe tomato tooth toy tree
tuna van wall wet whale wig wind wolf worm yak yeti zebra zoo
""".split()


def word_seed(rng):
    """Two or three short words, sometimes with a 2-digit number, at most 15 characters."""
    while True:
        parts = [rng.choice(WORDS) for _ in range(rng.choice((2, 2, 3)))]
        if rng.random() < 0.25:
            parts.append(str(rng.randint(10, 99)))
        seed = "".join(parts)
        if len(seed) <= 15:                       # the game's seed box holds 15 characters
            return seed


# ------------------------------------------------------------ every map, and seeds for it

# A seed is at most 15 typeable characters and character i is shifted left by i, so
# GenerateSeedNumber never goes past 21 bits: these are all the maps the game can make.
MAX_MAP = 1 << 21


def map_number(seed):
    """The map a seed makes (an int is already a map number). SeedRnd masks the sign bit and
    turns 0 into 1, so seeds that land on the same value make the same map."""
    n = seed if isinstance(seed, int) else generate_seed_number(seed)
    return (n & 0x7FFFFFFF) or 1


_WORD_TABLES = None


def _raw_hash(s):
    h = 0
    for i, ch in enumerate(s):
        h ^= ord(ch) << i
    return h


def _word_tables():
    """Prefixes (1-2 words) and a lookup of suffixes (word, NN, word+NN, 2 words) by hash.
    Since hash(a + b) = hash(a) ^ (hash(b) << len(a)), a target only needs one lookup per prefix."""
    global _WORD_TABLES
    if _WORD_TABLES is None:
        words = sorted(set(WORDS))
        nums = [str(i) for i in range(10, 100)]
        prefixes = [(w, 1) for w in words] + [(a + b, 2) for a in words for b in words
                                              if len(a + b) <= 13]
        suffixes = {}
        for text, nw, num in ([(w, 1, 0) for w in words] + [(n, 0, 1) for n in nums]
                              + [(w + n, 1, 1) for w in words for n in nums]
                              + [(a + b, 2, 0) for a in words for b in words if len(a + b) <= 12]):
            suffixes.setdefault(_raw_hash(text), []).append((text, nw, num))
        _WORD_TABLES = prefixes, suffixes
    return _WORD_TABLES


def word_seeds_for(n):
    """Word seeds (up to 4 words, maybe a 2-digit number) that make map n, nicest first."""
    prefixes, suffixes = _word_tables()
    found = set()
    for text, nw, num in suffixes.get(n, []):                     # a suffix on its own
        found.add((num, nw, len(text), text))
    for ptext, pnw in prefixes:
        if _raw_hash(ptext) == n:
            found.add((0, pnw, len(ptext), ptext))
        L = len(ptext)
        need = n ^ _raw_hash(ptext)
        if need & ((1 << L) - 1):
            continue
        for stext, snw, num in suffixes.get(need >> L, ()):
            if L + len(stext) <= 15:
                found.add((num, pnw + snw, L + len(stext), ptext + stext))
    return [t[3] for t in sorted(found)]


def letter_seed_for(n, alphabet, limit=200000):
    """A seed made of `alphabet` characters that makes map n, or None. Character i is the last
    one that can change bit i, so it is picked to get bit i right; the top bits are checked
    at the end."""
    rng = random.Random(n)
    for length in range(1, 16):
        if n >> (length + 6):
            continue                             # too short to reach n's highest bit
        budget = [limit]
        out = []

        def dfs(i, acc):
            if i == length:
                return acc == n
            budget[0] -= 1
            if budget[0] < 0:
                return False
            chars = list(alphabet)
            rng.shuffle(chars)
            for c in chars:
                a = acc ^ (ord(c) << i)
                if (a >> i) & 1 == (n >> i) & 1:
                    out.append(c)
                    if dfs(i + 1, a):
                        return True
                    out.pop()
            return False

        if dfs(0, 0):
            return "".join(out)
    return None


def seeds_for(n, count=3):
    """Typeable seeds for map n: word seeds first, then plain letters."""
    n = map_number(n)
    seeds = word_seeds_for(n)[:count]
    if len(seeds) < count:
        for alphabet in (string.ascii_lowercase, string.ascii_lowercase + string.digits,
                         string.ascii_letters + string.digits):
            s = letter_seed_for(n, alphabet)
            if s and s not in seeds:
                seeds.append(s)
                break
    return [s for s in seeds if map_number(s) == n]


def search_batch(job):
    """Runs in a worker process: try `count` random seeds, return the best ones."""
    route, to, avoid, style, count, top, rng_seed, min_tesla, diabolical, version = job
    rng = random.Random(rng_seed)
    best = []
    seen = set()
    numbers = range(rng_seed, rng_seed + count) if style == "all" else None
    for i in range(count):
        if numbers is not None:
            seed = numbers[i]                    # a map number, made into a seed at the end
        elif style == "numeric":
            seed = str(rng.randint(0, 2_000_000_000))
        elif style == "words":
            seed = word_seed(rng)
        else:
            seed = random_seed(rng)
        key = map_number(seed)
        if key in seen:                          # many seeds make the same map
            continue
        lay = (Layout(f"#{seed}", number=seed, version=version) if numbers is not None
               else Layout(seed, version=version))
        if route:
            res = walk_route(lay, route[1], route[2], nasty_tiles(lay) if diabolical else None)
            sc = route_score(res, lay, diabolical) if res else None
            if sc is not None and not diabolical and res[2] is not None and res[2][0] < min_tesla:
                sc = None
        else:
            sc = score(lay, to, avoid)
        seen.add(key)
        if sc is not None:
            best.append((sc, seed))
            if len(best) > top * 4:
                best = sorted(best)[:top]
    return count, sorted(best)[:top]


def describe_score(sc):
    nasty = f"{-sc[0]} nasty, " if len(sc) == 4 else ""
    rooms, back, tes = sc[-3:]
    return (f"{nasty}{abs(rooms)} rooms, {abs(back)} backtrack"
            + (f", tesla {abs(tes) * 100:.0f}%" if tes else ""))


def progress_bar(done, total, start, found):
    width = 30
    frac = done / total if total else 1.0
    filled = int(width * frac)
    elapsed = time.time() - start
    rate = done / elapsed if elapsed > 0 else 0.0
    eta = (total - done) / rate if rate > 0 else 0.0
    if isinstance(found, tuple):                 # route score, signs flipped by --diabolical
        found = describe_score(found)
    best = f"best {found}" if found is not None else "best -"
    sys.stderr.write(f"\r  [{'#' * filled}{'.' * (width - filled)}] {frac * 100:5.1f}%  "
                     f"{done:,}/{total:,}  {rate:,.0f} seeds/s  ETA {int(eta) // 60}:{int(eta) % 60:02d}  {best}   ")
    sys.stderr.flush()


def worker_loop(job_q, result_q):
    """A worker process: take batches from the shared job queue until told to stop."""
    try:
        while True:
            job = job_q.get()
            if job is None:
                break
            result_q.put(search_batch(job))
    except KeyboardInterrupt:
        pass


def iter_results_inline(jobs):
    for job in jobs:
        yield search_batch(job)


def iter_results_workers(jobs, procs, result_q):
    """Yield results as they arrive. Only one queue is waited on, never the processes
    themselves, so there is no limit on the number of workers (unlike Python's Pool,
    which tops out at ~61 on Windows)."""
    received = 0
    while received < len(jobs):
        try:
            res = result_q.get(timeout=0.5)     # short timeout keeps Ctrl+C responsive
        except queue.Empty:
            if not any(p.is_alive() for p in procs):
                raise RuntimeError("all worker processes stopped unexpectedly")
            continue
        received += 1
        yield res


def run_search(args):
    workers = max(1, args.workers)
    batch = 500                                  # seeds per job: small enough for a smooth bar
    # --all keeps extra results in case a map has no typeable seed (none seen so far)
    top = args.top * 2 if args.all else args.top
    if args.all:
        args.tries = MAX_MAP - 1                 # map 0 is the same as map 1
    jobs, left, first = [], args.tries, 1
    while left > 0:
        n = min(batch, left)
        style = ("all" if args.all else "words" if args.words
                 else "numeric" if args.numeric else "random")
        start_at = first if args.all else random.getrandbits(64)
        jobs.append((args.route, args.to, args.avoid, style, n, top,
                     start_at, args.min_tesla / 100, args.diabolical, args.version))
        first += n
        left -= n
    workers = min(workers, len(jobs)) or 1      # no point starting idle workers

    what = "every possible map" if args.all else "seeds"
    print(f"Testing {args.tries:,} {what} for {VERSIONS[args.version]['name']} "
          f"on {workers} worker(s)...", file=sys.stderr)
    best, done, start = [], 0, time.time()
    procs = []
    if workers == 1:
        results = iter_results_inline(jobs)
    else:
        job_q, result_q = multiprocessing.Queue(), multiprocessing.Queue()
        for job in jobs:
            job_q.put(job)
        for _ in range(workers):
            job_q.put(None)                     # one stop signal per worker
        for _ in range(workers):
            p = multiprocessing.Process(target=worker_loop, args=(job_q, result_q), daemon=True)
            p.start()
            procs.append(p)
        results = iter_results_workers(jobs, procs, result_q)

    progress_bar(0, args.tries, start, None)
    try:
        for count, found in results:
            done += count
            merged = {}                         # different seeds can make the same map
            for sc, seed in best + found:
                merged.setdefault(map_number(seed), (sc, seed))
            best = sorted(merged.values())[:top]
            progress_bar(done, args.tries, start, best[0][0] if best else None)
    except KeyboardInterrupt:
        sys.stderr.write("\n  Stopped early, showing the best so far.\n")
        for p in procs:
            p.terminate()
    finally:
        for p in procs:
            p.join(timeout=5)
    sys.stderr.write(f"\n  Done in {time.time() - start:.0f}s\n\n")
    if args.all:                                 # turn the map numbers into typeable seeds
        typed = []
        for sc, n in best:
            got = seeds_for(n, 1)
            if got:
                typed.append((sc, got[0]))
            else:
                sys.stderr.write(f"  (map #{n} has no typeable seed, skipped)\n")
            if len(typed) == args.top:
                break
        best = typed
    return best


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p_show = sub.add_parser("show", help="print the layout of one seed")
    p_show.add_argument("seed")
    p_show.add_argument("--to", action="append", default=[], help="room to highlight")
    p_show.add_argument("--diabolical", action="store_true",
                        help="show the diabolical version of --route")
    p_show.add_argument("--route", metavar="ROUTE",
                        help="also print this route: a name from routes/ or a route file")
    p_search = sub.add_parser("search", help="try many seeds, keep the best")
    p_search.add_argument("--to", action="append", default=[],
                          help="room that should be close to the start (repeatable)")
    p_search.add_argument("--route", metavar="ROUTE",
                          help="minimise the rooms walked for this route instead: "
                               "a name from routes/ or the path to your own route file")
    p_search.add_argument("--avoid", action="append", default=[],
                          help="room that should be far from the start (repeatable)")
    p_search.add_argument("--tries", type=int, default=100000)
    p_search.add_argument("--top", type=int, default=10)
    p_search.add_argument("--numeric", action="store_true", help="only try number seeds")
    p_search.add_argument("--all", action="store_true",
                          help=f"test every map the game can make ({MAX_MAP - 1:,}) instead of "
                               "random seeds, then make a typeable seed for each winner")
    p_search.add_argument("--min-tesla", type=float, default=0, metavar="PERCENT",
                          help="only keep seeds with at least this %% chance of tesla gates "
                               "near the route's tesla steps, e.g. --min-tesla 50")
    p_search.add_argument("--diabolical", action="store_true",
                          help="the opposite: maps where the route walks through the most nasty "
                               "rooms (939, 049, 966, HCZ smoke rooms, EZ servers), then the most "
                               "rooms, most backtracks and worst tesla odds; ignores 'never'")
    p_search.add_argument("--words", action="store_true",
                          help="only try easy-to-remember word seeds like 'bigfrogpizza'")
    p_search.add_argument("--workers", type=int, default=os.cpu_count() or 1,
                          help="processes to run at once (default: all CPU cores)")
    for sp in (p_show, p_search):
        sp.add_argument("--version", type=int, choices=sorted(VERSIONS), default=DEFAULT_VERSION,
                        help="game version: 2 = UER 2.2 Beta (default), 1 = UER 1.5.6")
    sub.add_parser("rooms", help="list named rooms")
    sub.add_parser("routes", help="list the route files in routes/")
    p_make = sub.add_parser("makeseed", help="typeable seeds for a map number, or other seeds "
                                             "that make the same map as a seed")
    p_make.add_argument("map", help="a map number like 120993, or a seed like catdotdesk13")
    p_make.add_argument("--count", type=int, default=10)
    args = ap.parse_args()

    route = None
    route_arg = getattr(args, "route", None)
    if route_arg:
        try:
            route = find_route(args.route)
        except (RouteError, OSError) as e:
            ap.exit(2, f"Route error: {e}\n")
        if args.diabolical:
            route = make_diabolical(route)
        args.route = route                       # workers get the steps, not a name

    if args.cmd == "rooms":
        print("\n".join(ALL_ROOMS + ["white_key   (whichever room has the White Key this seed)"]))
    elif args.cmd == "makeseed":
        n = int(args.map) if args.map.isdigit() and int(args.map) < MAX_MAP else map_number(args.map)
        n = map_number(n)
        print(f"Map #{n}. Seeds that make it:")
        for seed in seeds_for(n, args.count):
            print(f"  {seed}")
    elif args.cmd == "routes":
        for name in route_names():
            try:
                _, steps, never = load_route_file(os.path.join(ROUTES_DIR, name + ".txt"))
                print(f"  {name:<16} {len(steps)} steps: " + " > ".join(s[0] for s in steps))
            except RouteError as e:
                print(f"  {name:<16} BROKEN: {e}")
        print(f"\nRoute files are in {ROUTES_DIR}. Copy one to make your own.")
    elif args.cmd == "show":
        lay = Layout(args.seed, version=args.version)
        if route:
            _, steps, never = route
            hl = [o for step in steps for o in step[1]]
            nasty = nasty_tiles(lay) if args.diabolical else None
            res = walk_route(lay, steps, never, nasty)
            if res:
                hl = [leg[1] for leg in res[1]]
                lay.path_marks = {t for t in res[4] if t is not None}
                lay.tesla_marks = {t for leg in res[1]
                                   if TESLA in leg[5] for t in tesla_tiles(lay, leg[3])}
            report(lay, hl)
            print()
            print_route(lay, steps, never, args.diabolical)
            if never:
                print(f"  Never enters: {', '.join(never)}")
        else:
            report(lay, args.to)
    else:
        if not args.route and not args.to:
            ap.error("search needs --route or at least one --to")
        best = run_search(args)
        if route:
            name, steps, _ = route
            if args.diabolical:
                print(f'Most diabolical seeds for route "{name}" (most nasty rooms on the way, '
                      f'then most rooms walked, most backtracks, worst tesla odds):')
            else:
                print(f'Best seeds for route "{name}" (fewest rooms walked, then fewest backtracks, then best tesla odds):')
            has_tesla = any(TESLA in s[2:] for s in steps)
            for sc, seed in best:
                rooms, back, tes = sc[-3:]
                nasty = f"{-sc[0]} nasty rooms   " if len(sc) == 4 else ""
                tesla = f"   tesla chance {abs(tes) * 100:3.0f}%" if has_tesla else ""
                print(f"  {seed:<16} {nasty}{abs(rooms)} rooms   {abs(back)} backtrack(s){tesla}"
                      f"   (map #{map_number(seed)})")
            if best:
                flag = (" --diabolical" if args.diabolical else "") + (
                    f" --version {args.version}" if args.version != DEFAULT_VERSION else "")
                print(f'\nSee the route with:  python seedfinder.py show "{best[0][1]}" --route "{route_arg}"{flag}')
            return
        print(f"Best seeds for: close to {', '.join(args.to)}"
              + (f"; far from {', '.join(args.avoid)}" if args.avoid else ""))
        for sc, seed in best:
            lay = Layout(seed, version=args.version)
            dist = lay.distances(lay.rooms["cont1_173"])
            parts = [f"{t}={dist[lay.find(t)]}" for t in args.to]
            parts += [f"{a}={dist.get(lay.find(a), '?')}" for a in args.avoid]
            print(f"  {seed:<12} " + "  ".join(parts))
        print(f'\nLook at one with:  python seedfinder.py show "{best[0][1]}"' if best else "No seeds matched.")


if __name__ == "__main__":
    main()
