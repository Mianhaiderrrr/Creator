import os
from PIL import Image, ImageStat

folder = r"C:\CreatorStudioAI\projects\transcriptions\c6955aba-1096-44e7-906d-51636e081b62\scene_evidence"

print("===== FRAME QUALITY REPORT =====")

for name in sorted(os.listdir(folder)):
    if not name.lower().endswith(".jpg"):
        continue

    path = os.path.join(folder, name)

    try:
        image = Image.open(path).convert("RGB")
        stats = ImageStat.Stat(image)
        brightness = sum(stats.mean) / 3
        contrast = sum(stats.stddev) / 3

        valid = brightness > 3 and contrast > 3

        print(
            f"{name:25} "
            f"size={os.path.getsize(path):6} "
            f"dimensions={str(image.size):14} "
            f"brightness={brightness:7.2f} "
            f"contrast={contrast:7.2f} "
            f"valid={valid}"
        )
    except Exception as error:
        print(name, "ERROR:", error)
