# Process F12 · Second

Both second points use the original playable slopes, ledges and capture volumes. The roads follow the 45° approaches. Each curb settles to the width of the corresponding ramp rail over the final 124 units of level approach. The tower carries a muted green 02. The high billboard frames and backboards no longer render or cast shadows. The original wall behind them is continuous. The IT underpass retains its white infill without the leaf.

## Build and inspect

Start in the Greenline source folder after [building through the corridors](../README.md#3-add-the-corridors-and-spawns). Keep the stock revision 106 reference and the compressed corridor map in their original build locations. The source packages include their model and material payloads.

```powershell
& $py -B .\secondground\verify.py
& $py -B .\secondpoint\verify.py
& $py -B .\secondwalls\check.py
& $py -B .\yards.py
& $py -B .\second\verify.py
& $py -B .\packsize\pack.py --second
& $py -B .\validation\polish.py
& $py -B .\secondcam\finishes.py .\build\second\packed\cp_process_f12.bsp
& $py -B .\secondcam\contacts.py .\build\second\packed\cp_process_f12.bsp
```

The working map lives in **build/second**. The self-contained playable BSP is **build/second/packed/cp_process_f12.bsp**. Both files keep the original Process name for recorded matches. Use the private profile for preview or playback.

- [Ground](../secondground/ground.py) maps road edges and lawn pockets onto the original displacement mesh. The pickup shelf has a pale stone top.
- [Point](../secondpoint/point.py) ties the painted deck to the six planes of each original capture trigger. The entrance numbers are projections on their original receivers.
- [Capture pads](../secondpoint/capture.py) give all five bases a white enamel finish with one lime band. The inset light follows ownership. A shared detail texture carries the shadow at mid and the two skylight patterns at last. Its frame follows the location of the pad so the shadow stays in place after a capture. The original floating holograms, models and triggers stay in place. Both second decks are clear of logos even when the bases are hidden. Run `& $py -B .\secondpoint\paint.py` before `yards.py` to regenerate the finishes.
- [Walls](../secondwalls/surfaces.py) share panel and stripe alignment across cuts. [Roof and door trim](../secondtrim/build.py) follows both choke walls through the 45° corners to the towers at mid. The [Mid roof meshes](../midrim/build.py) close the two taller crowns. The [final inspection](../validation/polish.py) checks their compiled edges and the finish on both sides of the moving shutters.
- [Equipment](../secondprops/build.py) includes the receiver dish, white pipework and fence covers. [Glazing](../secondglass/build.py) frames the three windows of the day room. Seven ash slats reach the ceiling. The highest windows repeat the depth, mullions and ceiling light of the adjoining gallery. [Planting and rockwork](../secondgrove/build.py) follow the original yard silhouettes.
- The sunlight bake uses the compiled pipe surfaces and curved rail joints to prevent gaps around bends. After editing those models, run `& $py -B .\secondprops\build.py` before `yards.py` to refresh `secondprops/casters.npy`. The extra triangles are used only during the bake.
- [Metalwork lighting](hardware.py) gives pipes, cabinets, railings and vents local color from skylight, ceiling fixtures and nearby surfaces. The yard build uses the installed TF2 model compiler to create the shared meshes under **build/second/coats**. The map packer includes the models and their palette. The original solid objects keep their collision and placement.
- [Daylight](daylight.py) samples the actual triangles of the uneven ground. Where a ramp meets terrain, rays start on the upper surface. Paired quarry light styles each get their own full sample range.
- [Terrain lighting](../mid/contacts.py) uses the actual sloping faces at the edge of mid and the two choke entrances. It lifts buried light samples to the exposed surface before the bake. Rebuild mid and corridors before the second yards when this code changes.
- [Choke shadows](choke.py) carry the roof silhouette across the existing paving on both inclines and the level landing. The [contact check](../secondcam/contacts.py) measures shadow alignment across the joins and checks 174 lighting samples in HDR and LDR.
- [Fine sunlight](shadows.py) projects the same fixed sun onto both sides. Straight wall runs share a padded texture page. The roofs above the yard include the six adjoining return faces so the fine shadows continue across the seams. The two road atlases have independent shadows. The [native ray tracer](solar.rs) uses one acceleration tree during the bake.
- [Validation](verify.py) checks the changed faces, original collision, prop and leaf records, capture entities, material dependencies, UVs and lighting data. The packer compares the uncompressed payload of every file against the working version.

## Local cameras

TF2 must be closed before running a test. Use one session at a time with a fresh name. The test scripts use the separate offline profile in **build/tf**. The [second route](../qa/second.txt) includes the storage drums in the mid resupply rooms. The [ramp route](../qa/secondjoins.txt) covers both approaches in each team’s half, plus both IT panels. The [overview route](../qa/spirehero.txt) includes the day room and the view from each terrace. The [terrain route](../qa/terrainjoins.txt) covers the approaches and mid, and the [choke route](../qa/chokelight.txt) follows the shadow from the road to the crest.

```powershell
& $py -B .\check_session.py padcheck --route controlpoints --mid-profile --width 2560 --second --packed
& $py -B .\secondcam\pads.py padcheck
& $py -B .\check_session.py yardscheck --route second --mid-profile --width 2560 --second --packed
& $py -B .\check_session.py yardswalk --route secondwalk --mid-profile --width 1920 --second --packed
& $py -B .\secondcam\check.py --photos yardscheck --walk yardswalk
& $py -B .\check_session.py lastcheck --route lastwalk --mid-profile --width 1920 --second --packed
& $py -B .\passages\check_play.py lastcheck --rollout
```

The [control point cameras](../qa/controlpoints.txt) show each base from above, from the approach and at the rim. They also hide the bases for a clear view of both second decks. The last three shots cycle the centre lamp on the mid prop in the local test session.

[Appearance checks](../secondcam/appearance.py) compare the asphalt, IT walls, 02 panels, barrel surface and camera registration across the yard routes. They also follow the light and lower stripe around the boiler, check both choke ledges and look for blocked windows or a gap above the ash slats. Run them with the shared name of the captured sessions before the route suffix.

For the [upper turn and court](../qa/joinsgarden.txt) and [stair doors](../qa/returnextra.txt), use the same camera command with routes `joinsgarden` and `returnextra` and separate session names. The viewer uses matching views from the local spire06 sessions to show the original planters.

The [IT and Last sweep](../qa/itfix.txt) uses 24 matched camera pairs. The local comparison gallery uses the stock capture named `fitstock08` and the preceding playable build named `fitbefore08`. Capture the new map with the same review name as the other routes and the suffix `i`.

```powershell
& $py -B .\check_session.py reviewi --route itfix --mid-profile --width 2560 --second --packed
& $py -B .\passages\check_play.py reviewi --interiors
```

The optional comparison viewer also requires the earlier local photo sessions and the camera names in [gallery.py](gallery.py). The main approach compares against the full billboard in **spire02h**. Both marker views compare against the blank frame in **spire04h**. The viewer verifies each reference against the final camera pose. It is separate from the published showcase.

## Demo checks

Use a separate run name for each check. For a recording available in the test profile, choose a tick that puts the camera in the yard. The example uses the local December recording at BLU second.

```powershell
& $py -B .\check_demo.py yardfilm --tick 60555 --width 1920 --second --packed --view frag
& $py -B .\passages\check_play.py yardfilm --demo
```

The `frag`, `full` and `scenery` options keep the selected mode active across three frames. The default `cycle` test changes player visibility during playback. At this particular December cue, TF2 exited during that transition on both stock Process and the reskin. All three fixed modes played through. The launcher starts in a fixed mode.


The [detail route](../qa/yardfinish.txt) covers both teams with 32 paired views. The [mesh check](../secondcam/finishes.py) measures the full ledge profile at three heights, the clearance behind the upper panes and the height of every slat. Capture the route with suffix `k` for the **Details** tab. Its two local references are the unmodified map and the previous packed map.

```powershell
& $py -B check_session.py yardstock09 --route yardfinish --mid-profile --width 2560 --baseline
& $py -B check_session.py yardbefore09 --route yardfinish --mid-profile --width 2560 --second --packed --iteration spire08
& $py -B check_session.py reviewk --route yardfinish --mid-profile --width 2560 --second --packed
```
