from transformers import AutoTokenizer

tok = AutoTokenizer.from_pretrained(
    r"C:\CreatorStudioAI\models\florence2",
    local_files_only=True
)

print("===== SPECIAL TOKENS =====")
print(tok.special_tokens_map)
print("All special tokens:", tok.all_special_tokens)

print("\n===== PROMPT TOKEN BREAKDOWN =====")
for prompt in ["<CAPTION>", "<DETAILED_CAPTION>", "<MORE_DETAILED_CAPTION>"]:
    ids = tok(prompt)["input_ids"]
    print("\nPrompt:", prompt)
    print("IDs:", ids)
    print("Tokens:", tok.convert_ids_to_tokens(ids))
    print("Decoded:", tok.decode(ids, skip_special_tokens=False))

print("\n===== GENERATED TOKEN BREAKDOWN =====")
ids = [2, 0, 28494, 10263, 51286, 50269, 50269, 50269, 50269, 50269, 2]

print("IDs:", ids)
print("Tokens:", tok.convert_ids_to_tokens(ids))
print("Decoded including special tokens:", tok.decode(ids, skip_special_tokens=False))
print("Decoded without special tokens:", tok.decode(ids, skip_special_tokens=True))

print("\n===== TOKENIZER ADDED TOKENS =====")
for token, token_id in tok.get_added_vocab().items():
    if "CAPTION" in token or token in ["<s>", "</s>"]:
        print(repr(token), token_id)
