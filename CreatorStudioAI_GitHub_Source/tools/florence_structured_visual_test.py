import os
import json
import time
import numpy as np
import onnxruntime as ort
from PIL import Image
from transformers import AutoTokenizer

MODEL = r"C:\CreatorStudioAI\models\florence2"

IMAGE_DIR = (
    r"C:\CreatorStudioAI\projects\transcriptions"
    r"\c9e4e8ca-565e-4d00-851c-a316f3168eb1"
    r"\scene_evidence\filtered_review_30"
)

OUTPUT = os.path.join(
    IMAGE_DIR, "florence_structured_visual_results.json"
)

PROMPT = "Describe the image using these labels: Subject: main visible person or object. Action: what is visibly happening. Environment: surroundings and setting. Objects: important visible objects. Uncertainty: details that are unclear. Mention only details supported by the image."
MAX_NEW_TOKENS = 120


def main():
    if os.path.exists(OUTPUT):
        raise FileExistsError("Refusing to overwrite: " + OUTPUT)

    files = sorted([
        f for f in os.listdir(IMAGE_DIR)
        if f.lower().endswith((".jpg", ".jpeg", ".png"))
        and f.lower() != "contact_sheet.jpg"
    ])

    if not files:
        raise RuntimeError("No individual images found.")

    print("Images found:", len(files), flush=True)

    with open(
        os.path.join(MODEL, "generation_config.json"),
        encoding="utf-8"
    ) as f:
        config = json.load(f)

    options = ort.SessionOptions()
    options.intra_op_num_threads = 4
    options.inter_op_num_threads = 1
    options.graph_optimization_level = (
        ort.GraphOptimizationLevel.ORT_ENABLE_ALL
    )

    def load(name):
        return ort.InferenceSession(
            os.path.join(MODEL, name),
            sess_options=options,
            providers=["CPUExecutionProvider"]
        )

    print("Loading models...", flush=True)
    start = time.time()

    vision = load("vision_encoder_quantized.onnx")
    embedding = load("embed_tokens_quantized.onnx")
    encoder = load("encoder_model_quantized.onnx")
    decoder = load("decoder_model_quantized.onnx")

    tokenizer = AutoTokenizer.from_pretrained(
        MODEL, local_files_only=True
    )

    print("Models loaded:", round(time.time() - start, 2), "seconds")

    text = tokenizer(PROMPT, return_tensors="np")
    input_ids = text["input_ids"].astype(np.int64)
    text_mask = text["attention_mask"].astype(np.int64)

    mean = np.array([0.485, 0.456, 0.406], dtype=np.float32)
    std = np.array([0.229, 0.224, 0.225], dtype=np.float32)

    results = []

    for index, filename in enumerate(files, 1):
        path = os.path.join(IMAGE_DIR, filename)
        print(f"\n[{index}/{len(files)}] {filename}", flush=True)

        with Image.open(path) as source:
            image = source.convert("RGB")
            image = image.resize(
                (768, 768), Image.Resampling.BICUBIC
            )

        pixels = np.asarray(image, dtype=np.float32) / 255.0
        pixels = (pixels - mean) / std
        pixel_values = np.transpose(
            pixels, (2, 0, 1)
        )[None, ...].astype(np.float32)

        image_features = vision.run(
            ["image_features"],
            {"pixel_values": pixel_values}
        )[0]

        text_embeddings = embedding.run(
            ["inputs_embeds"],
            {"input_ids": input_ids}
        )[0]

        combined = np.concatenate(
            [image_features, text_embeddings], axis=1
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

        tokens = [int(config["decoder_start_token_id"])]
        eos = int(config["eos_token_id"])
        forced_bos = config.get("forced_bos_token_id")
        ended = False

        start = time.time()

        for step in range(MAX_NEW_TOKENS):
            ids = np.array([tokens], dtype=np.int64)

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
                next_token = int(
                    np.argmax(logits[0, -1, :])
                )

            if next_token == eos:
                ended = True
                break

            tokens.append(next_token)

        elapsed = round(time.time() - start, 3)

        caption = tokenizer.decode(
            tokens, skip_special_tokens=True
        ).strip()

        results.append({
            "filename": filename,
            "caption": caption,
            "token_ids": tokens,
            "ended_with_eos": ended,
            "generation_seconds": elapsed
        })

        print(
            "Time:", elapsed,
            "seconds | Caption:", caption,
            flush=True
        )

    output = {
        "status": "completed",
        "prompt": PROMPT,
        "decoding": "greedy",
        "max_new_tokens": MAX_NEW_TOKENS,
        "image_count": len(results),
        "results": results
    }

    with open(OUTPUT, "w", encoding="utf-8") as f:
        json.dump(output, f, indent=2, ensure_ascii=False)

    print("\n===== TEST COMPLETE =====")
    print("Images processed:", len(results))
    print("Output:", OUTPUT)


if __name__ == "__main__":
    main()


