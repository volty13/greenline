# Recessed floor grilles

Three non-solid StudioMDL meshes fit the six original grates at Process Last after mirroring. Each large grille has 54 chamfered rails running along X and 41 finer cross wires. The smaller grille uses 32 rails running along Y and 15 wires. The gasket and anodised metal lip extend down the inside of the original recess, while the top sits within 0.21 units of the original walking surface. Original collision stays intact.

The baked rail material follows the same skylight projection as the porcelain floor. Rebuild these meshes if the shared roof projection changes. Use these commands in Greenline/meshwork.

~~~powershell
& ..\kit\python-portable\python.exe -B .\build.py
& ..\kit\python-portable\python.exe -B .\check.py
~~~

For an offline raster proof through the assembled blades, add --render to check.py while the generated SMDs for the grille and the planting beds are still present. To verify the integrated package after assembly, run the following command.

~~~powershell
& ..\kit\python-portable\python.exe -B .\check.py --packed ..\build\cp_process_f12.bsp
~~~

The optional measure.py command compares a clean 16:9 screenshot at the saved camera angle with the original Greenline concept. It projects both sets of pixels into the same horizontal world coordinates and measures the spacing of the strongest lattice lines. Both the concept and the first in-engine test measured 4.214 units.

~~~powershell
& ..\kit\python-portable\python.exe -B .\measure.py ..\qa\r05\concept.png
~~~

Install only the materials and models from tf, then use props.json for RED and the automatic 180° mirror for BLU. Set the horizontal metalgrate013a2 surfaces at 468 and 480 to greenline/gl_void. Leave the unrelated vertical lattice material unchanged.
