"""
Signed-distance modelling for the clay characters, in plain NumPy.

Shapes are distance functions of an (N, 3) array of points (negative
inside). They are combined with smooth unions (smin), which melt parts into
each other the way clay pressed together does, then turned into a quad mesh
with surface nets. Nothing here needs Blender, scikit-image or SciPy.

    P = grid.points()
    d = smin(sphere(P, (0, 0, 1), 0.1), capsule(P, a, b, 0.05), 0.03)
    verts, quads = surface_nets(d.reshape(grid.shape), grid.origin, grid.step)
"""

import numpy as np


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def vec(v):
    return np.asarray(v, dtype=np.float32)


def length(v):
    return np.sqrt(np.einsum("...i,...i->...", v, v))


def clamp(x, lo, hi):
    return np.minimum(np.maximum(x, lo), hi)


def smoothstep(e0, e1, x):
    t = clamp((x - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def normalize(v):
    v = vec(v)
    return v / np.linalg.norm(v)


# ---------------------------------------------------------------------------
# Primitives (P: (N, 3) points)
# ---------------------------------------------------------------------------
def sphere(P, c, r):
    return length(P - vec(c)) - r


def ellipsoid(P, c, r):
    """Good-enough distance to an axis-aligned ellipsoid with radii r."""
    q = (P - vec(c)) / vec(r)
    k0 = length(q)
    k1 = length(q / vec(r))
    return k0 * (k0 - 1.0) / np.maximum(k1, 1e-9)


def ellipsoid_frame(P, c, r, axes):
    """Ellipsoid with its radii along the given orthonormal axes (3x3 rows)."""
    q = (P - vec(c)) @ vec(axes).T
    return ellipsoid(q, (0, 0, 0), r)


def capsule(P, a, b, r):
    a, b = vec(a), vec(b)
    pa, ba = P - a, b - a
    t = clamp((pa @ ba) / float(ba @ ba), 0.0, 1.0)
    return length(pa - t[:, None] * ba) - r


def round_cone(P, a, b, r1, r2):
    """A capsule whose radius goes from r1 at a to r2 at b."""
    a, b = vec(a), vec(b)
    pa, ba = P - a, b - a
    t = clamp((pa @ ba) / float(ba @ ba), 0.0, 1.0)
    return length(pa - t[:, None] * ba) - (r1 + (r2 - r1) * t)


def box(P, c, half, rounding=0.0, axes=None):
    """Rounded box; `axes` (3x3 rows) turns it."""
    q = P - vec(c)
    if axes is not None:
        q = q @ vec(axes).T
    q = np.abs(q) - (vec(half) - rounding)
    outside = length(np.maximum(q, 0.0))
    inside = np.minimum(np.max(q, axis=1), 0.0)
    return outside + inside - rounding


def chain(P, points, radii, k=0.0):
    """Round cones through a list of points (a tapering tube)."""
    d = None
    for (a, b), (r1, r2) in zip(zip(points, points[1:]), zip(radii, radii[1:])):
        e = round_cone(P, a, b, r1, r2)
        d = e if d is None else (smin(d, e, k) if k else np.minimum(d, e))
    return d


# ---------------------------------------------------------------------------
# Combining
# ---------------------------------------------------------------------------
def smin(a, b, k):
    """Smooth union: blends the two shapes over a distance of about k."""
    if k <= 0:
        return np.minimum(a, b)
    h = clamp(0.5 + 0.5 * (b - a) / k, 0.0, 1.0)
    return b + (a - b) * h - k * h * (1.0 - h)


def smax(a, b, k):
    """Smooth intersection."""
    return -smin(-a, -b, k)


def ssub(a, b, k):
    """a with b carved away, smoothly."""
    return smax(a, -b, k)


def union(*ds, k=0.0):
    d = ds[0]
    for e in ds[1:]:
        d = smin(d, e, k)
    return d


# ---------------------------------------------------------------------------
# Grids and meshing
# ---------------------------------------------------------------------------
class Grid:
    def __init__(self, lo, hi, step):
        self.step = float(step)
        self.origin = vec(lo)
        self.shape = tuple(int(np.ceil((h - l) / step)) + 1 for l, h in zip(lo, hi))

    def points(self):
        axes = [self.origin[i] + np.arange(n, dtype=np.float32) * self.step for i, n in enumerate(self.shape)]
        X, Y, Z = np.meshgrid(*axes, indexing="ij")
        return np.stack([X.ravel(), Y.ravel(), Z.ravel()], axis=1)


def mesh_sdf(fn, lo, hi, step):
    """Evaluate fn on a grid and mesh its zero surface."""
    g = Grid(lo, hi, step)
    d = fn(g.points()).reshape(g.shape)
    return surface_nets(d, g.origin, g.step)


def surface_nets(F, origin, step):
    """Quad mesh of the zero surface of the sampled field F (negative
    inside). One vertex per cell that the surface crosses, placed at the
    average of the edge crossings; one quad per grid edge that crosses."""
    F = np.asarray(F, dtype=np.float32)
    nx, ny, nz = F.shape
    inside = F < 0
    corners = [(i, j, k) for i in (0, 1) for j in (0, 1) for k in (0, 1)]
    edges = [(a, b) for a in range(8) for b in range(a + 1, 8)
             if sum(abs(corners[a][t] - corners[b][t]) for t in range(3)) == 1]
    cs = (nx - 1, ny - 1, nz - 1)

    def corner(c):
        i, j, k = c
        return F[i:i + cs[0], j:j + cs[1], k:k + cs[2]]

    vals = [corner(c) for c in corners]
    total = np.zeros(cs + (3,), np.float32)
    count = np.zeros(cs, np.float32)
    for a, b in edges:
        fa, fb = vals[a], vals[b]
        cross = (fa < 0) != (fb < 0)
        if not cross.any():
            continue
        t = np.where(cross, fa / np.where(cross, fa - fb, 1.0), 0.0)
        pa, pb = vec(corners[a]), vec(corners[b])
        pos = pa + t[..., None] * (pb - pa)
        total += np.where(cross[..., None], pos, 0.0)
        count += cross
    has = count > 0
    idx = -np.ones(cs, np.int64)
    idx[has] = np.arange(int(has.sum()))
    cell = np.argwhere(has).astype(np.float32)
    verts = (cell + total[has] / count[has][:, None]) * step + origin

    quads = []
    # edges along x: the four cells around grid edge (i, j, k)-(i+1, j, k)
    for axis in range(3):
        sl0 = [slice(0, n) for n in F.shape]
        sl1 = list(sl0)
        sl0[axis] = slice(0, F.shape[axis] - 1)
        sl1[axis] = slice(1, F.shape[axis])
        a, b = inside[tuple(sl0)], inside[tuple(sl1)]
        flip = a & ~b
        cross = a != b
        u, v = [ax for ax in range(3) if ax != axis]
        # the edge must have cells on all four sides
        mask = cross.copy()
        lo = [slice(None)] * 3
        lo[u] = slice(0, 1)
        mask[tuple(lo)] = False
        lo = [slice(None)] * 3
        lo[v] = slice(0, 1)
        mask[tuple(lo)] = False
        hi_u = [slice(None)] * 3
        hi_u[u] = slice(F.shape[u] - 1, None)
        mask[tuple(hi_u)] = False
        hi_v = [slice(None)] * 3
        hi_v[v] = slice(F.shape[v] - 1, None)
        mask[tuple(hi_v)] = False
        e = np.argwhere(mask)
        if not len(e):
            continue
        f = flip[tuple(e.T)]

        def cid(du, dv):
            c = e.copy()
            c[:, u] -= du
            c[:, v] -= dv
            return idx[tuple(c.T)]

        q = np.stack([cid(1, 1), cid(0, 1), cid(0, 0), cid(1, 0)], axis=1)
        if axis == 1:
            f = ~f
        q[f] = q[f][:, ::-1]
        quads.append(q)
    quads = np.concatenate(quads) if quads else np.zeros((0, 4), np.int64)
    quads = quads[(quads >= 0).all(axis=1)][:, ::-1]      # outward-facing
    return verts, np.ascontiguousarray(quads)


def smooth(verts, quads, iterations=2, factor=0.5):
    """Taubin smoothing (shrink-free) of a quad mesh."""
    n = len(verts)
    e = np.concatenate([quads[:, [0, 1]], quads[:, [1, 2]], quads[:, [2, 3]], quads[:, [3, 0]]])
    e = np.concatenate([e, e[:, ::-1]])
    deg = np.bincount(e[:, 0], minlength=n).astype(np.float32)
    deg[deg == 0] = 1
    v = verts.copy()
    for _ in range(iterations):
        for lam in (factor, -factor * 1.04):
            avg = np.zeros_like(v)
            np.add.at(avg, e[:, 0], v[e[:, 1]])
            v = v + lam * (avg / deg[:, None] - v)
    return v
