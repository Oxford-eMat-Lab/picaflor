# Geometry and grid

[VBA: GlobalVariables.InitializeAll; Calculations.CalculateTexture; Functions.VolumeFraction, VolumeAverage,
SurfaceAverage, Requires2D, Requires3D]

## The box

The solution box holds the smallest symmetric piece of the texture, above a planar base of thickness b
(`base_height_um`). Its side faces are mirror planes.

| texture | box | dimensions |
|---|---|---|
| Planar | a slab | 1D, unless defects or Lateral mode need 2D/3D |
| Grooves | half a V-groove | 2D |
| Pyramids | a quarter of an upright pyramid; the tip at x = 0, y = L | 3D |
| Inverted | a quarter of an inverted pyramid; the ridges along x = 0 and y = 0, the pit at x = W, y = L | 3D |

A texture with zero angle or zero depth is planar whatever `texture_type` says. **Dimensions**: 2D is needed for any
texture, for Lateral mode, and for some defects; 3D for pyramids (upright or inverted) and for some defects
({doc}`defects`).

```{figure} ../../_static/figures/picaflor_s_box.svg
:name: fig-picaflor_s-box
:alt: Two panels. (a) The box of a V-groove texture in x and z: 13 by 21 nodes; nodes above the facet are void, the first solid node of each column is a surface node, and the facet runs along the diagonals of the grid cells. (b) An upright pyramid: the index of the first solid node in z for each of 13 by 13 columns, zero at the tip at x equal to 0, y equal to L.
:width: 100%

The box of picaflor-s (computed from the solver's own arrays; picaflor-s's example device with a z resolution of 20). (a) Grooves:
13 × 21 nodes in x and z; the facet runs along the diagonals of the grid cells, and the first solid node of each column is
its surface node. (b) An upright pyramid: the first solid node in z of each of the 13 × 13 columns, with the tip at
x = 0, y = L.
```

## Node counts and spacing

Let M be the number of node intervals in z: `resolution`, or "Max" = 100, 80, 60 in 1D, 2D, 3D. For a texture of
depth d and facet angle θ:

$$M_x = M_y = \mathrm{round}\!\left(\frac{M\,d}{d + b}\right),\qquad W = L = \frac{d}{\tan\theta},\qquad
H = \frac{M}{M_x}\,d,$$

with Excel's rounding (half away from zero). Then Δx = W/M_x, Δz = H/M, so Δz = Δx·tan θ: a facet runs exactly
along the diagonal of the grid cells. H is close to, not exactly, d + b. For a planar surface W = L = H = b and
M_x = M_y = round(M/2). In 1D M_x = 1 and in 2D M_y = 1, and the corresponding k² = 1/Δ² terms of the difference
operator are set to zero.

## The textured surface

For each column (i, j) the first solid node k_s(i, j) is the surface node; nodes above it are void (inactive). The
surface depth is

| texture | z_s(i, j) (0-based i, j) |
|---|---|
| Grooves | i·Δx·tan θ |
| Pyramids | i·Δx·tan θ if j > M_y − i, else (M_y − j)·Δy·tan θ |
| Inverted | i·Δx·tan θ if j > i, else j·Δy·tan θ (that is, tan θ·Δ·min(i, j)) |

capped at H, and k_s = round(round(z_s/Δz, 1)) with VBA's banker's rounding.

## Volume fractions of surface nodes

A surface node's control volume is cut by the facets. Its **volume fraction** f_v scales its generation,
recombination and charge, and its neighbours inside the void are replaced by the node itself (no flux into the void):

| texture | f_v |
|---|---|
| Planar | 1/2 |
| Grooves | 1/2; 1/4 at the peak (i = 0); 3/4 at the valley (i = M_x) |
| Pyramids | 1/2 on the facets; 1/3 on the (convex) edge between facets; 3/4 along the valley edges; 2/3 at the valley corner; 1/6 at the tip |
| Inverted | 1/2 on the facets; 2/3 on the (concave) edge between facets; 1/4 along the ridges; 1/3 at the ridge corner; 5/6 at the pit |

The surface itself (the facet area per projected area) is 1/cos θ.

## Averages

**Volume average** (used for every total): a trapezoid rule over the box, with weight 1 inside, f_v at surface
nodes, halved on the x and y faces and on the bottom face, divided by M_x·M_y·M:

$$\langle v\rangle = \frac{1}{M_x M_y M}\sum_{ijk} w_{ijk}\,v_{ijk},\qquad \text{total per projected area} =
\langle v\rangle\,H.$$

**Surface average**: a trapezoid rule over the (i, j) surface nodes, halved on the edges, divided by M_x·M_y. A
surface rate R_s per facet area becomes ⟨R_s⟩/cos θ per projected area.
