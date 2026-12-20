
import os
import json
import numpy as np
import onnxruntime as ort
from PIL import Image
from transformers import AutoTokenizer

MODEL = r"C:\CreatorStudioAI\models\florence2"
PROJECT = r"C:\CreatorStudioAI\projects\transcriptions\c9e4e8ca-565e-4d00-851c-a316f3168eb1"

IMAGE_DIR = os.path.join(
    PROJECT, "scene_evidence", "filtered_review_30"
)

IMAGES = [
    "candidate_06_after.jpg",
    "candidate_10_after.jpg"
]

PROMPTS = [
    "Describe in detail what is shown in the image.",
    (
        "Describe the scene, including its setting, people, "
        "visible actions, important objects and background. "
        "Identify the environment when recognizable. Avoid "
        "vague descriptions and mention only details supported "
        "by the image."
    )
]

MAX_STEPS = 20

options = ort.SessionOptions()
options.intra_op_num_threads = 4

def load(name):
    return ort.InferenceSession(
        os.path.join(MODEL, name),
        sess_options=options,
        providers=["CPUExecutionProvider"]
    )

print("Loading model...")
tokenizer = AutoTokenizer.from_pretrained(
    MODEL, local_files_only=True
)

vision = load("vision_encoder_quantized.onnx")
embedding = load("embed_tokens_quantized.onnx")
encoder = load("encoder_model_quantized.onnx")
decoder = load("decoder_model_quantized.onnx")

mean = np.array([0.485, 0.456, 0.406], dtype=np.float32)
std = np.array([0.229, 0.224, 0.225], dtype=np.float32)

def trace(image_name, prompt):
    image_path = os.path.join(IMAGE_DIR, image_name)

    with Image.open(image_path) as im:
        im = im.convert("RGB").resize(
            (768, 768), Image.Resampling.BICUBIC
        )

    pixels = np.asarray(im, dtype=np.float32) / 255.0
    pixels = (pixels - mean) / std
    pixels = np.transpose(pixels, (2, 0, 1))[None, ...]

    image_features = vision.run(
        ["image_features"], {"pixel_values": pixels}
    )[0]

    tokens = tokenizer(prompt, return_tensors="np")
    input_ids = tokens["input_ids"].astype(np.int64)
    text_mask = tokens["attention_mask"].astype(np.int64)

    text_embeddings = embedding.run(
        ["inputs_embeds"], {"input_ids": input_ids}
    )[0]

    combined = np.concatenate(
        [image_features, text_embeddings], axis=1
    ).astype(np.float32)

    mask = np.concatenate([
        np.ones(
            (1, image_features.shape[1]), dtype=np.int64
        ),
        text_mask
    ], axis=1)

    hidden = encoder.run(
        ["last_hidden_state"],
        {"inputs_embeds": combined, "attention_mask": mask}
    )[0]

    # Florence-2 generation configuration:
    # decoder_start_token_id = 2
    # forced_bos_token_id = 0
    decoder_ids = np.array([[2, 0]], dtype=np.int64)

    print("\nIMAGE:", image_name)
    print("PROMPT:", prompt)
    print("TRACE:")

    generated = []

    for step in range(MAX_STEPS):
        decoder_embeddings = embedding.run(
            ["inputs_embeds"], {"input_ids": decoder_ids}
        )[0]

        logits = decoder.run(
            ["logits"],
            {
                "encoder_attention_mask": mask,
                "encoder_hidden_states": hidden,
                "inputs_embeds": decoder_embeddings
            }
        )[0]

        scores = logits[0, -1]
        next_id = int(np.argmax(scores))
        token_text = tokenizer.decode(
            [next_id], skip_special_tokens=False
        )

        print(
            "Step", step + 1,
            "| ID:", next_id,
            "| Token:", repr(token_text),
            "| Score:", float(scores[next_id])
        )

        if next_id == 2:
            print("EOS reached.")
            break

        generated.append(next_id)

        decoder_ids = np.concatenate(
            [
                decoder_ids,
                np.array([[next_id]], dtype=np.int64)
            ],
            axis=1
        )

    print(
        "GENERATED TEXT:",
        tokenizer.decode(generated, skip_special_tokens=True)
    )

for image_name in IMAGES:
    for prompt in PROMPTS:
        trace(image_name, prompt)
