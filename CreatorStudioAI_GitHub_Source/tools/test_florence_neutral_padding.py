from pathlib import Path
from PIL import Image
import json

SOURCE = Path(r"C:\CreatorStudioAI\projects\transcriptions\c9e4e8ca-565e-4d00-851c-a316f3168eb1\scene_evidence\filtered_review_30")
OUTPUT = Path(r"C:\CreatorStudioAI\tools\florence_preprocessing_comparison")

SIZE = 768
PADDING_COLOR = (124, 116, 104)

OUTPUT.mkdir(parents=True, exist_ok=True)

results = []

for index in range(1, 11):
    name = f"candidate_{index:02d}_after.jpg"
    source_path = SOURCE / name

    if not source_path.exists():
        print(f"SKIP: Missing {name}")
        continue

    with Image.open(source_path) as original:
        image = original.convert("RGB")
        width, height = image.size

        scale = min(SIZE / width, SIZE / height)
        new_width = round(width * scale)
        new_height = round(height * scale)

        resized = image.resize(
            (new_width, new_height),
            Image.Resampling.BICUBIC
        )

        canvas = Image.new(
            "RGB",
            (SIZE, SIZE),
            PADDING_COLOR
        )

        left = (SIZE - new_width) // 2
        top = (SIZE - new_height) // 2

        canvas.paste(resized, (left, top))

        output_path = OUTPUT / f"candidate_{index:02d}_after_neutral.jpg"
        canvas.save(output_path, quality=95)

        results.append({
            "file": output_path.name,
            "original_size": [width, height],
            "resized_size": [new_width, new_height],
            "output_size": [SIZE, SIZE],
            "padding_rgb": list(PADDING_COLOR)
        })

        print(f"OK: {output_path.name} | {width}x{height} -> {SIZE}x{SIZE}")

metadata = OUTPUT / "neutral_padding_metadata.json"
metadata.write_text(json.dumps(results, indent=2), encoding="utf-8")

print(f"\nGenerated: {len(results)} images")
print(f"Metadata: {metadata}")
