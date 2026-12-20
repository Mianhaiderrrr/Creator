import json
import os

folder = r"C:\CreatorStudioAI\models\florence2"

with open(os.path.join(folder, "config.json"), encoding="utf-8") as f:
    config = json.load(f)

print("===== MODEL CONFIGURATION =====")
for key in [
    "model_type",
    "architectures",
    "auto_map",
    "is_encoder_decoder",
    "vocab_size",
    "bos_token_id",
    "eos_token_id",
    "pad_token_id",
    "decoder_start_token_id",
    "text_config",
    "vision_config"
]:
    value = config.get(key, "<not present>")
    if key in ["text_config", "vision_config"] and isinstance(value, dict):
        print(f"\n{key}:")
        for subkey in [
            "model_type", "vocab_size", "bos_token_id",
            "eos_token_id", "pad_token_id",
            "decoder_start_token_id"
        ]:
            print(f"  {subkey} =", value.get(subkey, "<not present>"))
    else:
        print(key, "=", value)

print("\n===== LOCAL MODEL FILES =====")
for name in sorted(os.listdir(folder)):
    path = os.path.join(folder, name)
    if os.path.isfile(path):
        print(name, os.path.getsize(path), "bytes")
