"""Simple top-down map of the pocket-dimension labyrinth that SCP-005's chamber sends you to.

    python tools/pd_labyrinth_map.py [--game GAME_FOLDER] [--out OUT.png] [--seed SEED [--version N]]

The labyrinth is part of GFX/Map/Room Parts/dimension_106_3.rmesh and never changes. Positions
come from FillRoom (r_dimension_106, Map_Rooms_Core.bb) and UpdateEvent_Dimension_106
(Event_Scripts_Core.bb), in room units, the same space as the mesh. With --seed, the title says
whether that seed has the SCP-005 trap at all.
"""
import argparse
import os
import sys

from PIL import Image, ImageDraw, ImageFont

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
SPAWNS = {"A": (7211, 1566), "B": (5261, 2700), "C": (6835, 2378), "D": (7925, 201)}
SCP106 = (8380, 2301)
# The two openings in the outer wall: (label, x, z, direction)
EXITS = [("EXIT", 10172, 1822, +1), ("EXIT", 4164, 1643, -1)]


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
    ap.add_argument("--seed", help="say whether this seed has the SCP-005 trap")
    ap.add_argument("--version", type=int, default=2)
    args = ap.parse_args()

    tris = read_rmesh(os.path.join(args.game, "GFX", "Map", "Room Parts", "dimension_106_3.rmesh"))
    segs = wall_segments(tris)

    pad, top = 140, 120 if args.seed else 80
    scale = 1400 / (BOX[1] - BOX[0])
    W = int((BOX[1] - BOX[0]) * scale) + 2 * pad
    H = int((BOX[3] - BOX[2]) * scale) + top + 70
    px = lambda x, z: (pad + (x - BOX[0]) * scale, top + (BOX[3] - z) * scale)

    bg, floor, wall = (24, 22, 20), (60, 52, 44), (225, 215, 200)
    img = Image.new("RGB", (W, H), bg)
    d = ImageDraw.Draw(img)
    try:
        big, mid, small = (ImageFont.truetype("arialbd.ttf", 30), ImageFont.truetype("arialbd.ttf", 22),
                           ImageFont.truetype("arial.ttf", 18))
    except OSError:
        big = mid = small = ImageFont.load_default()

    d.rectangle([px(4164, 3004), px(10172, 68)], fill=floor)
    for a, b in segs:
        d.line([px(*a), px(*b)], fill=wall, width=11)
    for x, z, ang in DOORS:                               # closed unless you carry SCP-005
        h = 95
        a, b = ((x - h, z), (x + h, z)) if ang == 180 else ((x, z - h), (x, z + h))
        d.line([px(*a), px(*b)], fill=floor, width=13)
        d.line([px(*a), px(*b)], fill=(230, 190, 40), width=7)

    for label, x, z, dx in EXITS:
        ex, ez = px(x, z)
        tip = ex + dx * 75
        d.polygon([(tip, ez), (tip - dx * 34, ez - 22), (tip - dx * 34, ez + 22)], fill=(90, 220, 110))
        d.line([(ex, ez), (tip - dx * 30, ez)], fill=(90, 220, 110), width=12)
        tw = d.textlength(label, font=mid)
        d.text((tip + (10 if dx > 0 else -10 - tw), ez - 13), label, fill=(90, 220, 110), font=mid)

    for name, (x, z) in SPAWNS.items():
        cx, cz = px(x, z)
        d.ellipse((cx - 17, cz - 17, cx + 17, cz + 17), fill=(60, 140, 255), outline="white", width=2)
        d.text((cx, cz), name, fill="white", font=mid, anchor="mm")
    cx, cz = px(*SCP106)
    d.ellipse((cx - 17, cz - 17, cx + 17, cz + 17), fill=(220, 45, 40), outline="white", width=2)
    d.text((cx + 24, cz), "106", fill=(255, 120, 110), font=mid, anchor="lm")

    y = 16
    if args.seed:
        sys.path.insert(0, os.path.dirname(HERE))
        from seedfinder import Layout
        lay = Layout(args.seed, version=args.version)
        if lay.scp005 == 1:
            steps = lay.distances(lay.rooms["cont1_173"])[lay.rooms["cont1_005"]]
            msg = f'Seed "{args.seed}": SCP-005 trap ON  (005\'s chamber is {steps} rooms from the start)'
        else:
            msg = f'Seed "{args.seed}": no SCP-005 trap on this seed, you can\'t get here'
        d.text((pad, y), msg, fill=(255, 210, 90), font=big)
        y += 44
    d.text((pad, y), "SCP-005 labyrinth (pocket dimension)", fill="white", font=big)
    leg = "A-D  you land on one at random      106  starts here      yellow  doors only SCP-005 opens"
    d.text((pad, H - 45), leg, fill=(200, 195, 185), font=small)
    img.save(args.out)
    print(f"{len(segs)} wall pieces -> {args.out}")


if __name__ == "__main__":
    main()
