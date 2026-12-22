# Process F12 corridors

Open **Corridors.html** in the local Greenline Mid profile. In the corridor-only build, **Lighting** opens on the flank recess. The extended viewer opens on **Second**. Select **Previous** to compare the planted court, the rollout turns, the boiler lighting and the solid wall at mid resupply with earlier local builds. Other sections use **v1.2.0** as their earlier reference. Select **Stock TF2** in any section for the unmodified map. Drag the divider to compare the same camera. The [public showcase](https://volty13.github.io/greenline/#view/glasshouse) follows the published release. The [quick start](../mid/Quick%20start.md) covers controls and camera commands.

The map includes both teams' IT, choke, sewer, lobby, upper and flank routes, plus the main and two forward spawns on each team. The [following build stage](../second/README.md) adds both outdoor second points and their catwalks. The released BSP keeps the original map name for local demo playback.

The **TF2 camera** button on each shot gives the position and angle used by that scene. In local practice as Soldier, enter photo mode with F7, then paste the command into the F10 console. Close the console to inspect the view. Press F9 to return to mid.

## Structure

- Both upper rollouts share one continuous band from the second-point doorway to the frame at last. At the lobby stairs a single illuminated band folds over both doors and into the boiler recess. The lower stripe resumes past each door frame and wraps behind the boiler. The [finish pass](finish.py) carries both around the same split-level corner, including the recessed seams in the paint.

- [The builder](../corridors.py) reads the [mid build](../mid/README.md) at `build/cp_process_f12.bsp` and the unmodified Process F12 revision 106. It writes its own BSP under `build/passages/`.
- [From mid](from_mid.py) and [from last](from_last.py) select entire polygons. [Finish](finish.py) assigns a consistent tile pitch and a common world origin across joints. All 18 moving shutters use the slats from Last. Local texture coordinates keep both sides of each door aligned as it opens.
- [Inlays](inlays.py) takes the stripe directly from the ceramic panels at Last. The vertical grooves stay on the same 128-unit grid. Narrower stripes use a centered crop so the bevel through the paint keeps its width. The IT gallery sill sits at 776 units on RED and 772 on BLU. The fixture, light, shadow and visibility bounds all follow the sill on each side. The four exterior runs at the mid sign keep the smooth mid finish.
- [The upper lights](../passcove/layout.py) follow the wall through recesses, around corners, behind service pipes and up the sloped ceilings. [The model builder](../passcove/build.py) joins the green glass, trim and diffuser at each turn. [Cove lighting](cove.py) traces emitters along those paths. On the backing wall, rays begin beyond the narrow lip of the frame. A soft contact shadow follows the lower edge through corners and slopes. [The clearance test](../passcove/check.py) checks wall contact, 122 corners, six closed circuits, 40 ends at architectural features and sightlines across both halves of Process. The [sign check](../passmarks/verify.py) holds the LAST sign midway between the console opening and the green sill, with 16 units of clearance on both sides.
- [Joinery](joinery.py) draws the plain IT wall panel and service hatches. The [instrument cases](../passprops/instruments.py) recess the back by 2.25 units to clear the EXIT wall without shifting the keyboard or collision.
- [Bamboo Glass](bamboo.py) draws the IT panel at its physical 208 × 102 aspect ratio. The lime stripe and bevel meet the wall at heights 672 and 640 on both teams. The [spawn charts](../spawnconsole/plot.py) keep their north-up projection. Each workstation uses its own crop, and the four observation screens share one curve. The boiler gauge keeps its fluid level. All 14 electrical displays share a [seven-bar load graph](screens.py) on frosted glass, including the two solid BLU pump cabinets.
- The [IT garden](../passit/build.py) and [stair garden](../passwater/build.py) sit across from solid walls and skylights. The smaller side windows look into a [hallway](../passvista/build.py), a [seating bay](../passflank/build.py) and a [lobby court](../passglass/build.py). The [hallway behind the IT window](../passvista/office.py) uses cool overhead light and a pale wood door. Its curved return follows the floor joints. Glass sits in front of three-dimensional scenery. The original walls still stop players and shots.
- The [small court](../passbrook/build.py) below the IT bridge holds one [pine](../passbrook/pine.py) over gravel and moss. The [lobby court](../passglass/court.py) has a [maple](../passglass/maple.py) beside [slate and moss](../passglass/rockery.py). Light through the roof beams and cutout leaves reaches the wall and raked gravel. The separate [bamboo beds](../passbotany/build.py) flank the ramp. The [detail filter](foliage.py) removes 303 old grass sprites that could poke through the two new floors and checks every other detail record byte for byte.
- [Spawn boundaries](reserve.py) follow the inside edges of each room and leave the outdoor faces at mid alone. The main spawns have a [world chart](../spawnconsole/plot.py) between the exits and a [growing room](../spawngarden/build.py) alongside the rollout. Both forward spawns at mid use continuous painted ceramic above the storage drums.
- [Spawn roofs](../spawnroof/roofplan.py) bring daylight into the main spawn and the forward room at second. The [lamp layout](../spawnlight/build.py) keeps lights clear of the roof frames. The [equipment covers](../spawnprops/build.py) and [pipe finishes](../spawnpipes/build.py) fit the existing fixtures.
- [Skylight construction](../passcanopy/geometry.py) follows the ceiling footprints and fits the lower frames to the roof pitch. Each opening has physical bars and a fixed sky image. The [fitting test](../passcanopy/verify.py) checks room for each opening, its projection through the frame, compiled vertex positions and overall roof coverage.
- [Lighting](light.py) bakes both lighting ranges. The [window tracer](atria.rs) projects sun through the frame, leaf and pipe geometry. [Sunlight](sunprint.py) stores the fine shadow edges in shared textures. [Thresholds](thresholds.py) matches light along the shared edges at last and mid.
- [Ambient samples](probes.py) provide bounced light for players and pickups above the corridor floors. The floor test separates stacked walkways and leaves the old courtyard and last-point lighting in place.
- [Recorded lamps](replay.py) use the two sprite paths loaded by [Valve's point spotlight implementation](https://github.com/ValveSoftware/source-sdk-2013/blob/master/src/game/server/point_spotlight.cpp#L125-L132). The map carries its own transparent cone and softer halo, so these changes also apply to other lights using those materials on this map. The launcher leaves global sprite and beam settings alone.
- [Verification](verify.py) compares both input maps, checks gameplay data, tests model and texture dependencies, and checks glazing cutouts. [Joint sampling](joints.py) combines texture and lightmap values on both sides of each matching flat seam in HDR and LDR. The corner check follows both bands through the boiler bay. It samples immediately above and below the paint edges and checks all 552 bevels and the two deliberate stops at thresholds in both lighting modes. The [final map check](../validation/polish.py) also measures the shadow under all 168 sections of upper lighting.

## Local build

Run from the Greenline source directory with the project's Python environment and Rust available. The optional prop compilers and the compressor use the configured local TF2 tools. The working copy under `build/passages/stock.bsp` is the unmodified Process map.

```powershell
$py = (Resolve-Path -LiteralPath 'kit/python-portable/python.exe').Path
$env:GL_BAKE_THREADS = '3'
& $py -B passlights/verify.py
& $py -B passmarks/verify.py
& $py -B passcanopy/verify.py
& $py -B spawnroof/verify.py
& $py -B passcove/check.py
& $py -B corridors.py
& $py -B passages/verify.py
& $py -B passages/joints.py --limit 8
& $py -B passages/joints.py --ldr --limit 8
& $py -B packsize/pack.py --passages
```

To refresh a changed model pack, run its generator before the map build. Each pack writes to a private directory.

```powershell
Push-Location -LiteralPath 'passprops'
try {
    & $py -B build.py
} finally {
    Pop-Location
}
& $py -B passglass/build.py
& $py -B passlights/build.py
& $py -B passmarks/wayfind.py
& $py -B passit/build.py
& $py -B passvista/build.py
& $py -B passwater/build.py
& $py -B passflank/build.py
& $py -B passbotany/build.py
& $py -B passcanopy/build.py
& $py -B passbrook/build.py
& $py -B spawnconsole/build.py
& $py -B spawngarden/build.py
& $py -B spawnlight/build.py
& $py -B spawnpipes/build.py
& $py -B spawnprops/build.py
& $py -B spawnroof/build.py
& $py -B passcove/build.py
```

## Tests and local installation

With Steam running and TF2 closed, run one engine session at a time. The launch tests use `build/tf` and exit after capture. Use a fresh name for each review. The viewer matches 191 camera positions from seven sweeps against stock and earlier builds. The first six sweeps use saved v1.2.0 photos in `qa/garden09` through `qa/garden09f`, made with `--iteration v120`. The lighting sweep uses `qa/lightsprior`, made with the previous local map in `build/passages/rooms01/packed`. The viewer selects 94 comparisons. A separate roof sweep checks both pitched roofs from below.

```powershell
& $py -B check_session.py passoriginal --width 2560 --route passages --mid-profile --baseline
& $py -B check_session.py passoriginalb --width 2560 --route passlight --mid-profile --baseline
& $py -B check_session.py passoriginalc --width 2560 --route passgarden --mid-profile --baseline
& $py -B check_session.py passoriginald --width 2560 --route passspawn --mid-profile --baseline
& $py -B check_session.py passoriginale --width 2560 --route passbrook --mid-profile --baseline
& $py -B check_session.py passoriginalf --width 2560 --route roomglass --mid-profile --baseline
& $py -B check_session.py passoriginalg --width 2560 --route passcove --mid-profile --baseline
& $py -B check_session.py lightsprior --width 2560 --route passcove --mid-profile --passages --iteration rooms01 --packed
& $py -B check_session.py review --width 2560 --route passages --mid-profile --passages --packed
& $py -B check_session.py reviewb --width 2560 --route passlight --mid-profile --passages --packed
& $py -B check_session.py reviewc --width 2560 --route passgarden --mid-profile --passages --packed
& $py -B check_session.py reviewd --width 2560 --route passspawn --mid-profile --passages --packed
& $py -B check_session.py reviewe --width 2560 --route passbrook --mid-profile --passages --packed
& $py -B check_session.py reviewf --width 2560 --route roomglass --mid-profile --passages --packed
& $py -B check_session.py reviewg --width 2560 --route passcove --mid-profile --passages --packed
& $py -B check_session.py reviewroof --width 1920 --route passroof --mid-profile --passages --packed
& $py -B check_session.py reviewi --width 2560 --route itfix --mid-profile --passages --packed
& $py -B passages/check_play.py reviewi --interiors
& $py -B passages/check_play.py reviewroof --roof
& $py -B passages/check_play.py review --cameras
& $py -B passages/gallery.py review
& $py -B passages/check_gallery.py review
& $py -B check_session.py walk --width 1920 --route passplay --mid-profile --passages --packed --exercise
& $py -B passages/check_play.py walk
& $py -B check_session.py climb --width 1920 --route passclimb --mid-profile --passages --packed
& $py -B passages/check_play.py climb --climb
& $py -B check_session.py lastwalk --width 1920 --route lastwalk --mid-profile --passages --packed
& $py -B passages/check_play.py lastwalk --rollout
```

The [lighting test](check_play.py) uses TF2's recorded camera positions to project the glass and light strips into 23 views. It samples along the visible parts of each run, including the diffuser above the pipework. The [walk](../qa/passplay.txt) crosses six shutters, checks six gallery cameras in photo mode and checks both bands across the resupply wall before returning to mid.

The [interior sweep](../qa/itfix.txt) tests both EXIT walls at five angles and checks the metal lip along the lower edge of the IT gallery light. It also checks the color of the lit hall through the glass and the brightness of terminal graphics on both teams. The close-ups include the lime land and frosted water on both spawn charts, the lockers and six electrical displays across the two teams.

The [cabinet sweep](../qa/cabinets.txt) centers the camera on each of the 14 electrical panels. It checks the bamboo, lime sill and load graph on the finished map after prop lighting. The last four views show the separate tape machines behind tinted glass.

```powershell
& $py -B check_session.py cabinetreview --width 2560 --route cabinets --mid-profile --second --packed
& $py -B passages/check_play.py cabinetreview --cabinets
```


The corridor sweep checks the white and green edges above and below the stripe at each upper turn, then follows both bands at the split stairs. The [rollout walk](../qa/lastwalk.txt) takes both upper turns from second into last and walks down to the maple window and back up on each side. The [window test](../passglass/verify.py) checks the compiled foliage, cut stone, raised bed, glass and non-solid placement. The two close views in the room sweep check the exposed front gravel and the planting behind it.

In each main spawn the Soldier starts with 200 HP. Each cabinet test takes off 45 HP, walks into the resupply trigger and checks that health returned to 200. The same session walks through both exits to last.

```powershell
& $py -B check_session.py reviewredhome --width 1920 --route passredhome --mid-profile --passages --packed
& $py -B passages/check_play.py reviewredhome --home
& $py -B check_session.py reviewbluehome --width 1920 --route passbluehome --mid-profile --passages --packed --blue
& $py -B passages/check_play.py reviewbluehome --home
```

The two local demo cues are specific to the recordings on the development machine. Demo footage, identities and console logs stay out of the viewer.

```powershell
& $py -B check_demo.py control_demo --tick 95862 --width 1920 --passages --packed
& $py -B passages/check_play.py control_demo --demo
& $py -B check_demo.py lobby_demo --tick 19691 --width 1920 --passages --packed --october --view frag
& $py -B passages/check_play.py lobby_demo --demo
```

To update the existing local profile after testing, use the commands below. The installer checks the compressed BSP, compares every embedded asset to the working build, and backs up the old playable map under `build/mid/prior`. The earlier courtyard comparison, Rust launcher, HUD and player settings stay in place.

```powershell
& $py -B ship_mid.py review --passages
& $py -B passages/gallery.py review --install
```
