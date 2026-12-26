# Reskinning Process F12

A field guide for the next artist or agent taking over [Greenline](README.md). It covers the **v2.0.2** tools and the decisions behind the map. All the photographs are from TF2. The Chinatown sections are a proposal you can build on a branch.

**Start with one playable view.** Open [the flank hall in stock and Greenline](https://volty13.github.io/greenline/#view/flankbay/stock). Slide across the end wall. The opening, tree, bench and room are visual additions. A soldier still hits the same wall. That constraint is the foundation of this project.

| The seating bay through the glass | The same view in Process F12 |
| --- | --- |
| [![Bench, tree and sunlight behind the three panes](site/thumbs/flankbay.webp)](site/shots/flankbay.webp) | [![Stock end wall of the flank hall](site/shots/flankbay-stock.webp)](site/shots/flankbay-stock.webp) |

[Project constraints](#what-to-preserve) · [Chinatown art direction](#a-chinatown-art-direction) · [Setup](#prepare-a-working-copy) · [Find a face](#find-the-surface-you-are-looking-at) · [First repaint](#try-a-small-repaint) · [Tea shop](#build-a-tea-shop-in-the-flank-hall) · [Source index](#where-to-edit) · [Visual fixes](#diagnose-a-bad-frame) · [Testing](#prove-the-change-in-tf2) · [Handoff](#leave-a-reproducible-handoff)

## What to preserve

The use case is filming existing matches and playing locally. A map that photographs well and moves a wall will make a recorded jump or rocket look wrong. Keep a stock installation for online play and a separate local profile for the film version. Leave the filename **`cp_process_f12.bsp`** intact inside that profile.

- Work on the exact Process F12 revision 106 input. [The reader](Greenline/kit/source_map.py) opens the compiled BSP. The build reuses its geometry, spatial partitions, entities and indices. A decompile and full Hammer rebuild would invalidate many of those references.
- Keep player and projectile collision, ramps, clips, doors, pickups, triggers, team ownership, moving model origins and the ordering used by demos. Keep the existing solid props. Fit new non-solid details inside the old silhouette, behind a boundary or completely outside play. If a decorative opening looks traversable, add convincing glass and a sill.
- Separate a surface's material, a decal or overlay on top, a static model, a moving model and an effect. They can look like one object in a screenshot. Hiding a logo can leave its billboard, support, shadow or reflection behind.
- The release is **one packed BSP**. Models, textures and material definitions travel in it. The launcher, HUD, graphics preset and local recording folders belong to the viewing setup. Test the map without relying on loose development files.
- Keep private demos, local preferences, Steam files, compiler tools, third-party mods and the original map out of commits. Use original artwork and check redistribution terms for anything you add.

## A Chinatown art direction

Pick a place and an hour before picking textures. One workable brief is **a small tea district on a clear late afternoon**. A pale stone route crosses an open market and leads under timber galleries to a covered hall. Cool shadows distinguish the lane from sunlit plaster. A few occupied rooms give the place a reason to exist. Start with the existing sun direction so you can judge the materials first.

| Role | Starting swatch | Where to spend it |
| --- | --- | --- |
| Sunlit lime plaster | `#E6DCC7` | Quiet upper walls, a light backdrop behind player silhouettes |
| Weathered granite | `#8A8980` | Stair nosings, sill blocks and the main walking surface |
| Oiled timber | `#784835` | Posts that reach a beam, frames that meet a sill, one shop counter |
| Celadon glaze | `#748D79` | A tile course, a pot or a teacup near the camera |
| Lacquer | `#A13E30` | One recessed entrance or a small shop seal, away from team signals |
| Warm paper | `#FFDF9F` | One shaded lamp over the counter with a matching pool of light |

These swatches are starting albedos. Check the lit result in TF2. Reserve the clearest reds and blues for team information. A wall of red lanterns makes a BLU route difficult to read.

| Area | Visual idea | Preserve in motion |
| --- | --- | --- |
| Mid | Open market court, pale paving, restrained eaves, one mature tree beyond the fence | Freight silhouettes, jump edges, sky gaps and the contrast around the point |
| Second | Delivery street with stone curbs meeting the two ramps, a tea warehouse above | The fork, high ground, capture perimeter and a modest team marker |
| IT and flank | Glazed tea counter, one projecting sign on a bracket, warm shelves set back from the glass | Sightline through the doorway and a clear turn toward mid |
| Lobby and sewers | A framed garden court, then a cooler stone channel with service pipes | The bright exit, floor changes and recognizable routes |
| Last and spawn | A tall covered hall with a clerestory, lattice and a quieter back office | Tall central landmark, holograms, exits and resupply cues |

Start with one shop whose counter, door, sign and lamp all belong to the same building. Give a projecting sign thickness, a back, mounting hardware, clearance and a shadow. Use real, context-appropriate Chinese lettering and have a fluent reader check it before release. Leave a blank panel while the wording is undecided. Avoid repeating a decorative sign on every empty wall.

Greenline's best rooms share a level of finish while keeping different identities. Borrow the **depth** of [mid](https://volty13.github.io/greenline/#view/mid), the **framing** of [the maple court](https://volty13.github.io/greenline/#view/courtred) and the **continuous joinery** of [Last](https://volty13.github.io/greenline/#view/lastcheck). A corridor can achieve all three with a single good window.

## Prepare a working copy

Start on a fresh branch or in a spare clone. The generators write into tracked asset folders. Ignored build products survive a Git branch change and can carry an old theme into your next bake. A short local path works well with the Source tools.

Use **Windows x64**, PowerShell, an installed copy of TF2 with `bin\x64\bspzip.exe` and `bin\x64\studiomdl.exe`, and Rust with the MSVC toolchain, Visual Studio C++ Build Tools and a Windows SDK. The [bootstrap script](Greenline/prepare.ps1) prepares the pinned portable Python environment. The optional profile adds mastercomfig Ultra and LightHUD. The existing map pipeline needs neither a VMF nor a running Hammer session.

Run this from the repository root. Set the example drive and path to your own TF2 installation. Keep this shell open for the later snippets.

```powershell
Set-Location -LiteralPath .\Greenline
$env:PROCESS_TF_HOME = 'T:\SteamLibrary\steamapps\common\Team Fortress 2'
$stock = Join-Path $env:PROCESS_TF_HOME 'tf\download\maps\cp_process_f12.bsp'
$expected = 'cebe58a8014d26498b4a7eee49f6ed33372aa115131488d96b2ca8364d2a64f9'
if ((Get-FileHash -LiteralPath $stock -Algorithm SHA256).Hash -ne $expected) {
    throw 'This checkout needs stock Process F12 revision 106'
}
.\prepare.ps1
$py = (Resolve-Path .\kit\python-portable\python.exe).Path
New-Item -ItemType Directory -Force -Path .\build\inputs, .\build\passages | Out-Null
Copy-Item -LiteralPath $stock -Destination .\build\passages\stock.bsp
```

Use `.\prepare.ps1 -WithProfile` if you plan to take engine captures. Run each build command individually. Stop at the first nonzero `$LASTEXITCODE`. A later pack command can otherwise pick up yesterday's BSP.

### Follow the build in order

Run the [full build recipe](Greenline/README.md#assemble-the-map-from-source) once unchanged. Save a known-good packed copy and two or three matching reference frames **outside the generated destinations**. The first run takes longer than an iteration. The raw maps, temporary lighting pages, model compilation and photos take much more disk space than the download.

| Stage | Reads | Writes and next dependency |
| --- | --- | --- |
| [Last](Greenline/assemble.py) | Stock map and Last packages | `build/cp_process_f12.bsp`. Pack it, then save `packsize/cp_process_f12.bsp` as `build/inputs/last.bsp` before mid reuses both paths. |
| [Mid](Greenline/middle.py) | Stock map and the saved Last BSP | `build/cp_process_f12.bsp`. Keep this **raw** file for the corridors. The mid-only pack goes into `packsize/`. |
| [Corridors and spawns](Greenline/corridors.py) | Raw mid and stock reference | `build/passages/cp_process_f12.bsp`. Pack with `--passages` to feed the yards. |
| [Second and final integration](Greenline/yards.py) | `build/passages/packed/cp_process_f12.bsp` and stock reference | `build/second/cp_process_f12.bsp`. Pack with `--second` for the final **`build/second/packed/cp_process_f12.bsp`**. |

Keeping Greenline's Last? The build recipe supplies a pinned **v1.0.0** Last seed. For a new Last, replace that download step with these commands after setup.

```powershell
& $py -B .\assemble.py
& $py -B .\packsize\pack.py
Copy-Item -LiteralPath .\packsize\cp_process_f12.bsp -Destination .\build\inputs\last.bsp
```

Rebuild from the **earliest changed stage** through every consumer. An edit to the flank bay starts at corridors. An edit to mid terrain starts at mid. An edit to a shared sun function can affect all four stages. If you have only changed a material generator, run it first. The builders often read its previously exported VTF or compiled model directly. The packer compresses and validates the result. It cannot infer which artwork you changed.

## Find the surface you are looking at

Copy a camera from the [showcase](https://volty13.github.io/greenline/) or record `getpos_exact` in local TF2. Save the map version, team, class, view angle and whether dynamic models were visible. Before painting, identify the receiver in the stock map.

Here is a read-only survey you can paste into the same PowerShell window. It works before the first bake.

```powershell
@'
from pathlib import Path
import sys
sys.path[:0] = [str(Path.cwd()), str(Path.cwd() / 'kit')]
from room import Atlas, VMap
from secondpoint import point

s = Atlas(VMap())
ids = sorted(i for i, key in point.select(s).items() if key == 'sq_pad')
print(len(ids), 'deck faces')
assert {1232, 1267}.issubset(ids)
s.rows([1232, 1267])
for i in (1232, 1267):
    print(i, s.typ[i], s.model[i], s.c[i], s.v.mats[i])
    print(s.xyz[i])
'@ | & $py -B -
```

On revision 106 this selects **54 deck faces**. The two large horizontal ones are **1232** at `(-1664, -2176, 768)` and **1267** at `(1664, 2176, 768)`. They look equivalent in play, yet stock uses `metal/imetal002` on one and `metal/imetal001` on the other. A global texture replacement would miss half the job and could repaint unrelated rooms.

Read [Atlas](Greenline/room.py) before writing another selector.

- `s.xyz[i]` contains vertices with the brush entity's pivot added. `s.c[i]` is the midpoint of the world bounding box. For a triangular wall cut that point can be outside the visible polygon.
- `s.ct`, `s.low`, `s.high` and `s.nrm` express both sides in a shared RED coordinate system. The symmetric transform is **(−x, −y, z)**, a half turn. Keep a separate world-space position for sun tests, camera poses and readable lettering.
- `s.model` and `s.typ` distinguish the world from brush entities. `s.ids` is a Last selection. To search the entire map, iterate `range(len(s.v.faces))` or build a mask and pass explicit indices to `s.rows`.
- Select by bounds, facing, owner and existing material together. Print the result, inspect both sides and assert the expected count or IDs. Check for nearby trim, overlay receivers and moving parts. Write the exception beside the measurement that justifies it.

## Try a small repaint

Do this after the unmodified corridor build. In [secondpoint/paint.py](Greenline/secondpoint/paint.py), find `blade(x,z,front=False)`. Replace the single line `a=mix(ALLOY,WHITE,sm(1.,3.,border))` with the two lines below at the same indentation.

```python
    face = (230, 220, 199) if front else WHITE
    a = mix(ALLOY, face, sm(1., 3., border))
```

```powershell
& $py -B .\secondpoint\paint.py
& $py -B .\secondpoint\verify.py
git diff --stat -- secondpoint
```

The fronts of both `02` barriers should warm toward ivory. The back should retain its old enamel, the stencil stays centered and the team rule keeps its color. Look for `sq_front_red.vtf` and `sq_front_blu.vtf` in the material changes. The generator also rewrites other point resources. Investigate unrelated changes before staging. [The barrier check](Greenline/secondpoint/verify.py) measures the painted pixels including their bounds. Keep it passing for this exercise. If the design later replaces the numerals, replace that specific visual test with a check for the new artwork.

Finish with [the second-point build commands](Greenline/README.md#4-add-both-second-points). Revisit [the RED barrier](https://volty13.github.io/greenline/#view/padredsecond/stock) from the point and from the lane. This is a useful first commit because each affected surface has a clear expected result.

## Build a tea shop in the flank hall

This proposed Chinatown room uses the same opening as the photograph at the top. You can prototype it without moving a single gameplay brush. Build through mid and put the stock reference in place first.

### 1. Lock the camera and footprint

Save the [flank bay view](https://volty13.github.io/greenline/#view/flankbay) and [reverse approach](https://volty13.github.io/greenline/#view/flankgarden). The [route](Greenline/qa/passgarden.txt) includes both. Use the same class and field of view on each pass.

```text
flankbay      setpos_exact -3228 -2502 590; setang -2 163 0
flankgarden   setpos_exact 3040 2405 619; setang -1 7 0
```

[The assembly](Greenline/passflank/build.py) handles wall faces **6026** and **10909**. On RED the wall is at X = 3456. Its pane is two units behind it at X = 3458, from Y = 2338 to 2558 and Z = 602 to 738. Local coordinates **(u, depth, h)** become **(3456 + depth, 2576 − u, 576 + h)**. Use that transform to lay out props on paper. A point at `(128, 80, 36)` lands at `(3536, 2448, 612)`, centered behind the glazing. The BLU equivalent is `(-3536, -2448, 612)`.

Keep the shared pivot six units inside the hall. The room extends beyond the visible pane, and all three models need the hall's visibility leaves. Keeping the original backing collision prevents a change to the rollout. Avoid hiding adjoining faces to fix a gap in the new room.

### 2. Establish the materials, then the silhouette

For a small first pass change the `WOOD` entry in `base()` in [surfaces.py](Greenline/passflank/surfaces.py) from `[226,196,154]` to `[171,118,78]`. That darkens the wood palette on the bench and door. The separate grain artwork has its own function. Recompile before inspecting.

```powershell
& $py -B .\passflank\build.py
& $py -B .\passflank\check.py
```

The check renders the exported geometry from several angles and tests eight viewpoints for gaps through the glass. Its images are in `build/passages/flank/alcove/`. These are geometry previews. Engine lighting and reflections still need a TF2 check.

Now work in [alcove.py](Greenline/passflank/alcove.py). Start with `room()`, `bench()`, `fig()` and the calls in `interior()`. Keep the opaque frame, glass and interior separate. A useful first layout is a low timber counter occupying part of the middle distance, a tea tray, three canisters against a darker back wall and one branch that overlaps the light. Leave an empty pane. A side-on view should show space between the counter and shelves. At the doorway the player should first read the exit, then notice the shop.

The export should still produce `pf_sash`, `pf_glass` and `pf_alcove`, the new bounds in `props.json`, the two hidden face IDs in `hide.json` and the shadow triangles in `casters.npy`. Add the counter to the opaque caster set if it intercepts the clerestory. Keep the pane out of that set. Check the light opening in [atria.py](Greenline/passages/atria.py) if the light falls across an opaque ceiling.

### 3. Integrate and compare

Rerun the two flank commands after changing the geometry. Then bake the affected stages.

```powershell
& $py -B .\corridors.py
& $py -B .\passages\verify.py
& $py -B .\packsize\pack.py --passages
& $py -B .\yards.py
& $py -B .\second\verify.py
& $py -B .\packsize\pack.py --second
& $py -B .\validation\polish.py
```

Take [the paired captures](#prove-the-change-in-tf2). Check the window from the door, close to both jambs and from the far corner. Watch the room as you strafe past. A vanishing shelf indicates a visibility or bounds problem. A bright hairline moving along the frame usually means missing overlap or coplanar faces. A shelf that stays flat while you move may be painted too close to the glass. Fix the bay before applying the style to the rest of the map.

## Where to edit

Paths in this table are relative to [Greenline/](Greenline/). Follow the imports and package lists in the four builders. Adding a folder to disk alone does not include it in the BSP.

| Area | Start here | Also inspect |
| --- | --- | --- |
| BSP and placement | [source_map.py](Greenline/kit/source_map.py), [room.py](Greenline/room.py), [assemble.py](Greenline/assemble.py) | [Static props](Greenline/kit/props.py), [pack comparison](Greenline/packsize/pack.py), [asset checks](Greenline/validation/assets.py) |
| Last | [Surface assignments](Greenline/design.py), [sun](Greenline/sun.py), [fine shading](Greenline/coatings.py) | [Penumbra](Greenline/penumbra.py), [joins](Greenline/stitch.py), [visibility tracing](Greenline/occlusion/trace.py), [calibration](Greenline/calibration/Readme.md) |
| Mid shell and floor | [Surface selection](Greenline/midsurface/surfaces.py), [ground](Greenline/midground/ground.py), [contacts](Greenline/mid/contacts.py) | [Sun projection](Greenline/mid/sunprint.py), [roof rim](Greenline/midrim/build.py), [trim](Greenline/midtrim/build.py), [courtyard notes](Greenline/mid/README.md) |
| Mid landmarks | [Atrium](Greenline/midatrium/), [gallery windows](Greenline/midwindows/), [cargo](Greenline/midcargo/livery.py) | [Trees and rocks](Greenline/midforest/), [sky](Greenline/midsky/). Check through the glazing from both ends of the bridge. |
| Interior boundaries | [Finish selection](Greenline/passages/finish.py), [from mid](Greenline/passages/from_mid.py), [from Last](Greenline/passages/from_last.py) | [Stripe artwork](Greenline/passages/inlays.py), [thresholds](Greenline/passages/thresholds.py), [cove layout](Greenline/passcove/layout.py), [cove light](Greenline/passages/cove.py) |
| Indoor views | [Flank](Greenline/passflank/), [lobby court](Greenline/passglass/court.py), [IT pine](Greenline/passbrook/build.py), [spawn](Greenline/spawngarden/) | [Window rooms](Greenline/passvista/office.py), [grass filter](Greenline/passages/foliage.py), [corridor notes](Greenline/passages/README.md) |
| Displays | [Bamboo Glass](Greenline/passages/bamboo.py), [equipment](Greenline/passages/screens.py), [world chart](Greenline/spawnconsole/plot.py) | Check solid cabinet variants too. A change to a decal alone can leave two different display styles. |
| Second | [Roads and grass](Greenline/secondground/ground.py), [wall finishes](Greenline/secondwalls/surfaces.py), [day room](Greenline/secondglass/build.py) | [Ledges](Greenline/secondtrim/build.py), [planting](Greenline/secondgrove/build.py), [hardware](Greenline/second/hardware.py), [yard notes](Greenline/second/README.md) |
| Control points | [Deck and overlay selection](Greenline/secondpoint/point.py), [paint](Greenline/secondpoint/paint.py), [base materials](Greenline/secondpoint/capture.py) | [Control-point route](Greenline/qa/controlpoints.txt), [photo checks](Greenline/secondcam/pads.py). All five bases are integrated at the final stage. |

## Materials, models and light

### Keep the design in the generator

Trace the finish through four operations before introducing a new texture.

1. **Select the receiver.** For the two decks, `point.select(s)` returns a map from face index to key. The key on 1232 and 1267 is `sq_pad`. The selector excludes tool surfaces and distinguishes the underside and service door.
2. **Look up the finish.** `point.specs()` maps the key to a material path, image width, height and horizontal and vertical scale. `paint.py` writes the files. A color change belongs in the art generator. A different tile size belongs in the physical mapping.
3. **Project onto the face.** `point.axes()` supplies the two texture axes and offsets. For these deck tops, subtract the point origin in folded coordinates, multiply local X and Y by 4 and −4 respectively, then add 1024 on each axis. Both centers land on the same texel. Compare the projected endpoints of shared edges, including any brush pivot.
4. **Follow the baked version.** A sunlit face may reference a generated atlas in the packed BSP. Change the source and rebake. Verify both the base texture and the derived page. For the v2.0.2 deck cleanup these were `sq_pad.vtf` and `sy_ceramic_0.vtf`.

Each stage has its own mapping. Start with `design.material` and `design.axes` at Last, `midsurface.surfaces.select` and `post` for mid, `passages.finish.survey` and `select` indoors, and `secondwalls.surfaces.select` and `axes` in the yards. The observatory is a useful curved example. Its short flat facets use the angles of both ends to meet across six bays. A fresh texture origin on each facet would repeat a visible vertical line around the dome.

Use [textiles.py](Greenline/kit/textiles.py) for VTF images and VMT shader definitions. Give original materials a private namespace. Keep the existing internal names on your first branch so the selectors, packed dependencies and baked pages continue to agree. Change names as a separate migration. A VMT at a stock path can affect every model using that material in this map.

Work in Source units first. Decide how wide a tile, slat or border is in the room and then choose a power-of-two texture with enough pixels for that span. Tile repeating finishes. Clamp the edges of unique art. Inspect the smaller mip levels, especially lettering, thin rails, leaves and masks. Draw screen artwork at the physical aspect ratio before fitting it into its texture. A square source stretched across a wide receiver makes circular dials oval.

A typical package contains `tf/materials/greenline/` for world materials, `tf/materials/models/greenline/` for prop materials and `tf/models/greenline/` for compiled meshes. Keep the source, generated materials, `.mdl`, `.vvd` and `.dx90.vtx` companions together. Check the script's working directory before running it. [mesh.py](Greenline/kit/mesh.py) derives `tf/` and `stems/` from the current directory. Some builders switch to scratch folders themselves.

### Spend the remaining model slots carefully

A typical `props.json` record is `[stem, [x,y,z], [pitch,yaw,roll], low, high]`. The last two vectors are placed bounds relative to the pivot. [prop_edits](Greenline/assemble.py) adds the RED instance and its partner with X/Y negated, yaw advanced 180 degrees and the bounds rotated. Use `unique.json` for individual placements. Verify that a package actually reads its replacement list. Replacement keys refer to original static prop indices, and the assembler rejects solid replacements.

The **v2.0.2** static-prop table has **2,146 instances, 922 distinct model names and 7,224 leaf references**. This assembler requires fewer than 1,024 names and 65,535 leaf references. That leaves **101 additional distinct names** before the name assertion fails. Reuse a mesh with several placements or combine the parts of a single room when they share visibility. A single huge model spanning several rooms can stay visible too often. Measure frame time separately in the engine.

If you touch this code, preserve the revision's `sprp` v10 records at 72 bytes each. Keep existing indices stable. Account for old vertex-lighting files such as `sp_hdr_*.vhv` when replacing a model. Recalculate leaves from the final bounds and inspect the extreme viewing angles. The map can pass a central screenshot and still drop an entire room at the next doorway.

### Make the light belong to the space

1. **Start with the large light shapes.** Use the sun, roof openings and surrounding walls to organize light and shade. Both sides see the same outdoor sun. [Mid daylight](Greenline/mid/daylight.py) normalizes the world vector `(-0.45, 0.62, 1)` before tracing. Mirroring the finished shadow with the building puts the sun on the wrong side. Interior openings can have their own measured projection.
2. **Choose what receives and what casts.** A visible model, the triangles used for a bake and a material's own response to light are separate. Regenerate caster data when a mesh moves. Give matte metal and ceramic local shading. Reserve self-illumination for a lens, diffuser or artwork with its own baked lighting.
3. **Carry fine shadows across face cuts.** [The yard shadow pass](Greenline/second/shadows.py) gives adjoining walls a common projection and padding. Use one coordinate system and enough margin at the texture edge. A tiny high-resolution shadow on one face will drift from a low-resolution neighbor. Check both HDR and LDR.
4. **Check the actor as well as the wall.** [Interior probes](Greenline/passages/probes.py) provide bounce at player and pickup height. A sample taken on a different floor can make a player glow under a walkway. Test a moving player or pickup in sun, shade and the transition.

### Worked exception — the five capture pads

[![A shadow continues from the container onto the mid pad](site/thumbs/padmid.webp)](site/v2/pad-detail.png)

The **deck** is world geometry. Its painted boundary follows the original trigger planes. The **base** is an existing dynamic model with three material variants for neutral, RED and BLU states. The floating **hologram** uses its own game resources. Remove unwanted paint from the deck even if the base usually covers it. Verify with the model hidden as well as visible.

[The capture generator](Greenline/secondpoint/capture.py) writes three base VMT overrides, three enamel textures and a shared four-frame light texture. The ownership skin changes the small inset lamp. The entity's X coordinate selects the lighting frame independently. Both yards share frame 0, mid uses 1, RED Last uses 2 and BLU Last uses 3. This keeps the freight shadow stationary through a capture. Changing the point layout requires new positions and projections. Keep the overrides narrow and verify their exact paths in [assets.py](Greenline/validation/assets.py).

## Diagnose a bad frame

Pick the closest symptom. Reuse the same view to check the fix, then move one doorway away and look back.

| Symptom | First thing to check | Fix that worked here |
| --- | --- | --- |
| A stripe or diagonal jumps at a vertical cut | Compare both faces' texture axes, scale, phase and owner at the shared edge. | Project them from one world origin. Carry the 128-unit panel grooves through the paint. Fold over a return or stop on a real jamb. |
| A bright strip ends on a blank wall, floats, or leaks a sliver of green | Trace the wall, frame, light and silhouette on **both** teams. | Fit a continuous cove around the corner. The IT sill is Z 776 on RED and 772 on BLU. Adjust the whole assembly, caster and bounds together. |
| The other face of a shutter looks wrong as it opens | Check the brush model and its local origin. | Use local coordinates on all moving faces. Compare both sides and every one of the 18 shutters. |
| A road misses the ramp or a dense grid suddenly goes sparse | Measure the two rail edges, incline and texture pitch at the landing. | Center the approach on the ramp, blend to its rail width and keep one walking finish across the break. Greenline eases the final 124 units of each second approach. |
| A dark wedge appears where grass meets concrete | Inspect the actual exposed displacement triangles. A luxel can be under the ramp. | Lift buried samples onto the upper visible surface before tracing. See [mid contacts](Greenline/mid/contacts.py), [yard daylight](Greenline/second/daylight.py) and [choke](Greenline/second/choke.py). |
| The bend of a pipe casts a comb of triangular gaps | Inspect the shadow mesh around the elbow and its connection to the collar. | Bake the connected curved surfaces and rail joints. Run [secondprops/build.py](Greenline/secondprops/build.py) to refresh `casters.npy` before the yards. Those extra caster triangles are bake inputs. |
| Metal is bright white in deep shade | Compare the local probe, vertex lighting, self-illumination and old baked prop data. | Use [hardware.py](Greenline/second/hardware.py) for local color. Judge the pipe alongside a wall at the same depth, with the lamp outside the frame. |
| A shadow steps at a roof corner or the wall gets triangular shading | Check if a return face is missing from the projection and inspect the surface normals. | Include adjoining returns and use planar normals only on flat hard surfaces. Keep shaped terrain and smooth curves intact. |
| Glass resembles a fence or a tiny window reveals an implausible skyline | Hide the front pane temporarily in a development copy. Look for an opaque back, overlapping supports, repeated trunks and light strips. | Give the room a back wall, floor, ceiling, foreground and clear gaps. Use one light source with a plausible mount. Keep the distant skyline for broad exterior views. |
| A pot floats, a plant misses its center or grass pokes through the floor | Compare the mesh bottom with the support plane, the trunk with the planter opening and the original detail sprites. | Fit visible contact points. Cull only the offending detail records. A tree can lean while its roots remain inside the pot. |
| A display dominates the corridor | Compare the screen's luminance, hue and apparent size to the adjacent trim. | The Bamboo Glass treatment uses subdued leaves, glass and the room's colors. IT spans 208 × 102 units and meets the stripe at Z 640 and 672. Match the other cabinets, including the solid pump-room pair. |
| A lamp looks different in a demo | Check recorded sprite paths separately from practice lighting. | [Replay materials](Greenline/passages/replay.py) can affect every use of a sprite in this BSP. Test the other fixtures before accepting a shared override. |

For a numerical seam check, run [joints.py](Greenline/passages/joints.py) after building the corridors.

```powershell
& $py -B .\passages\joints.py --limit 8
& $py -B .\passages\joints.py --ldr --limit 8
```

The v2.0.2 corridor baseline compared **1,541 continuous joins** in each mode. None had a median difference above 4/255. Sort suspicious pairs by the reported face IDs and inspect the high-percentile readings as well. A short visible streak can have a low median. The scan covers selected coplanar joins and cannot judge every corner, sign, moving object or sightline.

## Prove the change in TF2

### Before launching

Run the stage verifiers and [polish.py](Greenline/validation/polish.py) first. Leave Python assertions enabled. Keep the tests for stock collision, original entity order, trigger planes, model dependencies, leaf data and packed contents when replacing Greenline-specific color or shape tests. A Greenline pixel check that fails on a deliberate Chinatown palette deserves an equivalent test with a new expected value and a documented reason.

```powershell
$final = '.\build\second\packed\cp_process_f12.bsp'
& $py -B .\secondcam\finishes.py $final
& $py -B .\secondcam\contacts.py $final
Get-FileHash -LiteralPath $final -Algorithm SHA256
```

A quick development bake can omit final lighting work. Use the full yard build for sign-off. The [packer](Greenline/packsize/pack.py) checks logical lump contents and embedded files after compression. Record both the packed hash and the build revision. A checksum confirms which download you have. It cannot establish how a frame looks.

### Why a fresh build can have a different hash

Use the published SHA-256 to verify a **download**. A clean local build can produce a different hash even from the same commit. In the v2.0.2 clean build, all 62 regular BSP sections and four game records matched. Of 4,153 embedded files, 3,763 matched byte for byte. The only differences were small ranges in 390 `models/greenline/ph_*.mdl` files produced by the [hardware compiler pass](Greenline/second/hardware.py). Their QC and SMD inputs, VVD and VTX files and internal model checksums matched. Compiling `ph_0006` three times from the same inputs also gave three distinct MDL byte streams.

To locate differences, keep the verified download at `build/inputs/greenline-v2.0.2.bsp` as in the [launcher instructions](Greenline/README.md#optional-windows-launcher). Run this after `yards.py`. It reads the published BSP and your raw build without writing to either. You can compare the contents before waiting for compression.

```powershell
@'
from collections import Counter
from pathlib import Path
import sys
sys.path[:0] = [str(Path.cwd()), str(Path.cwd() / 'kit')]
from room import VMap

release = VMap(Path('build/inputs/greenline-v2.0.2.bsp'))
build = VMap(Path('build/second/cp_process_f12.bsp'))
print('Changed regular lumps', [i for i in range(64) if i not in (35, 40)
                                and release.lumps[i] != build.lumps[i]])
print('Game records match', release.gl == build.gl)
a, b = release.zip, build.zip
before, after = set(a.namelist()), set(b.namelist())
print('Removed', len(before - after), 'added', len(after - before))
changed = sorted(k for k in before & after if a.read(k) != b.read(k))
print('Changed files', Counter(Path(k).suffix for k in changed))
print('First five', changed[:5])
'@ | & $py -B -
```

Treat this as a way to narrow the investigation. A change to a model can also be real. Inspect the inputs, the matching vertex files, the model checks and a paired capture. If you did not intend to change the map, investigate differences in geometry, game records, lighting or textures before publishing. The packer should always report a byte match between a given raw build and its own packed contents.

### Matched practice shots

Use the optional profile resources, Steam running and TF2 closed. The local harness creates a throwaway game directory in `build/tf`. Keep anything you need elsewhere. Run one capture at a time with a fresh lowercase name. Use only trusted camera files. Route entries contain console commands.

```powershell
& $py -B .\check_session.py teastock01 --route passgarden --mid-profile --width 2560 --baseline
& $py -B .\check_session.py teashop01 --route passgarden --mid-profile --width 2560 --second --packed
```

Compare `qa/teastock01/flankbay.png` with `qa/teashop01/flankbay.png` and repeat for `flankgarden.png`. For an intermediate corridor pack, use `--passages --packed` in place of `--second --packed`. [The other routes](Greenline/qa/) cover boiler rooms, screens, terrain and details on both teams. Confirm the console log shows the intended map and check that every expected frame arrived.

For the unchanged Greenline control-point treatment use the dedicated route and its matching checker.

```powershell
& $py -B .\check_session.py pads01 --route controlpoints --mid-profile --width 2560 --second --packed
& $py -B .\secondcam\pads.py pads01
```

The last three probes temporarily switch a skin in the local test session. They check whether the shading stays attached in all three states. They do not simulate a real capture. In the [practice profile](Greenline/mid/Quick%20start.md), F7 hides moving models along with the weapon. Restore `r_drawothermodels 1` and `r_shadows 1` to photograph the base and hologram. The five pad cameras in the showcase include both commands when copied. F9 returns to play. These bindings belong to this profile.

### What a still cannot establish

- **Movement.** Strafe close to the glass, run both rollouts, jump above the roofline and look back through doors as they close. Watch for flicker, visibility changes, visible backs, invisible obstructions and stretched graphics on moving objects. Keep the routes readable with players, HUD and weapons on.
- **Demo playback.** Use a trusted recording from the same Process revision with the [local launcher](Greenline/launcher/README.md). Check a fixed camera and a player view around the same tick on stock and the reskin. Include a capture, projectile impacts, a shutter and a spotlight. [check_demo.py](Greenline/check_demo.py) uses specific local recordings. A clone does not include them. Record the tick and viewing mode privately. Never claim replay coverage from practice photos alone.
- **Performance.** Compare the same camera sweep or demo segment after warm-up at the same resolution and preset. Watch the slow frames near glass, alpha-tested leaves and wide vistas. Reduce overlapping panes, excess tiny meshes and transparent layers before reducing the quality of the walking surfaces. Report measured results or leave performance marked untested.
- **A clean install.** Only the released BSP should supply the theme. A missing model, checkerboard, fullbright prop or warning in a separate profile is a dependency to investigate. [profile_build.py](Greenline/profile_build.py) recognizes published checksums. Use the development harness for an experimental BSP. Add a release checksum once its packed file is verified.

## Leave a reproducible handoff

For a public update, commit the generators and their required exported assets together. Review new VMT paths and the staged file list. Keep the local game profile and uncompressed build products out of Git. Tag the exact source commit, attach only the verified `cp_process_f12.bsp` to the release, publish its byte size and SHA-256, then redownload it and compare. Keep the README, launcher checksum table and [showcase](site/README.md) on the same release. Preserve the stock camera poses when refreshing comparisons.

For another artist or agent, paste this filled-in block into the issue or handoff. A useful note ties a visual decision to a repeatable camera and the smallest rebuild that can change it.

```text
Theme and specific room
Base tag, commit, stock revision and hash
Approved look, rejected treatments and reason
Two reference views, class, FOV, visibility mode
World bounds, counterpart on the other team, known asymmetry
Face IDs, brush model, overlays, static props, dynamic models
Generator, exported files, caster data and owning stage
Earliest stage to rebuild and exact commands used
Expected visual change and what must stay identical
Checks passed, captures reviewed, demos tested, performance measured
Packed filename, byte count and hash
Open issue, next useful test and last known-good version
```

### If the next map is Sunshine

Keep the survey method, generator patterns, asset checks and paired-camera workflow. Start a new stock survey. Determine the BSP and static-prop formats, map revision, symmetry, team orientation, world bounds, original control-point models, displacements, sky, light direction and available prop budget. Select one recognizable route and prove it with a real recording before expanding. Process face IDs, overlay indices, camera coordinates, mirrored placement rules and shadow projections are specific to this map. A different Process revision also needs that check.

For another theme **on Process**, the existing survey is the head start. The next useful milestone is one finished room, a matched before/after pair, a reversible source change and a packed map someone else can load.
