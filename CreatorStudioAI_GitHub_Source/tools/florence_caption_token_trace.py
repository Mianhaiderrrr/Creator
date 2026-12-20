exec(open(
    r"C:\CreatorStudioAI\tools\florence_caption_diagnostic.py",
    encoding="utf-8-sig"
).read().replace(
    'decoder_ids = np.array([[2]], dtype=np.int64)',
    'decoder_ids = np.array([[2, 0]], dtype=np.int64)'
).replace(
    'logits = decoder.run(',
    'logits = decoder.run('
).replace(
    'scores = logits[0, -1]',
    '''print("\\nTOKEN TRACE:")
for step in range(12):
    scores_now = logits[0, -1]
    next_id = int(np.argmax(scores_now))
    print(
        "Step", step + 1,
        "| ID:", next_id,
        "| Token:", repr(tokenizer.decode([next_id], skip_special_tokens=False)),
        "| Score:", float(scores_now[next_id])
    )
    if next_id == 2:
        break
    decoder_ids = np.concatenate(
        [decoder_ids, np.array([[next_id]], dtype=np.int64)], axis=1
    )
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

scores = logits[0, -1]'''
))
