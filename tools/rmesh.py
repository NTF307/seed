"""Reads the visible geometry of an SCP:CB .rmesh room file (same layout as LoadRMesh in
UER's Map_Core.bb). Returns a list of triangles, each three (x, y, z) points in room units."""
import struct


def read_rmesh(path):
    with open(path, "rb") as f:
        data = f.read()
    pos = 0

    def take(fmt):
        nonlocal pos
        vals = struct.unpack_from("<" + fmt, data, pos)
        pos += struct.calcsize("<" + fmt)
        return vals

    def string():
        nonlocal pos
        (n,) = take("i")
        s = data[pos:pos + n].decode("latin-1")
        pos += n
        return s

    kind = string()
    if kind not in ("RoomMesh", "RoomMesh2"):
        raise ValueError(f"{path} is not a RoomMesh file ({kind!r})")
    version = 2 if kind == "RoomMesh2" else 1
    tris = []
    (meshes,) = take("i")
    for _ in range(meshes):
        for _ in range(2):                       # lightmap and texture layers
            (flag,) = take("B")
            if flag:
                string()
        (nverts,) = take("i")
        verts = []
        for _ in range(nverts):
            x, y, z = take("fff")
            take("ffff")                         # two sets of texture coords
            take("BBB")                          # vertex colour
            if version == 2:
                take("fff")                      # normal
            verts.append((x, y, z))
        (npolys,) = take("i")
        for _ in range(npolys):
            a, b, c = take("iii")
            tris.append((verts[a], verts[b], verts[c]))
    return tris
