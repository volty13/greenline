# Greenline / Process F12

The launcher is a native x64 Windows application written in Rust. Steam and a working Team Fortress 2 installation provide the engine. The launcher embeds its icon and preview. It uses the Windows system fonts and GDI+.

## Start a session

1. Open Steam and close any running TF2 instance.
2. Open **Greenline.exe** beside its private **tf** folder.
3. For local practice, choose a class, RED or BLU, and a resolution. With the `mid` feature, **Launch map** starts on that team's courtyard landing. The default build starts at Last. The defaults are Soldier, RED, and the primary desktop resolution.
4. To play a recording, choose **Demos**. The selector lists completed Process F12 recordings from the installed TF2 `tf/demos` and `tf` folders, newest first. **Browse** accepts a trusted external recording. Set the start tick and view, then choose **Play demo**.

A shortcut with **--play** starts local practice directly with the default settings. The executable accepts no other arguments. In the launcher, Tab and Shift+Tab move between controls, arrow keys navigate choices, and Enter activates a selection. The tick field supports Ctrl+A, numeric paste with Ctrl+V, and Up or Down to change one tick. Shift plus Up or Down changes 100 ticks.

| Key | Local play | Demo |
| --- | --- | --- |
| F6 | Toggle flight | Playback controls |
| F7 | Photo mode at mid or Last | Pause or resume |
| F8 | Selected team’s Last (opposite Last in the default build) | Toggle HUD |
| F9 | Return to your starting view | Toggle weapon |
| F10 | Console | Console |

The **Frag movie** view hides the HUD. **Full HUD** uses the private HUD. **Scenery only** hides players and the weapon. F5 saves a JPEG in demo mode.

The mid build cues the December 19 and October 4 recordings at ticks 12,233 and 12,797. The default build uses last-point cues. For `rec_2026-12-19_00-01-37.dem` the cue is 54,230. For `rec_2026-10-04_21-21-39.dem` it is 24,150. Choose **From start** to reset to zero. Other recordings open at zero.

A start tick is a target. Source runs a short lead-in before the cue so animation and lighting can settle. Select **Pause at tick** to stop automatically there. The first few ticks allow the engine to initialize. The demo header check only establishes basic format and map compatibility. Use recordings from sources you trust.

## Portable folder contract

Keep this folder outside the installed Team Fortress 2 directory. The private game profile supplies its own map, HUD, graphics preset and launch scripts.

```text
Greenline.exe
tf/
  gameinfo.txt
  maps/cp_process_f12.bsp
  cfg/gl_practice.cfg
  cfg/overrides/autoexec.cfg
  scripts/vscripts/mapspawn.nut
  custom/...
```

The packaged `gameinfo.txt` must mount the private folder ahead of the installed TF2 resources and recordings. The private `cfg/overrides/autoexec.cfg` applies quality settings and controls, then runs `exec gl_mode`. The practice script reads `gl_choice.nut` and handles the spawn and camera positions. Only the two last points receive Greenline's visual treatment.

The launcher writes the following files relative to the private `tf` folder. It holds an exclusive handle on a zero-byte `greenline.lock` file while preparing and supervising the session. A leftover lock file alone does not block a future run.

| Mode | Private file | Contents |
| --- | --- | --- |
| Both | `cfg/gl_mode.cfg` | `exec gl_practice` or `exec gl_view` |
| Local | `scripts/vscripts/gl_choice.nut` | Team number and validated class token |
| Demo | `cfg/gl_view.cfg` | View toggles and demo key bindings |
| Demo | `cfg/gl_demo.cfg` | Execute the view settings and play the validated demo name |
| Demo | `<demo-relative-name>.vdm` | Skip, lead-in, view restoration and optional pause cues |
| External demo | `demos/greenline/selected.dem` | One replaceable private playback copy |

An example of the default `gl_choice.nut` follows.

```squirrel
::GLTeam <- 2
::GLClass <- "soldier"
```

RED is 2. BLU is 3. Class tokens are `soldier`, `scout`, `demoman`, `pyro`, `heavyweapons`, `engineer`, `medic`, `sniper` and `spy`. The original game files and source recordings remain read-only to the launcher. Ordinary demo filenames in the mounted TF2 directories play in place. External recordings and names that cannot safely appear in a Source command use the private alias.

## Engine interface

The launcher checks the local Steam library and the current user's Steam registry entry and library list. It requires Steam to be running and rejects an already running `tf_win64.exe`, `tf.exe` or `hl2.exe`. The working directory for the new process is the installed Team Fortress 2 folder. The executable is the installed `tf_win64.exe`. Launch arguments are passed directly through Rust's process API.

```text
-game <absolute-private-tf-folder> -insecure -noip -nojoy -novid
-nohltv -nosteamcontroller -windowed -noborder -nowriteconfig
-noquicktime -no_texture_stream -noipx -condebug
-w <width> -h <height> -x <centered-x> -y <centered-y> +sv_lan 1
```

Local play appends `+ip 127.0.0.1 +map cp_process_f12`. Demo mode appends `+exec gl_demo`.

For local practice the helper watches only new bytes in the private `tf/console.log` for `GL_CHARACTER team=` and `GREENLINE_IN_GAME`. It waits at most 120 seconds. Once both markers have arrived it posts two Enter down/up pairs to the unique `Valve001` window owned by the exact process it launched. It rechecks the process and window for each message. This helper never sends global input or changes desktop focus. Demo mode skips the helper. The graphical launcher minimizes while the game runs and returns after exit. Closing the launcher leaves TF2 running.

## Building and testing

Use Rust for `x86_64-pc-windows-msvc`, Visual Studio C++ Build Tools, and a Windows SDK containing `rc.exe`. The build script finds the resource compiler under Windows Kits. Set the `RC` environment variable to its full path if needed. The build uses a statically linked C runtime. The sole direct crate dependency is `windows-sys`.

Run from the launcher source folder.

```powershell
cargo fmt --all -- --check
cargo clippy --locked --all-targets --features mid -- -D warnings
cargo test --locked
cargo test --locked --features mid
cargo build --locked --release --features mid
```

Use `--offline` when the two locked crates are already cached. The test suite uses synthetic demo headers and private test directories under `target/samples`. It renders PNGs in `target/previews`, checks an invisible native window and exercises the welcome helper against an invisible test child. These tests never launch TF2.

To replace the header photograph, put the new landscape PNG at `assets/mid.png` (or `assets/cover.png` for Last), run the preview tests and rebuild. The release executable is `target/release/Greenline.exe`. Distribute that file alongside the prepared private `tf` directory. The build cache, source tree and previews are unnecessary at runtime.
