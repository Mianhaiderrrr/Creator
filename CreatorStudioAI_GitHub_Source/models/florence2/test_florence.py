import os
import json
import time
import numpy as np
import onnxruntime as ort
from PIL import Image
from transformers import AutoTokenizer

MODEL = r"C:\CreatorStudioAI\models\florence2"
IMAGE = r"C:\CreatorStudioAI\projects\transcriptions\c6955aba-1096-44e7-906d-51636e081b62\scene_evidence\scene_001_before.jpg"

print("===== FLORENCE-2 INFERENCE TEST =====")

with open(os.path.join(MODEL, "generation_config.json"), encoding="utf-8") as f:
    gen_config = json.load(f)

options = ort.SessionOptions()
options.intra_op_num_threads = 4
options.inter_op_num_threads = 1
options.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL

def load_session(filename):
    path = os.path.join(MODEL, filename)
    print("Loading:", filename)
    return ort.InferenceSession(
        path,
        sess_options=options,
        providers=["CPUExecutionProvider"]
    )

start = time.time()

vision = load_session("vision_encoder_quantized.onnx")
embedding = load_session("embed_tokens_quantized.onnx")
encoder = load_session("encoder_model_quantized.onnx")
decoder = load_session("decoder_model_quantized.onnx")

tokenizer = AutoTokenizer.from_pretrained(
    MODEL,
    local_files_only=True
)

print("\n===== IMAGE PREPROCESSING =====")

image = Image.open(IMAGE).convert("RGB")
image = image.resize((768, 768), Image.Resampling.BICUBIC)

pixels = np.asarray(image, dtype=np.float32) / 255.0

mean = np.array([0.485, 0.456, 0.406], dtype=np.float32)
std = np.array([0.229, 0.224, 0.225], dtype=np.float32)

pixels = (pixels - mean) / std
pixel_values = np.transpose(pixels, (2, 0, 1))[None, ...]

print("Input shape:", pixel_values.shape)

print("\n===== VISION ENCODER =====")

image_features = vision.run(
    ["image_features"],
    {"pixel_values": pixel_values}
)[0]

print("Image features:", image_features.shape)

print("\n===== TEXT PROMPT =====")

prompt = "What does the image describe?"
tokens = tokenizer(prompt, return_tensors="np")

input_ids = tokens["input_ids"].astype(np.int64)
text_mask = tokens["attention_mask"].astype(np.int64)

print("Prompt IDs:", input_ids.tolist())

text_embeddings = embedding.run(
    ["inputs_embeds"],
    {"input_ids": input_ids}
)[0]

combined_embeddings = np.concatenate(
    [image_features, text_embeddings],
    axis=1
).astype(np.float32)

attention_mask = np.concatenate(
    [
        np.ones(
            (1, image_features.shape[1]),
            dtype=np.int64
        ),
        text_mask
    ],
    axis=1
)

print("Combined embeddings:", combined_embeddings.shape)
print("Attention mask:", attention_mask.shape)

print("\n===== TEXT ENCODER =====")

encoder_hidden = encoder.run(
    ["last_hidden_state"],
    {
        "inputs_embeds": combined_embeddings,
        "attention_mask": attention_mask
    }
)[0]

print("Encoder output:", encoder_hidden.shape)

print("\n===== AUTOREGRESSIVE DECODING =====")

decoder_start = int(gen_config["decoder_start_token_id"])
eos_id = int(gen_config["eos_token_id"])
forced_bos = gen_config.get("forced_bos_token_id")

decoder_ids = [decoder_start]
max_new_tokens = 24

for step in range(max_new_tokens):

    ids_array = np.array([decoder_ids], dtype=np.int64)

    decoder_embeddings = embedding.run(
        ["inputs_embeds"],
        {"input_ids": ids_array}
    )[0]

    logits = decoder.run(
        ["logits"],
        {
            "encoder_attention_mask": attention_mask,
            "encoder_hidden_states": encoder_hidden,
            "inputs_embeds": decoder_embeddings
        }
    )[0]

    if step == 0 and forced_bos is not None:
        next_token = int(forced_bos)
    else:
        next_token = int(np.argmax(logits[0, -1, :]))

    if next_token == eos_id:
        print("End token reached.")
        break

    decoder_ids.append(next_token)

    print("Generated token", step + 1, ":", next_token)

print("\n===== CAPTION RESULT =====")

caption = tokenizer.decode(
    decoder_ids,
    skip_special_tokens=True
).strip()

print("Caption:", caption)
print("Generated tokens:", len(decoder_ids) - 1)
print("Total seconds:", round(time.time() - start, 2))

if not caption:
    print("WARNING: Empty caption. Inference needs debugging.")

