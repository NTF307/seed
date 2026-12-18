"""Top-down map of the pocket-dimension labyrinth that SCP-005's chamber sends you to (UER 2.2 Beta).

    python tools/pd_labyrinth_map.py [GAME_FOLDER] [OUT.png]

The labyrinth is part of GFX/Map/Room Parts/dimension_106_3.rmesh and never changes. Positions
below come from FillRoom (r_dimension_106, Map_Rooms_Core.bb) and UpdateEvent_Dimension_106
(Event_Scripts_Core.bb), in room units, the same space as the mesh.
"""
import math
import os
import sys

from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rmesh import read_rmesh  # noqa: E402

GAME = r"C:\Games\SCP - Containment Breach Ultimate Edition Reborn"
FLOOR_Y = (2500, 2700)                 # labyrinth floor height
CEIL_Y = 3400
AREA = (3000, 12000, -2000, 5500)      # x0, x1, z0, z1 searched for labyrinth geometry

# Doors that only open with SCP-005 (KEY_005): (x, z, angle)
DOORS = [(5187, 2523, 180), (5521, 1641, 180), (9128, 2160, 180), (8523, 1728, 180),
         (9880, 1212, 180), (5299, 360, 90), (7807, 1259, 90), (8196, 1404, 90),
         (8143, 360, 90), (9709, 888, 90)]
# The event picks Objects[Rand(21, 24)] for you and Objects[25] for SCP-106
# (FillRoom's comments call 21 the 106 spawn, but the event uses it for the player).
PLAYER_SPAWNS = {"A": (7211, 1566), "B": (5261, 2700), "C": (6835, 2378), "D": (7925, 201)}
SCP106_SPAWN = (8380, 2301)
# Getting this far from this point ends the labyrinth: you are sent back to SCP-005's chamber.
EXIT_CENTRE, EXIT_RADIUS = (7202, 1502), 3678


def main():
    game = sys.argv[1] if len(sys.argv) > 1 else GAME
    out = sys.argv[2] if len(sys.argv) > 2 else "pd_labyrinth.png"
    tris = read_rmesh(os.path.join(game, "GFX", "Map", "Room Parts", "dimension_106_3.rmesh"))

    x0, x1, z0, z1 = AREA
    inside = lambda p: x0 < p[0] < x1 and z0 < p[2] < z1
    floors, walls = [], []
    for t in tris:
        if not all(inside(p) for p in t):
            continue
        ys = [p[1] for p in t]
        if all(FLOOR_Y[0] <= y <= FLOOR_Y[1] for y in ys):
            floors.append(t)
        elif min(ys) >= FLOOR_Y[0] - 50 and max(ys) <= CEIL_Y and max(ys) - min(ys) > 100:
            walls.append(t)

    # fit the floor plus the exit circle
    pts = [p for t in floors for p in t]
    bx0 = min(min(p[0] for p in pts), EXIT_CENTRE[0] - EXIT_RADIUS) - 200
    bx1 = max(max(p[0] for p in pts), EXIT_CENTRE[0] + EXIT_RADIUS) + 200
    bz0 = min(min(p[2] for p in pts), EXIT_CENTRE[1] - EXIT_RADIUS) - 200
    bz1 = max(max(p[2] for p in pts), EXIT_CENTRE[1] + EXIT_RADIUS) + 200
    scale = 1600 / (bx1 - bx0)
    W, H = 1600, int((bz1 - bz0) * scale) + 90
    to_px = lambda x, z: ((x - bx0) * scale, (bz1 - z) * scale + 90)

    img = Image.new("RGB", (W, H), (18, 14, 12))
    d = ImageDraw.Draw(img)
    try:
        font = ImageFont.truetype("arial.ttf", 22)
        small = ImageFont.truetype("arial.ttf", 17)
    except OSError:
        font = small = ImageFont.load_default()

    cx, cz = to_px(*EXIT_CENTRE)
    r = EXIT_RADIUS * scale
    d.ellipse((cx - r, cz - r, cx + r, cz + r), outline=(70, 160, 90), width=3)
    for t in floors:
        d.polygon([to_px(p[0], p[2]) for p in t], fill=(92, 78, 64))
    for t in walls:
        for a, b in ((0, 1), (1, 2), (2, 0)):
            d.line([to_px(t[a][0], t[a][2]), to_px(t[b][0], t[b][2])], fill=(40, 30, 26), width=2)

    for x, z, ang in DOORS:
        px, pz = to_px(x, z)
        half = 100 * scale
        if ang == 180:      # door facing along z: drawn as a line along x
            d.line([(px - half, pz), (px + half, pz)], fill=(230, 200, 40), width=7)
        else:
            d.line([(px, pz - half), (px, pz + half)], fill=(230, 200, 40), width=7)
    for name, (x, z) in PLAYER_SPAWNS.items():
        px, pz = to_px(x, z)
        d.ellipse((px - 11, pz - 11, px + 11, pz + 11), fill=(70, 150, 255))
        d.text((px + 14, pz - 12), name, fill=(150, 200, 255), font=font)
    px, pz = to_px(*SCP106_SPAWN)
    d.ellipse((px - 12, pz - 12, px + 12, pz + 12), fill=(220, 50, 40))
    d.text((px + 15, pz - 12), "106", fill=(255, 120, 110), font=font)

    d.text((14, 10), "Pocket dimension labyrinth (SCP-005 trap)  -  UER 2.2 Beta, same in every game",
           fill=(235, 225, 210), font=font)
    d.text((14, 44), "Blue A-D: where you can land (random)   Red: SCP-106 starts here   "
           "Yellow: doors only SCP-005 opens   Green circle: get outside it to escape to SCP-005's room",
           fill=(200, 190, 175), font=small)
    img.save(out)
    print(f"{len(floors)} floor and {len(walls)} wall triangles -> {out}")


if __name__ == "__main__":
    main()
