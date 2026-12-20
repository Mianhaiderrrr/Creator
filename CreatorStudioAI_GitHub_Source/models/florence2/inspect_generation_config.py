import json, os
from transformers import AutoConfig, AutoTokenizer

folder = r"C:\CreatorStudioAI\models\florence2"

print("===== GENERATION CONFIG =====")
with open(os.path.join(folder, "generation_config.json"), encoding="utf-8") as f:
    gc = json.load(f)

for k, v in gc.items():
    print(k, "=", v)

print("\n===== MODEL TEXT CONFIG =====")
config = AutoConfig.from_pretrained(
    folder,
    local_files_only=True,
    trust_remote_code=True
)

for key in ["decoder_start_token_id", "bos_token_id", "eos_token_id",
            "pad_token_id", "forced_bos_token_id", "vocab_size"]:
    print(key, "=", getattr(config, key, None))

text_config = getattr(config, "text_config", None)
if text_config:
    print("\nNested text config:")
    for key in ["decoder_start_token_id", "bos_token_id", "eos_token_id",
                "pad_token_id", "forced_bos_token_id", "vocab_size"]:
        print(key, "=", getattr(text_config, key, None))

print("\n===== TASK PROMPT TOKENIZATION =====")
tok = AutoTokenizer.from_pretrained(folder, local_files_only=True)
for prompt in ["<CAPTION>", "<DETAILED_CAPTION>", "<MORE_DETAILED_CAPTION>"]:
    print(prompt, "=>", tok.convert_ids_to_tokens(tok(prompt)["input_ids"]))
