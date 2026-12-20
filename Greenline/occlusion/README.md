# Ambient occlusion for Greenline

The light baker calls this sampler while assembling the local Process F12 BSP. It adds short-range shading to ramps, panel joints, doors and handrail feet. TF2 reads the baked lightmaps directly. The playable profile has no runtime dependency on this folder.

## Integrating the sampler

Given the arrays from `sun.project()`, use

```python
from occlusion.trace import sample

ao = sample(s, P, s.nrm[F], face_ids=F, props=True, rays=64)
colors *= (1. - .42 * np.minimum(ao, .66))[:, None]
```

Use the multiplier above as a starting point for linear RGB. A value of 0 means no nearby occluder. The value reaches 1 only when all directions are blocked at the receiver. Positions and normals use canonical RED coordinates on both teams. Passing the face indices projects fringe luxels onto the nearest point of the convex receiver, with a small inset to prevent sampling across a wall.

The native Rust sampler builds a surface-area weighted hierarchy from the original visible opaque brush faces. It sends a deterministic golden-angle pattern of cosine-weighted rays into the outward hemisphere and uses only the nearest occluder on each ray. The default radius is 100 Hammer units with smooth attenuation. The optional prop pass adds the local Greenline railings, lamp housings, signs, service fixtures and garden frame. Glass, grilles, leaves, screen effects and movable doors do not occlude.

## Local verification

From the Greenline source directory, run

```powershell
& .\kit\python-portable\python.exe -B .\occlusion\test_trace.py
& .\kit\python-portable\python.exe -B .\occlusion\trace.py 1500000
```

The tests cover flat walls and ceilings against analytic integrals, nearest-hit ordering, deterministic worker splitting, double-precision triangle intersections and edge-luxel correction. The second command benchmarks the room brush geometry. The first run compiles the helper with the local x64 Rust toolchain if needed.

`gl_trace.dll` and `ao_cache.bin` are generated on the local workstation. Both can be removed between builds. The cache key includes the scene triangles, receiver arrays, sampling settings and Rust source. It stores one recent float32 result for repeated lighting adjustments.
