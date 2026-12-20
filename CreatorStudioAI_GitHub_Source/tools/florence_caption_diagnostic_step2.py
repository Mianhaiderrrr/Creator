exec(open(r"C:\CreatorStudioAI\tools\florence_caption_diagnostic.py", encoding="utf-8-sig").read().replace(
    'decoder_ids = np.array([[2]], dtype=np.int64)',
    'decoder_ids = np.array([[2, 0]], dtype=np.int64)'
))
