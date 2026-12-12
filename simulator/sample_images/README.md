# Sample leaf images for the simulated pest camera

The camera unit picks a random image from this folder and uploads it as if
the robot's camera had taken it. `healthy/` and `diseased/` subfolders let the
Demo Control Panel's "Pest spotted" scenario send a diseased leaf on purpose
(`--subfolder diseased`).

The committed files are generated placeholders
(`python tools/make_placeholder_images.py`). For real photos, run:

```bash
pip install datasets pillow
python tools/fetch_leaf_images.py --per-class 3 --crops tomato potato pepper
```

It streams a few images per class from PlantVillage (CC BY-SA 3.0) and
PlantDoc field photos (CC BY 4.0), saves them here with their true label and
license in `labels.csv`, and the camera then uses them instead of the
placeholders. These images are git-ignored. Keep each under 5 MB.
