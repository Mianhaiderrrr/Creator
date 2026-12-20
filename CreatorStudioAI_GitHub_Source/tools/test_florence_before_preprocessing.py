from pathlib import Path
from PIL import Image
import json

SOURCE = Path(r"C:\CreatorStudioAI\projects\transcriptions\c9e4e8ca-565e-4d00-851c-a316f3168eb1\scene_evidence\filtered_review_30")
OUTPUT = Path(r"C:\CreatorStudioAI\tools\florence_preprocessing_comparison")

SIZE = 768
PADDING_COLOR = (124, 116, 104)

results = []

for index in range(1, 11):
    name = f"candidate_{index:02d}_before.jpg"
    source_path = SOURCE / name

    if not source_path.exists():
        print(f"SKIP: Missing {name}")
        continue

    with Image.open(source_path) as original:
        image = original.convert("RGB")
        width, height = image.size

        stretched_path = OUTPUT / f"candidate_{index:02d}_before_stretched.jpg"
        preserved_path = OUTPUT / f"candidate_{index:02d}_before_preserved.jpg"
        neutral_path = OUTPUT / f"candidate_{index:02d}_before_neutral.jpg"

        if stretched_path.exists() or preserved_path.exists() or neutral_path.exists():
            print(f"SKIP: Existing output detected for {name}")
            continue

        image.resize((SIZE, SIZE), Image.Resampling.BICUBIC).save(
            stretched_path, quality=95
        )

        scale = min(SIZE / width, SIZE / height)
        new_width = round(width * scale)
        new_height = round(height * scale)

        resized = image.resize(
            (new_width, new_height),
            Image.Resampling.BICUBIC
        )

        preserved = Image.new("RGB", (SIZE, SIZE), (0, 0, 0))
        neutral = Image.new("RGB", (SIZE, SIZE), PADDING_COLOR)

        left = (SIZE - new_width) // 2
        top = (SIZE - new_height) // 2

        preserved.paste(resized, (left, top))
        neutral.paste(resized, (left, top))

        preserved.save(preserved_path, quality=95)
        neutral.save(neutral_path, quality=95)

        results.append({
            "source": name,
            "original_size": [width, height],
            "resized_size": [new_width, new_height],
            "output_size": [SIZE, SIZE],
            "padding_rgb": list(PADDING_COLOR)
        })

        print(f"OK: {name} | generated 3 variants")

metadata = OUTPUT / "before_preprocessing_metadata.json"
metadata.write_text(json.dumps(results, indent=2), encoding="utf-8")

print(f"\nGenerated source frames: {len(results)}")
print(f"Generated variants: {len(results) * 3}")
print(f"Metadata: {metadata}")
