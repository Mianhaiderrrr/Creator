import json, os
from transformers import AutoTokenizer

folder = r"C:\CreatorStudioAI\models\florence2"

for filename in ["generation_config.json", "config.json"]:
    print("\n====", filename, "====")
    with open(os.path.join(folder, filename), encoding="utf-8") as f:
        data = json.load(f)

    keys = [
        "decoder_start_token_id", "eos_token_id", "bos_token_id",
        "pad_token_id", "max_length", "max_new_tokens",
        "forced_bos_token_id", "vocab_size", "model_type"
    ]

    for key in keys:
        if key in data:
            print(key, "=", data[key])

print("\n==== TOKENIZER TEST ====")
tokenizer = AutoTokenizer.from_pretrained(folder, local_files_only=True)

for prompt in ["<CAPTION>", "<DETAILED_CAPTION>", "<MORE_DETAILED_CAPTION>"]:
    result = tokenizer(prompt, return_tensors="np")
    print(prompt, "=>", result["input_ids"].tolist())

print("EOS:", tokenizer.eos_token_id)
print("BOS:", tokenizer.bos_token_id)
print("PAD:", tokenizer.pad_token_id)
print("Decoder start candidate:", tokenizer.convert_tokens_to_ids("<s>"))
