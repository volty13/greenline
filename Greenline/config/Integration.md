# Greenline profile integration

Copy the contents of tf into the private game directory. Launch with the private game directory as -game. The gameinfo.txt in this directory mounts the private root first, private custom folders and VPKs next, then stock assets. The game scans custom once per process.

Keep cfg/autoexec.cfg, cfg/listenserver.cfg and class config names available to mastercomfig. Supply local cfg/config.cfg, cfg/overrides/autoexec.cfg, cfg/overrides/listenserver.cfg and cfg/app/autoexec.cfg from the launcher or map installer. An unused hook can contain a comment. A private cfg/config.cfg can load config_default.cfg. The other app and overrides hooks already have private files so they cannot fall through to the regular cfg folder.

The [mastercomfig startup sequence](https://docs.comfig.app/latest/customization/custom_configs/) applies cfg/overrides/setup_hook.cfg before preset selection. It runs cfg/overrides/autoexec.cfg and then cfg/app/autoexec.cfg after modules, followed by cfg/comfig/finalize.cfg. The latter preserves dynamic_background and prints graphics diagnostics while skipping the upstream mat_savechanges command. The private listenserver hook runs when hosting a local game.

## Verification

Use the console command path to check that the private custom/lighthud and custom/mastercomfig-base.vpk appear before stock content. Look for GREENLINE_PRIVATE_ULTRA, Ultra preset selected, mastercomfig 9.100.1 loaded and GREENLINE_PRIVATE_FINALIZE in the startup log. The diagnostic aliases should report preset=ultra, lighting=ultra, texture_quality=ultra, anti_aliasing=msaa_8x and shadows=ultra. Check actual video values with mat_antialias and mat_hdr_level if a driver clamps them.

The LightHUD button on the main menu opens the console and prints “LightHUD by Hypnotize”. In play, health is a large white number below and to the left of the crosshair. Use cl_drawhud 1 for the visual check.

Source links and attribution are in tf/NOTICE/Greenline.md.
