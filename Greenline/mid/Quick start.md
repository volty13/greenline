# Greenline · Process F12

With Steam running and TF2 closed, open **Greenline.exe**. Pick a team, class and resolution, then click **Launch map**. The first spawn puts you on the mid landing. Use the `--play` option to go straight to mid as Soldier.

This local profile uses the installed TF2 engine, mastercomfig Ultra and LightHUD. It includes all five capture points and the routes between them. The upper lights follow the edges of the stairwells, doorways and sloped ceilings. The side windows look into a sunlit seating bay, a quiet hallway and a planted court. The briefing rooms have a world chart above the three consoles. The metered electrical cabinets use a monochrome bar graph.

The map includes IT, choke and sewer from mid to second, plus lobby, upper and flank from second to last. Both teams have a main spawn and two forward spawns. The original walls behind the glass still stop players and shots. At second, the asphalt follows the slope of each main ramp. The white catwalk leads from IT to the capture deck, and the twin ramps connect the deck to the windowed landing.

## Local controls

| Key | Action |
| --- | --- |
| F5 | Save a screenshot |
| F6 | Toggle flight |
| F7 | Fly to the courtyard camera and hide the HUD, weapon and dynamic models |
| F8 | Walk at your selected team's last point |
| F9 | Return to playable mid with the HUD and weapon restored |
| F10 | Open the console |

The overview camera is calibrated for Soldier at 16∶9. Press F9 to return after a respawn. Use the comma key to change class.

To walk up to the IT consoles in local practice, press F10, enter the following command and close the console. Press F9 to go back to mid.

```text
setpos_exact 1410 362 544.03; setang -3 -170 0
```

For the [view across both IT gardens](https://volty13.github.io/greenline/#view/glasshouse), press F6 to enter flight from walking mode. Open the console with F10 and enter the following command. Press F9 to return to mid.

```text
setpos_exact 1342 1056 696; setang -3 -48 0
```

To start in the [briefing room](https://volty13.github.io/greenline/#view/briefblu), press F9 to return to walking mode, then F10. Use the command for your team. The blue world chart hangs between the two exits.

**RED**

```text
setpos_exact 4700 1280 576.03; setang -6 180 0
```

**BLU**

```text
setpos_exact -4700 -1280 576.03; setang -6 0 0
```

## Start at second

For a quick walk from IT to the point, press F9 to return to walking mode. Open the console with F10 and paste a command. Press Enter, close the console and walk straight ahead.

| Team | Console command |
| --- | --- |
| RED | `setpos_exact 1664 1636 704.03; setang -3 90 0` |
| BLU | `setpos_exact -1664 -1636 704.03; setang -3 -90 0` |

## Demo playback

In **Demos**, choose a Process F12 recording. **Frag movie** hides the HUD and lets you choose whether to show the weapon. **Full HUD** uses LightHUD. **Scenery only** hides players, their shadows and the weapon. Recorded effects such as explosions may still be visible.

The December 19 demo at 00-01-37 opens near mid at tick **12,233**. The October 4 demo at 21-21-39 opens at **12,797**. Choose **From start** for tick zero. To jump to the last points in those recordings, enter **54,230** or **24,150** without the comma.

For a fight over BLU second, use tick **60555** in the December recording. For a view over RED second, use **59125** in the October recording.

For the IT pass, jump to **95862** in the December recording. For a fight in the opposite lobby, use **19691** in the October recording.

During playback, F6 opens the demo controls, F7 pauses or resumes, F8 toggles the HUD and F9 toggles the weapon.

## Compare shots

Open **Corridors.html** in the local profile for 148 in-game comparisons. **Second** opens at the RED terrace. **Approaches** shows both ramps from the road. **Details** shows the boiler from the stairs, the ledge to mid, both types of glazing, forward resupply, the electrical cabinets and the briefing rooms. Choose **Stock TF2** to view the original map. **Previous** compares the yards and indoor lighting with earlier local builds. Drag the divider in **Main approach** to see the billboard disappear. The two marker views compare the empty frame and gray number against the finished wall and olive 02. Older scenes compare against **v1.2.0**. The [public showcase](https://volty13.github.io/greenline/) follows the published release.

To visit the same spot in local practice, select **TF2 camera** and copy the command. As Soldier, press F7, give the camera a moment to settle, then open F10 and paste the command. Press Enter and close the console. F9 returns you to walking mode at mid.

- See the [pine court](https://volty13.github.io/greenline/#view/brookblu) under the IT bridge and the [stair garden](https://volty13.github.io/greenline/#view/stairgarden) in sewer.
- Visit the [briefing room](https://volty13.github.io/greenline/#view/briefblu) and [spawn at second](https://volty13.github.io/greenline/#view/secondred).
- Compare the [courtyard](https://volty13.github.io/greenline/#view/mid), [freight containers](https://volty13.github.io/greenline/#view/freight) and [Last atrium](https://volty13.github.io/greenline/#view/lastcheck).

Keep Greenline.exe beside its own **tf** directory. All added map textures, models, sky and lighting are packed into **tf/maps/cp_process_f12.bsp**. Keep the original filename for demo playback. Close Greenline and start TF2 normally through Steam for online matches.
