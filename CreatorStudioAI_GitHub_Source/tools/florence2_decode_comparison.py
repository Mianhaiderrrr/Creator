import os
import json
import time
import numpy as np
import onnxruntime as ort
from PIL import Image
from transformers import AutoTokenizer

MODEL = r"C:\CreatorStudioAI\models\florence2"

WORK = r"C:\CreatorStudioAI\projects\transcriptions\c9e4e8ca-565e-4d00-851c-a316f3168eb1\scene_evidence\florence_pilot_retry"

OUTPUT = os.path.join(WORK, "decode_comparison_results_v2.json")

PROMPT = "What does the image describe?"
MAX_NEW_TOKENS = 40
NUM_BEAMS = 3

FILES = [
    "candidate_01_before.jpg",
    "candidate_01_after.jpg",
    "candidate_09_before.jpg",
    "candidate_09_after.jpg"
]


def load_session(name, options):
    path = os.path.join(MODEL, name)
    if not os.path.isfile(path):
        raise FileNotFoundError(path)

    return ort.InferenceSession(
        path,
        sess_options=options,
        providers=["CPUExecutionProvider"]
    )


def prepare_image(path):
    mean = np.array([0.485, 0.456, 0.406], dtype=np.float32)
    std = np.array([0.229, 0.224, 0.225], dtype=np.float32)

    with Image.open(path) as source:
        image = source.convert("RGB")
        image = image.resize(
            (768, 768),
            Image.Resampling.BICUBIC
        )

    pixels = np.asarray(image, dtype=np.float32) / 255.0
    pixels = (pixels - mean) / std

    return np.transpose(pixels, (2, 0, 1))[None, ...].astype(np.float32)


def run_decoder(decoder, embedding, encoder_hidden, attention_mask,
                token_ids):

    ids = np.array([token_ids], dtype=np.int64)

    decoder_embeddings = embedding.run(
        ["inputs_embeds"],
        {"input_ids": ids}
    )[0]

    logits = decoder.run(
        ["logits"],
        {
            "encoder_attention_mask": attention_mask,
            "encoder_hidden_states": encoder_hidden,
            "inputs_embeds": decoder_embeddings
        }
    )[0]

    return logits[0, -1, :]


def greedy_decode(decoder, embedding, hidden, mask, config):
    eos = int(config["eos_token_id"])
    forced_bos = config.get("forced_bos_token_id")

    tokens = [int(config["decoder_start_token_id"])]

    for step in range(MAX_NEW_TOKENS):
        logits = run_decoder(
            decoder, embedding, hidden, mask, tokens
        )

        if step == 0 and forced_bos is not None:
            next_token = int(forced_bos)
        else:
            next_token = int(np.argmax(logits))

        if next_token == eos:
            return tokens, True

        tokens.append(next_token)

    return tokens, False


def log_softmax(values):
    values = values.astype(np.float64)
    maximum = np.max(values)
    shifted = values - maximum
    return shifted - np.log(np.sum(np.exp(shifted)))


def beam_decode(decoder, embedding, hidden, mask, config):
    eos = int(config["eos_token_id"])
    forced_bos = config.get("forced_bos_token_id")

    start = int(config["decoder_start_token_id"])

    beams = [{
        "tokens": [start],
        "score": 0.0,
        "finished": False
    }]

    for step in range(MAX_NEW_TOKENS):
        candidates = []

        for beam in beams:
            if beam["finished"]:
                candidates.append(beam)
                continue

            logits = run_decoder(
                decoder,
                embedding,
                hidden,
                mask,
                beam["tokens"]
            )

            scores = log_softmax(logits)

            if step == 0 and forced_bos is not None:
                token_options = [(int(forced_bos), 0.0)]
            else:
                top_ids = np.argpartition(
                    scores,
                    -NUM_BEAMS
                )[-NUM_BEAMS:]

                token_options = [
                    (int(token), float(scores[token]))
                    for token in top_ids
                ]

            for token, token_score in token_options:
                new_tokens = beam["tokens"] + [token]

                repeated = False

                if len(new_tokens) >= 4:
                    recent = new_tokens[-3:]
                    previous = new_tokens[:-3]

                    for index in range(len(previous) - 2):
                        if previous[index:index + 3] == recent:
                            repeated = True
                            break

                if repeated:
                    continue

                candidates.append({
                    "tokens": new_tokens,
                    "score": beam["score"] + token_score,
                    "finished": token == eos
                })

        if not candidates:
            break

        candidates.sort(
            key=lambda item: item["score"] / max(
                1, len(item["tokens"]) - 1
            ),
            reverse=True
        )

        beams = candidates[:NUM_BEAMS]

        if all(beam["finished"] for beam in beams):
            break

    best = max(
        beams,
        key=lambda item: item["score"] / max(
            1, len(item["tokens"]) - 1
        )
    )

    tokens = best["tokens"]
    ended = best["finished"]

    if ended and tokens[-1] == eos:
        tokens = tokens[:-1]

    return tokens, ended


def main():
    if os.path.exists(OUTPUT):
        raise FileExistsError(
            "Refusing to overwrite: " + OUTPUT
        )

    for path in [MODEL, WORK]:
        if not os.path.isdir(path):
            raise FileNotFoundError(path)

    with open(
        os.path.join(MODEL, "generation_config.json"),
        "r",
        encoding="utf-8"
    ) as f:
        config = json.load(f)

    options = ort.SessionOptions()
    options.intra_op_num_threads = 4
    options.inter_op_num_threads = 1
    options.graph_optimization_level = (
        ort.GraphOptimizationLevel.ORT_ENABLE_ALL
    )

    print("Loading Florence-2 ONNX models...", flush=True)
    start = time.time()

    vision = load_session("vision_encoder_quantized.onnx", options)
    embedding = load_session("embed_tokens_quantized.onnx", options)
    encoder = load_session("encoder_model_quantized.onnx", options)
    decoder = load_session("decoder_model_quantized.onnx", options)

    tokenizer = AutoTokenizer.from_pretrained(
        MODEL,
        local_files_only=True
    )

    print(
        "Models loaded in",
        round(time.time() - start, 2),
        "seconds",
        flush=True
    )

    text = tokenizer(PROMPT, return_tensors="np")

    input_ids = text["input_ids"].astype(np.int64)
    text_mask = text["attention_mask"].astype(np.int64)

    results = []

    for filename in FILES:
        image_path = os.path.join(WORK, "scene_evidence", "interior_samples_v2", filename)

        if not os.path.isfile(image_path):
            print("SKIP missing:", filename)
            continue

        print("\nProcessing:", filename, flush=True)

        pixels = prepare_image(image_path)

        image_features = vision.run(
            ["image_features"],
            {"pixel_values": pixels}
        )[0]

        text_embeddings = embedding.run(
            ["inputs_embeds"],
            {"input_ids": input_ids}
        )[0]

        combined = np.concatenate(
            [image_features, text_embeddings],
            axis=1
        ).astype(np.float32)

        mask = np.concatenate([
            np.ones(
                (1, image_features.shape[1]),
                dtype=np.int64
            ),
            text_mask
        ], axis=1)

        hidden = encoder.run(
            ["last_hidden_state"],
            {
                "inputs_embeds": combined,
                "attention_mask": mask
            }
        )[0]

        record = {"filename": filename}

        for name, function in [
            ("greedy", greedy_decode),
            ("beam3", beam_decode)
        ]:
            start_time = time.time()

            tokens, ended = function(
                decoder,
                embedding,
                hidden,
                mask,
                config
            )

            elapsed = round(time.time() - start_time, 3)

            caption = tokenizer.decode(
                tokens,
                skip_special_tokens=True
            ).strip()

            record[name] = {
                "caption": caption,
                "token_ids": tokens,
                "ended_with_eos": ended,
                "generation_seconds": elapsed
            }

            print(
                name,
                "|",
                round(elapsed, 2),
                "seconds |",
                caption,
                flush=True
            )

        results.append(record)

    output = {
        "status": "completed",
        "model": "Florence-2 quantized ONNX",
        "prompt": PROMPT,
        "max_new_tokens": MAX_NEW_TOKENS,
        "num_beams": NUM_BEAMS,
        "results": results,
        "note": (
            "Experimental comparison. Beam search is an approximation "
            "and has not been validated against the official implementation."
        )
    }

    with open(OUTPUT, "w", encoding="utf-8") as f:
        json.dump(output, f, indent=2, ensure_ascii=False)

    print("\n===== COMPARISON COMPLETE =====")
    print("Images:", len(results))
    print("Output:", OUTPUT)


if __name__ == "__main__":
    main()

