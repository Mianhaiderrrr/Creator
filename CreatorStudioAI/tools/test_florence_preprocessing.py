from pathlib import Path
from PIL import Image, ImageOps
import numpy as np
import json

SOURCE = Path(
    r"C:\CreatorStudioAI\projects\transcriptions\c9e4e8ca-565e-4d00-851c-a316f3168eb1\scene_evidence\filtered_review_30"
)

OUTPUT = Path(
    r"C:\CreatorStudioAI\tools\florence_preprocessing_comparison"
)

OUTPUT.mkdir(parents=True, exist_ok=True)

MEAN = np.array([0.485, 0.456, 0.406], dtype=np.float32)
STD = np.array([0.229, 0.224, 0.225], dtype=np.float32)

results = []

for path in sorted(SOURCE.glob("candidate_*_after.jpg")):
    with Image.open(path) as source:
        original = source.convert("RGB")

        # Method A: current production preprocessing
        stretched = original.resize(
            (768, 768),
            Image.Resampling.BICUBIC
        )

        # Method B: preserve aspect ratio and pad to 768x768
        preserved = ImageOps.contain(
            original,
            (768, 768),
            method=Image.Resampling.BICUBIC
        )

        canvas = Image.new("RGB", (768, 768), (0, 0, 0))

        x = (768 - preserved.width) // 2
        y = (768 - preserved.height) // 2

        canvas.paste(preserved, (x, y))

        stretched_path = OUTPUT / f"{path.stem}_stretched.jpg"
        preserved_path = OUTPUT / f"{path.stem}_preserved.jpg"

        stretched.save(stretched_path, quality=95)
        canvas.save(preserved_path, quality=95)

        for method, image in [
            ("stretched", stretched),
            ("preserved", canvas)
        ]:
            pixels = np.asarray(image, dtype=np.float32) / 255.0
            normalized = (pixels - MEAN) / STD
            tensor = np.transpose(normalized, (2, 0, 1))[None, ...]

            results.append({
                "image": path.name,
                "method": method,
                "original_size": list(original.size),
                "processed_size": list(image.size),
                "tensor_shape": list(tensor.shape),
                "padding_color": "black" if method == "preserved" else None
            })

report = OUTPUT / "preprocessing_comparison.json"
report.write_text(
    json.dumps(results, indent=2),
    encoding="utf-8"
)

print("===== PREPROCESSING COMPARISON PREPARED =====")
print("Images:", len(results) // 2)
print("Methods: stretched, preserved")
print("Output:", OUTPUT)
print("Report:", report)
print("Production worker modified: NO")
