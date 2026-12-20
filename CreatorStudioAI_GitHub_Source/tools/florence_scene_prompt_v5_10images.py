
import os
import json
import time
import numpy as np
import onnxruntime as ort
from PIL import Image
from transformers import AutoTokenizer

MODEL = r"C:\CreatorStudioAI\models\florence2"
PROJECT = r"C:\CreatorStudioAI\projects\transcriptions\c9e4e8ca-565e-4d00-851c-a316f3168eb1"

IMAGE_DIR = os.path.join(
    PROJECT, "scene_evidence", "filtered_review_30"
)

OUTPUT = os.path.join(
    PROJECT, "scene_evidence",
    "florence_scene_prompt_v5_10images_results.json"
)

IMAGES = [
    "candidate_01_after.jpg",
    "candidate_02_after.jpg",
    "candidate_03_after.jpg",
    "candidate_04_after.jpg",
    "candidate_05_after.jpg",
    "candidate_06_after.jpg",
    "candidate_07_after.jpg",
    "candidate_08_after.jpg",
    "candidate_09_after.jpg",
    "candidate_10_after.jpg"
]

PROMPTS = [
    "Describe in detail what is shown in the image.",
    "Describe the image, including the setting, people, activities and important objects.",
    "Describe the main scene and its important visual details. Include the setting, people, visible actions and distinctive objects. Avoid repeating details."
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
    MODEL, local_files_only=True
)

vision = load("vision_encoder_quantized.onnx")
embedding = load("embed_tokens_quantized.onnx")
encoder = load("encoder_model_quantized.onnx")
decoder = load("decoder_model_quantized.onnx")

mean = np.array([0.485, 0.456, 0.406], dtype=np.float32)
std = np.array([0.229, 0.224, 0.225], dtype=np.float32)

results = []

def generate(image_name, prompt):
    image_path = os.path.join(IMAGE_DIR, image_name)

    with Image.open(image_path) as im:
        im = im.convert("RGB").resize(
            (768, 768), Image.Resampling.BICUBIC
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
        "prompt": prompt,
        "caption": caption,
        "generated_tokens": len(generated),
        "eos_reached": eos_reached,
        "generation_seconds": elapsed
    }

for image_name in IMAGES:
    for prompt in PROMPTS:
        print("\nTesting:", image_name)
        print("Prompt:", prompt)

        result = generate(image_name, prompt)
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

print("\nTEST COMPLETE")
print("Results saved to:", OUTPUT)

