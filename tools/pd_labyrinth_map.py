"""Simple top-down map of the pocket-dimension labyrinth that SCP-005's chamber sends you to.

    python tools/pd_labyrinth_map.py [--game GAME_FOLDER] [--out OUT.png]

The labyrinth is part of GFX/Map/Room Parts/dimension_106_3.rmesh and never changes. Positions
come from FillRoom (r_dimension_106, Map_Rooms_Core.bb) and UpdateEvent_Dimension_106
(Event_Scripts_Core.bb), in room units, the same space as the mesh. Blue: where you can land
(one at random). Red: SCP-106's start. Green: the two exits. No text on the image.
"""
import argparse
import os
import sys

from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from rmesh import read_rmesh  # noqa: E402

GAME = r"C:\Games\SCP - Containment Breach Ultimate Edition Reborn"
FLOOR_Y, CEIL_Y = 2574, 3300
BOX = (4000, 10300, -100, 3100)        # the labyrinth itself (x0, x1, z0, z1), room units

# Doors that only open with SCP-005 (KEY_005): (x, z, angle)
DOORS = [(5187, 2523, 180), (5521, 1641, 180), (9128, 2160, 180), (8523, 1728, 180),
         (9880, 1212, 180), (5299, 360, 90), (7807, 1259, 90), (8196, 1404, 90),
         (8143, 360, 90), (9709, 888, 90)]
# The event picks Objects[Rand(21, 24)] for you and Objects[25] for SCP-106.
SPAWNS = [(7211, 1566), (5261, 2700), (6835, 2378), (7925, 201)]
SCP106 = (8380, 2301)
# The two openings in the outer wall: (x, z, direction)
EXITS = [(10172, 1822, +1), (4164, 1643, -1)]


def wall_segments(tris):
    """Walls are vertical, so seen from above each triangle is a line: keep its two ends."""
    segs = []
    for t in tris:
        if not all(BOX[0] <= p[0] <= BOX[1] + 1300 and BOX[2] <= p[2] <= BOX[3] for p in t):
            continue
        ys = [p[1] for p in t]
        if min(ys) < FLOOR_Y - 30 or max(ys) > CEIL_Y or max(ys) - min(ys) < 100:
            continue                                        # floor, ceiling or other parts
        (ax, _, az), (bx, _, bz), (cx, _, cz) = t
        if abs((bx - ax) * (cz - az) - (cx - ax) * (bz - az)) > 2000:
            continue                                        # not vertical: a slope, skip
        pts = sorted({(round(p[0]), round(p[2])) for p in t})
        if len(pts) >= 2 and pts[0] != pts[-1]:
            segs.append((pts[0], pts[-1]))
    return segs


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--game", default=GAME)
    ap.add_argument("--out", default="pd_labyrinth.png")
    args = ap.parse_args()

    tris = read_rmesh(os.path.join(args.game, "GFX", "Map", "Room Parts", "dimension_106_3.rmesh"))
    segs = wall_segments(tris)

    pad = 110
    scale = 1400 / (BOX[1] - BOX[0])
    W = int((BOX[1] - BOX[0]) * scale) + 2 * pad
    H = int((BOX[3] - BOX[2]) * scale) + 2 * 40
    px = lambda x, z: (pad + (x - BOX[0]) * scale, 40 + (BOX[3] - z) * scale)

    bg, floor, wall, green = (24, 22, 20), (60, 52, 44), (225, 215, 200), (90, 220, 110)
    img = Image.new("RGB", (W, H), bg)
    d = ImageDraw.Draw(img)

    d.rectangle([px(4164, 3004), px(10172, 68)], fill=floor)
    for a, b in segs:
        d.line([px(*a), px(*b)], fill=wall, width=11)
    for x, z, ang in DOORS:                    # SCP-005 doors, drawn as wall (closed without it)
        h = 95
        a, b = ((x - h, z), (x + h, z)) if ang == 180 else ((x, z - h), (x, z + h))
        d.line([px(*a), px(*b)], fill=wall, width=11)

    for x, z, dx in EXITS:
        ex, ez = px(x, z)
        tip = ex + dx * 85
        d.line([(ex, ez), (tip - dx * 30, ez)], fill=green, width=14)
        d.polygon([(tip, ez), (tip - dx * 38, ez - 26), (tip - dx * 38, ez + 26)], fill=green)

    for x, z in SPAWNS:
        cx, cz = px(x, z)
        d.ellipse((cx - 15, cz - 15, cx + 15, cz + 15), fill=(60, 140, 255), outline="white", width=2)
    cx, cz = px(*SCP106)
    d.ellipse((cx - 15, cz - 15, cx + 15, cz + 15), fill=(220, 45, 40), outline="white", width=2)
    img.save(args.out)
    print(f"{len(segs)} wall pieces -> {args.out}")


if __name__ == "__main__":
    main()
