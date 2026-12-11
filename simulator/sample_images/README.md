# Sample leaf images for the simulated pest camera

The camera unit picks a random image from this folder and uploads it as if
the robot's camera had taken it. `healthy/` and `diseased/` subfolders let the
Demo Control Panel's "Pest spotted" scenario send a diseased leaf on purpose
(`--subfolder diseased`).

The files here now are generated placeholders
(`python tools/make_placeholder_images.py`). Before the demo, replace them with
real test images from the public PlantVillage dataset, keeping the
`healthy/` and `diseased/` split. Keep each image under 5 MB (JPEG or PNG).
