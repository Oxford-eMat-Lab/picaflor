# Defects

[VBA: Functions.PointDefect, LineDefect, PlaneDefect; Doping.CalculateDoping, CalculateBGN;
Calculations.CalculateRecombination; Functions.Requires2D, Requires3D]

PC3S can place a **point**, a **line** and a **plane** of defect nodes in the box, each switched on by `defect_enable`
= (point, line, plane), each `"Enable"` or `"Disable"`. Defect nodes have an extra SRH recombination term and extra
band-gap narrowing; all three kinds share the same parameters:

| field | meaning | unit | default |
|---|---|---|---|
| `defect_tau_n_ns`, `defect_tau_p_ns` | lifetimes of the extra SRH term | ns | 1, 10 |
| `defect_bgn` | extra band-gap narrowing | eV | 0.1 |
| `defect_position` | ((x, y, z) of the point, of the line, of the plane), % of the box | % | ((50, 0, 50), (50, 100, 50), (50, 100, 100)) |
| `line_defect_direction` | axis of the line: `"Side"` (x), `"Face"` (y), `"Top"` (z) | — | `"Face"` |
| `plane_defect_direction` | normal of the plane: `"Side"` (x), `"Face"` (y), `"Top"` (z) | — | `"Side"` |

## Positions

Positions are percentages of the box: x% of W from x = 0, z% of H from the top (z = 0, the texture peaks), and y%
**from y = L** (the face of the pyramid tip), so that y% = 100·(L − y)/L. A position is rounded to the nearest node,
index = round(p·M/100) with banker's rounding.

| kind | direction | nodes |
|---|---|---|
| point | — | the node at (x, y, z) |
| line | Side | along x from x% = 0 to x%, at the given y and z |
| line | Face | along y from y% = 0 to y%, at the given x and z |
| line | Top | along z from z% = 0 to z%, at the given x and y |
| plane | Side | the plane x = x%, for y% ≤ y and z% ≤ z |
| plane | Face | the plane y = y%, for x% ≤ x and z% ≤ z |
| plane | Top | the plane z = z%, for x% ≤ x and y% ≤ y |

Nodes in the void are ignored. A defect makes the problem 2D or 3D even on a planar surface. A point always needs 3D. A line needs 3D unless it runs along y ("Face") across the whole box, in which case 2D is enough. A plane needs 2D unless it is a "Top" plane over the whole x and y extent; a "Face" plane, or a plane that does not span the whole y extent, needs 3D.

## Recombination

At a defect node a second mid-gap SRH term with the defect lifetimes is added to the volume recombination
({doc}`recombination`).

## Band-gap narrowing

The defect narrowing is split between the bands, but not simply as half each. PC3S's `CalculateDoping` calls
`CalculateBGN` twice; each call re-assigns the doping narrowing where the doping exceeds the onset and adds half the
defect narrowing to both bands. The result at a defect node, for each band:

| band's dopant density | narrowing of that band |
|---|---|
| ≤ onset | the full `defect_bgn` |
| > onset | the doping narrowing + `defect_bgn`/2 |

So in an undiffused wafer a defect node gets the full `defect_bgn` in both bands (2 × `defect_bgn` in the gap). picaflor-s
reproduces this; it was found by comparing with PC3S in Excel, and picaflor 1.0.0's PC3S port was corrected the same way
({doc}`faithful`).

## Use

Defects represent a localised recombination site — a dislocation, a grain boundary, a scratch, a pinhole in the
passivation — in the near-surface region. The lifetimes are those **inside** the defect nodes, so the effect scales
with the node volume: refine the grid and the defect shrinks. Compare results at fixed physical size, not at fixed
lifetime, when changing the resolution.
