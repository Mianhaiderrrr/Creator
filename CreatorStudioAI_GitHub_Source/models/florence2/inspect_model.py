import os, json
import onnxruntime as ort

folder = r"C:\CreatorStudioAI\models\florence2"

print("===== MODEL CONFIG =====")
with open(os.path.join(folder, "config.json"), encoding="utf-8") as f:
    config = json.load(f)

print("Model type:", config.get("model_type"))
print("Architectures:", config.get("architectures"))
print("Auto map:", config.get("auto_map"))

print("\n===== PREPROCESSOR CONFIG =====")
with open(os.path.join(folder, "preprocessor_config.json"), encoding="utf-8") as f:
    pre = json.load(f)

for key, value in pre.items():
    print(key, ":", value)

files = [
    "vision_encoder_quantized.onnx",
    "embed_tokens_quantized.onnx",
    "encoder_model_quantized.onnx",
    "decoder_model_quantized.onnx",
]

for filename in files:
    path = os.path.join(folder, filename)
    print(f"\n===== {filename} =====")

    session = ort.InferenceSession(path, providers=["CPUExecutionProvider"])

    print("INPUTS:")
    for item in session.get_inputs():
        print(" ", item.name, item.shape, item.type)

    print("OUTPUTS:")
    for item in session.get_outputs():
        print(" ", item.name, item.shape, item.type)
