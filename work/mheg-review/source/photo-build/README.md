# User photo crops

Photo.zip is a user-provided collection of 138 owned photographs, kept outside the
application. All originals were reviewed via contact sheets; crops.json records the
selected focal centre for every image. Existing backgrounds 1–7 remain unchanged.
New photos follow archive order as 8.jpg–145.jpg.

With build-time Python/Pillow available, run once into a clean destination:

    python3 photo-build/import_photos.py /absolute/path/to/Photo.zip

The script refuses to overwrite files. It performs EXIF orientation correction,
selected 16:9 crop and Lanczos resize to 1920×1080, exports progressive JPEG without
original EXIF/GPS, and records source/crop/hash in web/backgrounds/photo-import.json.
There is no generative editing, retouching or runtime Pillow dependency.
Backgrounds.js lists the 168 numeric files (1.jpg–7.jpg original, 8.jpg–145.jpg
from Photo.zip, 146.jpg–158.jpg from the 2026-12-21 upload batch, and 159.jpg–168.jpg
from the 2026-12-24 upload batch recorded in web/backgrounds/photo-import.json);
tests verify the complete selection.
