# Process F12 courtyard

The [mid release](https://github.com/volty13/greenline/releases/tag/v1.1.0) combines the central courtyard and both last points on Process F12 revision 106. The [corridor build](../passages/README.md) starts from that courtyard pass. See the [launcher controls](../launcher/README.md) for practice and demo playback.

## Keep the visual reference consistent

- The matched camera is the first entry in [mid.txt](../qa/mid.txt), with a Soldier's 68-unit eye height at 16∶9.
- The [courtyard capture](../launcher/assets/mid.png) is the shot used by the mid launcher. The local review compares it with the earlier sessions `mid09`, `midwalk09` and `freight09`.
- Use the [review route](../qa/midreview.txt) for the full check. Look straight through each dome at `center` and `centerblue`. The downlight shares the planter's center at local position (885, 0). Check the gap above the leaves and between the light and the window mullions at `atrium`, `atriumblue` and `mid`. The galleries each have one row of three lights.
- Check the rear roof joint at `tipblu` and `tipred`, then the curved return in `eaveblu` and `eavered`. The sun shadow should cross the raised seams. Compare `strip` in sunlight and `balcony` in shade. Only the white cladding carries panel joints.
- The [cargo route](../qa/midfreight.txt) covers all six containers. Numbers 05 and 07 track the two building numbers. Check the join of the chevron at the stacking rail, the lock rods either side of the door numbers and the two roof edges.
- The planted rooms have translucent faces and an opaque rear wall. Preserve the stock collision hull. The city backdrop is shared across the outdoor parts of the map.

## Iterating on the finish

[Trim](../midtrim/build.py) produces the stripe, roof and supports. [Roof caps](../midrim/build.py) wrap the flat edges of the galleries and towers with the same folded profile used at Second. Sloping roofs and the dome keep their own trim. The window meshes are in [midatrium](../midatrium/build.py) and [midwindows](../midwindows/build.py). [Freight paint](../midcargo/livery.py) wraps the enamel around existing folds and uses the same sunlight as the yard. Run `build.py` from inside `midcargo` after changing those assets.

[Daylight](daylight.py) bakes both lighting ranges. [Sunprint](sunprint.py) resolves fine shadows on the gallery, landings and capture pad. [Detail](detail.py) packs the fine directional shadows for the ramps, sunlit walls, building returns and roofs into texture pages. [Field](field.py) samples the actual alternating triangles on the ten terrain grids. Keep the floor markings under the same lighting pass as the paving.

With the generated assets present, run these from the Greenline source directory. The assembler reads the original map and the last-only BSP, then writes a separate working copy in `build`. The packer writes `packsize/cp_process_f12.bsp`.

```powershell
$py = (Resolve-Path -LiteralPath 'kit/python-portable/python.exe').Path
& $py -B midatrium/verify.py
& $py -B midwindows/verify.py
& $py -B middle.py
& $py -B mid/verify.py
& $py -B packsize/pack.py --mid
```

[Verification](verify.py) checks solid props, entity slots, earlier lightmaps, shadow and material dependencies, texture alignment, continuous stripe color and both orientations of the capture lettering. To check a packaged copy independently, pass its BSP path to `mid/verify.py`.

## In-game checks

With Steam running and TF2 closed, run one capture at a time. Use fresh names for each session. The private test profile is in `build/tf`. The real launcher's direct-play test uses the release binary built with `cargo build --offline --locked --release --features mid` from the launcher directory.

```powershell
& $py -B check_session.py yard_review --width 2560 --route midreview --packed --mid-profile
& $py -B check_session.py yard_walk --width 2560 --route midcompare --packed --mid-profile --launcher --exercise
& $py -B check_demo.py yard_demo --width 2560 --tick 12233 --packed
& $py -B check_demo.py yard_reverse --width 1920 --tick 12797 --packed --october
```

[The local packager](../ship_mid.py) uses private QA sessions to check the launcher photo and assembles a fresh destination. With `--update`, it stages and verifies a fresh package, backs up the replaced files under `build/mid/prior`, and replaces only the map, launcher, guide and gallery files. It leaves local TF2 configuration, recordings and the play shortcut in place. Use `--update-map` for a BSP-only pass. To recapture an earlier version, give `check_session.py` the saved directory name with `--previous-mid` and `--mid-profile`. The [camera check](registration.py) compares the actual engine positions and angles across each pair before packaging. Demo frames, event logs and the playable profile stay local.
