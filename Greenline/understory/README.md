# Underfloor bamboo

Three sunken conservatories replace the maintenance equipment beneath the Process F12 grates. Each team gets two large beds, a smaller bed by the entrance and 75 individually branched bamboo culms. The 3D plants, ceramic gravel and recessed lighting sit between 337.2 and 461.8 units high. The original metal mesh begins at 468. Every added model is a visual-only static prop.

## Build and verification

Run these commands from Greenline/understory in PowerShell.

~~~powershell
& ..\kit\python-portable\python.exe -B .\build.py
& ..\kit\python-portable\python.exe -B .\check.py --render
~~~

StudioMDL writes the six local models to tf/models/greenline. The shaders and VTFs use tf/materials/models/greenline. The checker validates model headers, materials, checksums, transformed vertices, lightwell clearance, mirrored leaf references and brush intersections. The optional render uses the shared garden rasterizer and the shell grate texture. It produces design proofs under stems. TF2 applies its own exposure and lightmaps in play.

## Integration

Use the six placements in props.json for RED, then mirror them with a 180° rotation about the world origin for BLU. hide.json includes both teams. Replace only those non-solid instances with the blank fitting from survey. Every original slot remains in place. The model compiler is the only consumer of tf/gameinfo.txt in this directory.

The plinth channels are independent of the upper glass installation. materials.py sets the tone of the opal walls, moss, aluminium highlights and foliage, including soft cast shadows projected from the final bamboo mesh. The seed values in build.py reproduce the individual plants.
