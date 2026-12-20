import os
import numpy as np
from transformers import AutoTokenizer

MODEL = r"C:\CreatorStudioAI\models\florence2"

tokenizer = AutoTokenizer.from_pretrained(
    MODEL,
    local_files_only=True
)

print("===== FLORENCE PROMPT COMPARISON =====")

prompts = [
    "<CAPTION>",
    "What does the image describe?",
    "Describe in detail what is shown in the image.",
    "Describe with a paragraph what is shown in the image."
]

for prompt in prompts:
    result = tokenizer(prompt, return_tensors="np")
    ids = result["input_ids"][0].tolist()

    print("\nPrompt:", prompt)
    print("Token IDs:", ids)
    print("Tokens:", tokenizer.convert_ids_to_tokens(ids))
