import os
import json
import numpy as np
import onnxruntime as ort
from PIL import Image
from transformers import AutoTokenizer

model = r"C:\CreatorStudioAI\models\florence2"
project = r"C:\CreatorStudioAI\projects\transcriptions\c9e4e8ca-565e-4d00-851c-a316f3168eb1"
work = os.path.join(project, "scene_evidence", "florence_caption_task_test")

with open(os.path.join(work, "interior_samples_v2.json"), encoding="utf-8") as f:
    samples = json.load(f)["samples"]

sample = samples[0]
image_path = os.path.join(work, "scene_evidence", "interior_samples_v2", sample["filename"])

tokenizer = AutoTokenizer.from_pretrained(model, local_files_only=True)

options = ort.SessionOptions()
options.intra_op_num_threads = 4

def load(name):
    return ort.InferenceSession(
        os.path.join(model, name),
        sess_options=options,
        providers=["CPUExecutionProvider"]
    )

print("Loading ONNX sessions...")
vision = load("vision_encoder_quantized.onnx")
embedding = load("embed_tokens_quantized.onnx")
encoder = load("encoder_model_quantized.onnx")
decoder = load("decoder_model_quantized.onnx")

mean = np.array([0.485, 0.456, 0.406], dtype=np.float32)
std = np.array([0.229, 0.224, 0.225], dtype=np.float32)

with Image.open(image_path) as im:
    im = im.convert("RGB").resize((768, 768), Image.Resampling.BICUBIC)

pixels = np.asarray(im, dtype=np.float32) / 255.0
pixels = (pixels - mean) / std
pixels = np.transpose(pixels, (2, 0, 1))[None, ...]

image_features = vision.run(["image_features"], {"pixel_values": pixels})[0]

tokens = tokenizer("<CAPTION>", return_tensors="np")
input_ids = tokens["input_ids"].astype(np.int64)
text_mask = tokens["attention_mask"].astype(np.int64)
text_embeddings = embedding.run(["inputs_embeds"], {"input_ids": input_ids})[0]

combined = np.concatenate([image_features, text_embeddings], axis=1).astype(np.float32)
mask = np.concatenate([
    np.ones((1, image_features.shape[1]), dtype=np.int64),
    text_mask
], axis=1)

hidden = encoder.run(
    ["last_hidden_state"],
    {"inputs_embeds": combined, "attention_mask": mask}
)[0]

decoder_ids = np.array([[2]], dtype=np.int64)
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
top = np.argsort(scores)[-10:][::-1]

print("\nIMAGE:", sample["filename"])
print("Image features:", image_features.shape)
print("Encoder hidden:", hidden.shape)
print("Decoder logits:", logits.shape)
print("\nTOP 10 FIRST-STEP TOKENS:")

for token_id in top:
    token_id = int(token_id)
    print(
        token_id,
        repr(tokenizer.decode([token_id], skip_special_tokens=False)),
        "score:", float(scores[token_id])
    )
