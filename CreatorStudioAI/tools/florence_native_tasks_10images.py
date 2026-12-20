import os
import json
import time
import numpy as np
import onnxruntime as ort
from PIL import Image
from transformers import AutoTokenizer

MODEL = r"C:\CreatorStudioAI\models\florence2"
PROJECT = r"C:\CreatorStudioAI\projects\transcriptions\c9e4e8ca-565e-4d00-851c-a316f3168eb1"

IMAGE_DIR = os.path.join(PROJECT, "scene_evidence", "filtered_review_30")

OUTPUT = os.path.join(
    PROJECT,
    "scene_evidence",
    "florence_native_tasks_10images_results.json"
)

IMAGES = [
    f"candidate_{i:02d}_after.jpg"
    for i in range(1, 11)
]

TASKS = [
    ("baseline", "Describe in detail what is shown in the image."),
    ("native_cap", "<cap>"),
    ("native_dcap", "<dcap>"),
    ("native_ncap", "<ncap>")
]

MAX_NEW_TOKENS = 80
EOS_TOKEN_ID = 2

options = ort.SessionOptions()
options.intra_op_num_threads = 4

def load(name):
    return ort.InferenceSession(
        os.path.join(MODEL, name),
        sess_options=options,
        providers=["CPUExecutionProvider"]
    )

print("Loading Florence-2...")

tokenizer = AutoTokenizer.from_pretrained(
    MODEL,
    local_files_only=True
)

vision = load("vision_encoder_quantized.onnx")
embedding = load("embed_tokens_quantized.onnx")
encoder = load("encoder_model_quantized.onnx")
decoder = load("decoder_model_quantized.onnx")

mean = np.array([0.485, 0.456, 0.406], dtype=np.float32)
std = np.array([0.229, 0.224, 0.225], dtype=np.float32)

results = []

def generate(image_name, task_name, prompt):
    image_path = os.path.join(IMAGE_DIR, image_name)

    with Image.open(image_path) as im:
        im = im.convert("RGB").resize(
            (768, 768),
            Image.Resampling.BICUBIC
        )

    pixels = np.asarray(im, dtype=np.float32) / 255.0
    pixels = (pixels - mean) / std
    pixels = np.transpose(pixels, (2, 0, 1))[None, ...]

    image_features = vision.run(
        ["image_features"],
        {"pixel_values": pixels}
    )[0]

    tokens = tokenizer(prompt, return_tensors="np")
    input_ids = tokens["input_ids"].astype(np.int64)
    text_mask = tokens["attention_mask"].astype(np.int64)

    text_embeddings = embedding.run(
        ["inputs_embeds"],
        {"input_ids": input_ids}
    )[0]

    combined = np.concatenate(
        [image_features, text_embeddings],
        axis=1
    ).astype(np.float32)

    mask = np.concatenate(
        [
            np.ones(
                (1, image_features.shape[1]),
                dtype=np.int64
            ),
            text_mask
        ],
        axis=1
    )

    hidden = encoder.run(
        ["last_hidden_state"],
        {
            "inputs_embeds": combined,
            "attention_mask": mask
        }
    )[0]

    decoder_ids = np.array([[2, 0]], dtype=np.int64)
    generated = []
    eos_reached = False

    start = time.time()

    for _ in range(MAX_NEW_TOKENS):
        decoder_embeddings = embedding.run(
            ["inputs_embeds"],
            {"input_ids": decoder_ids}
        )[0]

        logits = decoder.run(
            ["logits"],
            {
                "encoder_attention_mask": mask,
                "encoder_hidden_states": hidden,
                "inputs_embeds": decoder_embeddings
            }
        )[0]

        next_id = int(np.argmax(logits[0, -1]))

        if next_id == EOS_TOKEN_ID:
            eos_reached = True
            break

        generated.append(next_id)

        decoder_ids = np.concatenate(
            [
                decoder_ids,
                np.array([[next_id]], dtype=np.int64)
            ],
            axis=1
        )

    elapsed = round(time.time() - start, 3)

    caption = tokenizer.decode(
        generated,
        skip_special_tokens=True
    )

    return {
        "image": image_name,
        "task": task_name,
        "prompt": prompt,
        "input_token_ids": input_ids[0].tolist(),
        "caption": caption,
        "generated_tokens": len(generated),
        "eos_reached": eos_reached,
        "generation_seconds": elapsed
    }

print("\n===== NATIVE TASK TOKEN CHECK =====")

for task_name, prompt in TASKS:
    ids = tokenizer(
        prompt,
        add_special_tokens=False
    )["input_ids"]

    print(task_name, "|", prompt, "| IDs:", ids)

print("\n===== RUNNING 40 INFERENCES =====")

for image_name in IMAGES:
    for task_name, prompt in TASKS:
        print("\nImage:", image_name)
        print("Task:", task_name)

        result = generate(image_name, task_name, prompt)
        results.append(result)

        print("Caption:", result["caption"])
        print("Tokens:", result["generated_tokens"])
        print("EOS:", result["eos_reached"])
        print("Time:", result["generation_seconds"])

        with open(OUTPUT, "w", encoding="utf-8") as f:
            json.dump(
                {"results": results},
                f,
                indent=2,
                ensure_ascii=False
            )

print("\n===== TEST COMPLETE =====")
print("Total results:", len(results))
print("All EOS:", sum(r["eos_reached"] for r in results))
print("Results saved:", OUTPUT)
