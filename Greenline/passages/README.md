# Process F12 corridors

Open the [in-game comparison](https://volty13.github.io/greenline/#view/glasshouse) between the two gardens above the IT ramp. Each of the 67 cameras in this route set has three matching TF2 captures. Select **Previous** or **Stock TF2** and drag the divider. The [quick start](../mid/Quick%20start.md) covers local controls and camera commands.

The map includes both teams' IT, choke, sewer, lobby, upper and flank routes, plus the main and two forward spawns on each team. The open second-point yards and their outdoor catwalks still have the original Process treatment. The released BSP keeps the original map name for local demo playback.

The **TF2 camera** button on each shot gives the position and angle used by that scene. In local practice as Soldier, enter photo mode with F7, then paste the command into the F10 console. Close the console to inspect the view. Press F9 to return to mid.

## Structure

- [The builder](../corridors.py) reads the [mid build](../mid/README.md) at `build/cp_process_f12.bsp` and the unmodified Process F12 revision 106. It writes its own BSP under `build/passages/`.
- [From mid](from_mid.py) and [from last](from_last.py) select entire polygons. [Finish](finish.py) assigns a consistent tile pitch and a common world origin across joints. The moving shutters keep local coordinates.
- [Inlays](inlays.py) aligns the green stripe with the glass sill and clears the adjacent panel bevel. RED and BLU have sill heights of 776 and 772 units respectively. The [truss wall](https://volty13.github.io/greenline/#view/patch) uses a common projection on all four runs through the old steel fillers.
- [Joinery](joinery.py) draws the IT emblem and service hatches. [Instruments](../passprops/instruments.py) builds the two styles of tilted 2∶1 monitors and their controls. The cabinet covers and fixtures are non-solid. The original collision models remain in the map.
- The [IT garden](../passit/build.py), [city window](../passvista/build.py), [stair garden](../passwater/build.py), [flank terrace](../passflank/build.py) and [lobby planters](../passbotany/build.py) give the routes distinct landmarks. Glass sits in front of three-dimensional scenery. The original walls still stop players and shots.
- The [small court](../passbrook/build.py) below the IT bridge holds one [pine](../passbrook/pine.py) over a shallow pool. Its frame follows the low lintel on both teams. The band on the opposite wall is centered between the tunnel floor and ceiling.
- [Spawn boundaries](reserve.py) follow the inside edges of each room and leave the outdoor faces at mid alone. The main spawns have a [route map](../spawnconsole/plot.py) between the exits and a [pool garden](../spawngarden/build.py) alongside the rollout. The [small windows](../spawnview/build.py) above the storage drums reuse the city view from IT. Build those after the city window.
- [Spawn roofs](../spawnroof/roofplan.py) bring daylight into the main spawn and the forward room at second. The [lamp layout](../spawnlight/build.py) keeps lights clear of the roof frames. The [equipment covers](../spawnprops/build.py) and [pipe finishes](../spawnpipes/build.py) fit the existing fixtures.
- [Skylight construction](../passcanopy/geometry.py) follows the ceiling footprints and fits the lower frames to the roof pitch. Each opening has physical bars and a fixed sky image. The [fitting test](../passcanopy/verify.py) checks room for each opening, its projection through the frame, compiled vertex positions and overall roof coverage.
- [Lighting](light.py) bakes both lighting ranges. The [window tracer](atria.rs) projects sun through the frame, leaf and pipe geometry. [Sunlight](sunprint.py) stores the fine shadow edges in shared textures. [Thresholds](thresholds.py) matches light along the shared edges at last and mid.
- [Ambient samples](probes.py) provide bounced light for players and pickups above the corridor floors. The floor test separates stacked walkways and leaves the old courtyard and last-point lighting in place.
- [Recorded lamps](replay.py) use the two sprite paths loaded by [Valve's point spotlight implementation](https://github.com/ValveSoftware/source-sdk-2013/blob/master/src/game/server/point_spotlight.cpp#L125-L132). The map carries its own transparent cone and softer halo, so these changes also apply to other lights using those materials on this map. The launcher leaves global sprite and beam settings alone.
- [Verification](verify.py) compares both input maps, checks gameplay data, tests model and texture dependencies, and checks glazing cutouts. [Joint sampling](joints.py) combines texture and lightmap values on both sides of each matching flat seam in HDR and LDR. The corner check samples the actual paint at 652 bends, including 292 stripe turns and 10 deliberate stops at thresholds.

## Local build

Run from the Greenline source directory with the project's Python environment and Rust available. The optional prop compilers and the compressor use the configured local TF2 tools. The working copy under `build/passages/stock.bsp` is the unmodified Process map.

```powershell
$py = (Resolve-Path -LiteralPath 'kit/python-portable/python.exe').Path
$env:GL_BAKE_THREADS = '3'
& $py -B passlights/verify.py
& $py -B passmarks/verify.py
& $py -B passcanopy/verify.py
& $py -B spawnroof/verify.py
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
& $py -B spawnview/build.py
```

## Tests and local installation

With Steam running and TF2 closed, run one engine session at a time. The launch tests use `build/tf` and exit after capture. Use a fresh name for each review. The viewer matches 125 camera positions from five sweeps against the saved stock photos and the first indoor build in `qa/pass09`, `qa/pass09b`, `qa/pass09c`, `qa/pass09d` and `qa/pass09e`. Keep those photos for future comparisons. The separate roof sweep checks both pitched roofs from below.

```powershell
& $py -B check_session.py passoriginal --width 2560 --route passages --mid-profile --baseline
& $py -B check_session.py passoriginalb --width 2560 --route passlight --mid-profile --baseline
& $py -B check_session.py passoriginalc --width 2560 --route passgarden --mid-profile --baseline
& $py -B check_session.py passoriginald --width 2560 --route passspawn --mid-profile --baseline
& $py -B check_session.py passoriginale --width 2560 --route passbrook --mid-profile --baseline
& $py -B check_session.py review --width 2560 --route passages --mid-profile --passages --packed
& $py -B check_session.py reviewb --width 2560 --route passlight --mid-profile --passages --packed
& $py -B check_session.py reviewc --width 2560 --route passgarden --mid-profile --passages --packed
& $py -B check_session.py reviewd --width 2560 --route passspawn --mid-profile --passages --packed
& $py -B check_session.py reviewe --width 2560 --route passbrook --mid-profile --passages --packed
& $py -B check_session.py reviewroof --width 1920 --route passroof --mid-profile --passages --packed
& $py -B passages/check_play.py reviewroof --roof
& $py -B passages/check_play.py review --cameras
& $py -B passages/gallery.py review
& $py -B passages/check_gallery.py review
& $py -B check_session.py walk --width 1920 --route passplay --mid-profile --passages --packed --exercise
& $py -B passages/check_play.py walk
& $py -B check_session.py climb --width 1920 --route passclimb --mid-profile --passages --packed
& $py -B passages/check_play.py climb --climb
```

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
& $py -B check_demo.py lobby_demo --tick 19691 --width 1920 --passages --packed --october
& $py -B passages/check_play.py lobby_demo --demo
```

To update the existing local profile after testing, use the commands below. The installer checks the compressed BSP, compares every embedded asset to the working build, and backs up the old playable map under `build/mid/prior`. The earlier courtyard comparison, Rust launcher, HUD and player settings stay in place.

```powershell
& $py -B ship_mid.py review --passages
& $py -B passages/gallery.py review --install
```
