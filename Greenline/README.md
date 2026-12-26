# Build Greenline for Process F12

For local play or filming, download [the packed map](https://github.com/volty13/greenline/releases/download/v2.0.2/cp_process_f12.bsp). All custom assets are in the BSP. Keep your regular TF2 installation and its copy of Process intact. Use a separate profile for playback.

To change the theme, start with the [reskinning guide](../RESKINNING.md). It maps each room to its source files and shows how to plan a Chinatown version, inspect surfaces and test a change without touching the live profile.

## Optional Windows launcher

Use PowerShell in this directory on Windows x64. Install Rust for `x86_64-pc-windows-msvc`, Visual Studio C++ Build Tools and a Windows SDK. Set `PROCESS_TF_HOME` to the folder containing `tf_win64.exe`.

The following commands fetch the release BSP, verify its hash, restore the pinned [profile resources](config/tf/NOTICE/Greenline.md), build the [launcher](launcher/README.md) and create a private profile. Skip the download if you have already saved this version under the same name in `build/inputs`.

```powershell
$env:PROCESS_TF_HOME = 'T:\SteamLibrary\steamapps\common\Team Fortress 2'
.\prepare.ps1 -WithProfile
$py = (Resolve-Path .\kit\python-portable\python.exe).Path
New-Item -ItemType Directory -Force -Path .\build\inputs | Out-Null
$bsp = '.\build\inputs\greenline-v2.0.2.bsp'
Invoke-WebRequest -Uri 'https://github.com/volty13/greenline/releases/download/v2.0.2/cp_process_f12.bsp' -OutFile $bsp
if ((Get-FileHash -LiteralPath $bsp).Hash -ne 'c3c3e06b07b04523b94d7d93dba4c9c2fa2eeb523f5981d1de7fba323cae5ffc') { throw 'Unexpected BSP' }
Push-Location .\launcher
try {
    cargo build --locked --release --features mid
    if ($LASTEXITCODE) { throw 'Launcher build failed' }
} finally {
    Pop-Location
}
& $py -B .\profile_build.py $bsp
```

Open `build/Greenline-v2.0.2/Greenline.exe` with Steam running and TF2 closed. The profile uses mastercomfig Ultra and LightHUD. It copies a limited set of numeric preferences and movement keys from the local TF2 configuration. An existing profile is left untouched. For the controls see the [launcher guide](launcher/README.md).

## Assemble the map from source

The original input is **Process F12 revision 106**, SHA-256 `cebe58a8014d26498b4a7eee49f6ed33372aa115131488d96b2ca8364d2a64f9`. The assembler reads it from `tf/download/maps/cp_process_f12.bsp` in the configured installation. The packer uses `bin/x64/bspzip.exe`. Rust builds the native lighting code. The repository includes compiled props and material inputs alongside their generators.

### 1. Prepare Last

Use the original Last release as the baseline. This step does not require the launcher or HUD.

```powershell
$env:PROCESS_TF_HOME = 'T:\SteamLibrary\steamapps\common\Team Fortress 2'
.\prepare.ps1
$py = (Resolve-Path .\kit\python-portable\python.exe).Path
New-Item -ItemType Directory -Force -Path .\build\inputs | Out-Null
$last = '.\build\inputs\last.bsp'
Invoke-WebRequest -Uri 'https://github.com/volty13/greenline/releases/download/v1.0.0/cp_process_f12.bsp' -OutFile $last
if ((Get-FileHash -LiteralPath $last).Hash -ne '1e1554543d089f65664860598f60db224c028451d38b8bf621cb9ca4bed1e633') { throw 'Unexpected Last BSP' }
```

To rebuild Last yourself instead, run `assemble.py` and `packsize/pack.py` with the project Python, then copy `packsize/cp_process_f12.bsp` to `build/inputs/last.bsp` before building mid. The next step reuses the packing destination. See [visual calibration](calibration/Readme.md) and [Last checks](validation/).

### 2. Add mid

The [Mid roof models](midrim/build.py) and [Second roof models](secondtrim/build.py) are already compiled. If you change their profiles, prepare the stock BSP from step 3 first. Then run `& $py -B .\midrim\build.py` and `& $py -B .\secondtrim\build.py` before rebuilding the map so the baked shadows match the new trim.

```powershell
& $py -B .\middle.py
& $py -B .\mid\verify.py
& $py -B .\packsize\pack.py --mid
```

The [courtyard](mid/README.md) pass writes its working copy to `build/cp_process_f12.bsp`. The smaller `packsize/cp_process_f12.bsp` contains mid and both last points.

### 3. Add the corridors and spawns

Keep the working copy from step 2. For the reference tests use the stock map from the same TF2 installation.

```powershell
New-Item -ItemType Directory -Force -Path .\build\passages | Out-Null
Copy-Item -LiteralPath (Join-Path $env:PROCESS_TF_HOME 'tf\download\maps\cp_process_f12.bsp') -Destination .\build\passages\stock.bsp
& $py -B .\corridors.py
& $py -B .\passages\verify.py
& $py -B .\packsize\pack.py --passages
```

The [interior notes](passages/README.md) cover lighting, room boundaries, panel seams, glass, props and additional checks. Keep the **`build/passages/packed/cp_process_f12.bsp`** output for step 4.

### 4. Add both second points

```powershell
& $py -B .\yards.py
& $py -B .\second\verify.py
& $py -B .\packsize\pack.py --second
& $py -B .\validation\polish.py
```

The [second-point build](second/README.md) adds both yards, approaches and exterior catwalks. The final local output is **`build/second/packed/cp_process_f12.bsp`**. Use this BSP for local play, or use the v2.0.2 download above.

## Verification and captures

The packer compares lump contents and packed assets before publishing a local output. Each verifier also accepts a BSP path. Compare geometry, player collision, solid props, entity order and model dependencies with the local source maps. Lighting uses separate HDR and LDR data. Recorded spotlight effects can differ from practice mode.

The [camera routes](qa/) are plain text. The optional capture scripts use a temporary TF2 profile and require the profile dependencies. Use fresh run names and close TF2 before running one capture at a time. Developer packaging with `ship_mid.py` also needs the private QA sessions. The public profile command above works without them.

Open [the showcase](../site/index.html) locally to review the published captures. [The site guide](../site/README.md) describes the camera data and static deployment.
