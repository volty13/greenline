# Greenline for Process F12

The [BSP release](https://github.com/volty13/greenline/releases/latest) runs with a local TF2 installation. Building from source needs the original Process F12 map. The optional launcher uses the Steam TF2 engine with its own game directory, controls, HUD and map.

## What changes

Both last rooms use the same local coordinates. The visual pass replaces the finish of 3,878 faces, adds green glazing and planted wells, and rebuilds the visible pipework. The original collision brushes, 337 solid props, entity slots, visibility and gameplay geometry are retained. The approach corridors and the rest of the map keep their original art.

The upper room and landings share a neutral tile finish. The Battlements slope uses the same grip pattern as the other ramps. At the entrance the horizontal joint ends at a vertical reveal to avoid a zigzag across the bevel. The gallery windows have matching surrounds. The lighting pass reconciles brush cuts through painted stripes and corrects 2,899 corner normals on 963 flat faces to keep reflections continuous.

The scene uses LDR and HDR lightmaps, contact shading and directional shadows registered to the walls, frames, floors and ramps. The lighting is static. Local play mutes 58 stock spotlights. Demo playback can restore their networked glows. Fixtures line up with the recorded light positions.

## Build locally

Use PowerShell in this directory on Windows x64. Install Rust with the MSVC toolchain, Visual Studio C++ Build Tools and a Windows SDK. Rust builds the light baker's native library on first use. The project includes the material sources and compiled models. The assembler regenerates the high-resolution finishes on demand.

Set `PROCESS_TF_HOME` to the directory that contains `tf_win64.exe`. The build reads the original from `tf/download/maps/cp_process_f12.bsp` and uses `bin/x64/bspzip.exe` from the same TF2 installation. The setup script restores a portable Python runtime and three pinned binary wheels inside this folder. Add `-WithProfile` for the optional launcher and game tests.

~~~powershell
$env:PROCESS_TF_HOME = 'T:\SteamLibrary\steamapps\common\Team Fortress 2'
.\prepare.ps1
$python = (Resolve-Path .\kit\python-portable\python.exe).Path
& $python -B .\assemble.py
& $python -B .\packsize\pack.py
& $python -B .\validation\check.py .\packsize\cp_process_f12.bsp
& $python -B .\validation\edges.py .\packsize\cp_process_f12.bsp
& $python -B .\validation\transitions.py .\packsize\cp_process_f12.bsp --same-light --limit 2
~~~

The source is revision 106 with SHA-256 cebe58a8014d26498b4a7eee49f6ed33372aa115131488d96b2ca8364d2a64f9. The delivered private map has SHA-256 1e1554543d089f65664860598f60db224c028451d38b8bf621cb9ca4bed1e633. Valve's packer preserves the contents of all 2,544 assets. The packed file in the installed profile can also be passed directly to the validators.

## Optional launcher and profile

After building and packing the map, restore LightHUD from its pinned upstream archive. The setup verifies the archive, individual files and mastercomfig package. Build the launcher using the checked-in cover, then assemble the profile in a new directory.

~~~powershell
.\prepare.ps1 -WithProfile
Push-Location .\launcher
cargo test --locked
cargo build --locked --release
Pop-Location
& $python -B .\ship.py polished --repairs details --folder "Greenline 2"
~~~

Open `../outputs/Greenline 2/Greenline.exe` with Steam running and TF2 closed. The [quick start](proof/Quick%20start.md) covers controls and recording playback. The source checkout includes the standalone comparison page in `../outputs/Greenline`. Choose a fresh numbered folder so your build preserves existing profiles and views.

## Capture and test

With the optional profile dependencies ready, Steam running and TF2 closed, run one game test at a time. Each uses a disposable profile in the build directory and closes when its captures are finished. Keep the approved shots in qa untouched by choosing a new run name. The demo check needs a local recording at the path specified by `DEMO` in `kit/source_map.py`. Use a matching tick for your recording.

~~~powershell
& $python -B .\check_session.py preview --packed --width 2560 --route release
& $python -B .\validation\edges.py .\packsize\cp_process_f12.bsp --frames qa/preview --route qa/release.txt
& $python -B .\validation\shadow_profiles.py qa/r09 qa/preview
& $python -B .\check_session.py preview_details --packed --width 1600 --route details
& $python -B .\validation\gallery.py qa/preview_details
& $python -B .\check_session.py preview_walk --packed --width 1600 --route traverse
& $python -B .\validation\transitions.py .\packsize\cp_process_f12.bsp --native qa/preview_walk --route qa/traverse.txt --same-light
& $python -B .\check_demo.py preview_demo --packed --width 2560
Copy-Item -LiteralPath .\qa\preview\wideview.png -Destination .\launcher\assets\cover.png
Push-Location .\launcher
cargo fmt --all -- --check
cargo clippy --locked --offline --all-targets -- -D warnings
cargo test --locked --offline
cargo build --locked --release --offline
Pop-Location
& $python -B .\check_session.py preview_launch --packed --launcher --exercise
~~~

The shadow comparison uses qa/r09/front.png. Latest fixes uses the earlier views from qa/former and qa/prior with the approved captures from qa/details. The gallery validator also accepts the installed views folder. The transition report ranks mixed materials, including intentional trim, doorways, glass and the grate rims. Review those contacts in the level before changing them.

The asset generators live beside their corresponding tf folders. Run them from their own directories if a mesh is changed. The build, stems and Rust target folders are temporary.

Use `ship.py preview --repairs preview_details --folder "Greenline 3"` with a fresh destination to assemble another profile from your latest captures. Its clean install omits the capture scripts, motion commands and automatic exit used in testing.

## Verification

The stored final edge report covers both rooms, 2,947 matching coplanar joins, 741 panel grid comparisons and 15 rendered reflection views. The build passed the collision and geometry checks, the grate and bamboo placement checks, 39 Python tests and 13 Rust tests. The packed map was tested in TF2 with 35 full-resolution views and 24 detailed views. The December 19 Process recording played through tick 54,230 with scenery, players and the HUD checked separately. The reference captures are in ../outputs/Greenline/views and qa/polished_demo.
