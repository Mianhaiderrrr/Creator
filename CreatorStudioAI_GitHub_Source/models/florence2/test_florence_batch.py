import os
import json
import time
import numpy as np
import onnxruntime as ort
from PIL import Image
from transformers import AutoTokenizer

MODEL = r"C:\CreatorStudioAI\models\florence2"
FOLDER = r"C:\CreatorStudioAI\projects\transcriptions\c6955aba-1096-44e7-906d-51636e081b62\scene_evidence"

FRAMES = [
    "scene_001_before.jpg",
    "scene_003_before.jpg",
    "scene_004_after.jpg",
]

with open(os.path.join(MODEL, "generation_config.json"), encoding="utf-8") as f:
    config = json.load(f)

options = ort.SessionOptions()
options.intra_op_num_threads = 4
options.inter_op_num_threads = 1
options.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL

def load(name):
    return ort.InferenceSession(
        os.path.join(MODEL, name),
        sess_options=options,
        providers=["CPUExecutionProvider"]
    )

print("===== LOADING FLORENCE-2 =====")
start = time.time()

vision = load("vision_encoder_quantized.onnx")
embedding = load("embed_tokens_quantized.onnx")
encoder = load("encoder_model_quantized.onnx")
decoder = load("decoder_model_quantized.onnx")

tokenizer = AutoTokenizer.from_pretrained(
    MODEL,
    local_files_only=True
)

print("Models loaded in", round(time.time() - start, 2), "seconds")

def analyze_frame(filename):
    print("\n" + "=" * 55)
    print("FRAME:", filename)

    path = os.path.join(FOLDER, filename)
    image = Image.open(path).convert("RGB")
    image = image.resize((768, 768), Image.Resampling.BICUBIC)

    pixels = np.asarray(image, dtype=np.float32) / 255.0
    mean = np.array([0.485, 0.456, 0.406], dtype=np.float32)
    std = np.array([0.229, 0.224, 0.225], dtype=np.float32)

    pixels = (pixels - mean) / std
    pixel_values = np.transpose(pixels, (2, 0, 1))[None, ...]

    image_features = vision.run(
        ["image_features"],
        {"pixel_values": pixel_values}
    )[0]

    prompt = "What does the image describe?"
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
            np.ones((1, image_features.shape[1]), dtype=np.int64),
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

    decoder_ids = [int(config["decoder_start_token_id"])]
    eos = int(config["eos_token_id"])
    forced_bos = config.get("forced_bos_token_id")

    for step in range(40):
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
            break

        decoder_ids.append(next_token)

    caption = tokenizer.decode(
        decoder_ids,
        skip_special_tokens=True
    ).strip()

    print("CAPTION:", caption)
    print("Generated tokens:", len(decoder_ids) - 1)

for frame in FRAMES:
    analyze_frame(frame)

print("\n===== TEST COMPLETE =====")
