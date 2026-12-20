import os
import json
import time
from pathlib import Path

import numpy as np
import onnxruntime as ort
from PIL import Image
from transformers import AutoTokenizer

MODEL = Path(r"C:\CreatorStudioAI\models\florence2")
INPUT = Path(r"C:\CreatorStudioAI\tools\florence_preprocessing_comparison")
OUTPUT = INPUT / "florence_inference_comparison_60.json"

PROMPT = "What does the image describe?"
MAX_TOKENS = 40

print("===== LOADING FLORENCE-2 =====", flush=True)

options = ort.SessionOptions()
options.intra_op_num_threads = 4
options.inter_op_num_threads = 1
options.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL

def load_model(name):
    path = MODEL / name
    if not path.is_file():
        raise FileNotFoundError(str(path))
    return ort.InferenceSession(
        str(path),
        sess_options=options,
        providers=["CPUExecutionProvider"]
    )

vision = load_model("vision_encoder_quantized.onnx")
embedding = load_model("embed_tokens_quantized.onnx")
encoder = load_model("encoder_model_quantized.onnx")
decoder = load_model("decoder_model_quantized.onnx")

tokenizer = AutoTokenizer.from_pretrained(
    str(MODEL),
    local_files_only=True
)

with open(MODEL / "generation_config.json", "r", encoding="utf-8") as f:
    config = json.load(f)

mean = np.array([0.485, 0.456, 0.406], dtype=np.float32)
std = np.array([0.229, 0.224, 0.225], dtype=np.float32)

tokens = tokenizer(PROMPT, return_tensors="np")
input_ids = tokens["input_ids"].astype(np.int64)
text_mask = tokens["attention_mask"].astype(np.int64)

print("Models loaded successfully.", flush=True)
print("===== RUNNING 60 INFERENCES =====", flush=True)

results = []

images = sorted(INPUT.glob("candidate_*_*.jpg"))

if len(images) != 60:
    raise RuntimeError(
        f"Expected 60 prepared images, found {len(images)}"
    )

for index, path in enumerate(images, 1):
    if path.stem.endswith("_preserved"):
        method = "preserved"
    elif path.stem.endswith("_stretched"):
        method = "stretched"
    elif path.stem.endswith("_neutral"):
        method = "neutral"
    else:
        raise RuntimeError(f"Unknown preprocessing method: {path.name}")

    started = time.time()

    try:
        with Image.open(path) as source:
            image = source.convert("RGB")

        pixels = np.asarray(image, dtype=np.float32) / 255.0
        pixels = (pixels - mean) / std
        pixel_values = np.transpose(
            pixels, (2, 0, 1)
        )[None, ...]

        image_features = vision.run(
            ["image_features"],
            {"pixel_values": pixel_values}
        )[0]

        text_embeddings = embedding.run(
            ["inputs_embeds"],
            {"input_ids": input_ids}
        )[0]

        combined = np.concatenate(
            [image_features, text_embeddings],
            axis=1
        ).astype(np.float32)

        mask = np.concatenate([
            np.ones(
                (1, image_features.shape[1]),
                dtype=np.int64
            ),
            text_mask
        ], axis=1)

        hidden = encoder.run(
            ["last_hidden_state"],
            {
                "inputs_embeds": combined,
                "attention_mask": mask
            }
        )[0]

        decoder_ids = [
            int(config["decoder_start_token_id"])
        ]

        eos = int(config["eos_token_id"])
        forced_bos = config.get("forced_bos_token_id")
        eos_reached = False

        for step in range(MAX_TOKENS):
            ids = np.array([decoder_ids], dtype=np.int64)

            decoder_embeddings = embedding.run(
                ["inputs_embeds"],
                {"input_ids": ids}
            )[0]

            logits = decoder.run(
                ["logits"],
                {
                    "encoder_attention_mask": mask,
                    "encoder_hidden_states": hidden,
                    "inputs_embeds": decoder_embeddings
                }
            )[0]

            if step == 0 and forced_bos is not None:
                next_token = int(forced_bos)
            else:
                next_token = int(np.argmax(logits[0, -1, :]))

            if next_token == eos:
                eos_reached = True
                break

            decoder_ids.append(next_token)

        caption = tokenizer.decode(
            decoder_ids,
            skip_special_tokens=True
        ).strip()

        elapsed = round(time.time() - started, 3)

        record = {
            "image": path.name,
            "candidate": path.stem.split("_")[1],
            "frame_position": path.stem.split("_")[2],
            "method": method,
            "caption": caption,
            "seconds": elapsed,
            "tokens": len(decoder_ids) - 1,
            "eos_reached": eos_reached,
            "status": "success"
        }

        print(
            f"[{index}/60] {path.name} | "
            f"{elapsed}s | EOS={eos_reached}",
            flush=True
        )
        print("CAPTION:", caption, flush=True)

    except Exception as exc:
        record = {
            "image": path.name,
            "method": method,
            "status": "error",
            "error": str(exc)
        }
        print("ERROR:", path.name, str(exc), flush=True)

    results.append(record)

OUTPUT.write_text(
    json.dumps(results, indent=2, ensure_ascii=False),
    encoding="utf-8"
)

print("\n===== COMPARISON SUMMARY =====")

for method in ["stretched", "preserved", "neutral"]:
    subset = [
        r for r in results
        if r.get("method") == method
        and r.get("status") == "success"
    ]

    if subset:
        print("\nMETHOD:", method)
        print("Successful:", len(subset))
        print(
            "Average seconds:",
            round(
                sum(r["seconds"] for r in subset) / len(subset),
                3
            )
        )
        print(
            "EOS reached:",
            sum(r["eos_reached"] for r in subset),
            "/",
            len(subset)
        )

print("\nResults saved:", OUTPUT)



