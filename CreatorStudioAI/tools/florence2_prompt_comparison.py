import os
import json
import time
import numpy as np
import onnxruntime as ort
from PIL import Image
from transformers import AutoTokenizer

MODEL = r"C:\CreatorStudioAI\models\florence2"

WORK = (
    r"C:\CreatorStudioAI\projects\transcriptions"
    r"\c9e4e8ca-565e-4d00-851c-a316f3168eb1"
    r"\scene_evidence\florence_pilot_retry"
)

IMAGE_DIR = os.path.join(
    WORK, "scene_evidence", "interior_samples_v2"
)

OUTPUT = os.path.join(
    WORK, "florence_prompt_comparison_results.json"
)

MAX_NEW_TOKENS = 40

PROMPTS = {
    "caption": "What does the image describe?",
    "detailed": "Describe in detail what is shown in the image.",
    "more_detailed": (
        "Describe with a paragraph what is shown in the image."
    )
}

FILES = [
    "candidate_01_before.jpg",
    "candidate_01_after.jpg",
    "candidate_09_before.jpg",
    "candidate_09_after.jpg"
]


def prepare_image(path):
    mean = np.array(
        [0.485, 0.456, 0.406], dtype=np.float32
    )
    std = np.array(
        [0.229, 0.224, 0.225], dtype=np.float32
    )

    with Image.open(path) as source:
        image = source.convert("RGB")
        image = image.resize(
            (768, 768), Image.Resampling.BICUBIC
        )

    pixels = np.asarray(image, dtype=np.float32) / 255.0
    pixels = (pixels - mean) / std

    return np.transpose(
        pixels, (2, 0, 1)
    )[None, ...].astype(np.float32)


def greedy_decode(
    decoder, embedding, hidden, mask,
    tokenizer, config, prompt
):
    text = tokenizer(prompt, return_tensors="np")

    input_ids = text["input_ids"].astype(np.int64)
    text_mask = text["attention_mask"].astype(np.int64)

    text_embeddings = embedding.run(
        ["inputs_embeds"],
        {"input_ids": input_ids}
    )[0]

    # Image features are already supplied separately.
    # This function receives the encoder output for this prompt.

    tokens = [int(config["decoder_start_token_id"])]
    eos = int(config["eos_token_id"])
    forced_bos = config.get("forced_bos_token_id")

    for step in range(MAX_NEW_TOKENS):
        ids = np.array([tokens], dtype=np.int64)

        decoder_embeddings = embedding.run(
            ["inputs_embeds"],
            {"input_ids": ids}
        )[0]

        logits = decoder.run(
            ["logits"],
            {
                "encoder_attention_mask": mask,
                "encoder_hidden_states": hidden,
                "inputs_embeds": decoder_embeddings
            }
        )[0]

        if step == 0 and forced_bos is not None:
            next_token = int(forced_bos)
        else:
            next_token = int(
                np.argmax(logits[0, -1, :])
            )

        if next_token == eos:
            break

        tokens.append(next_token)

    caption = tokenizer.decode(
        tokens, skip_special_tokens=True
    ).strip()

    return caption, tokens


def main():
    if os.path.exists(OUTPUT):
        raise FileExistsError(
            "Refusing to overwrite: " + OUTPUT
        )

    if not os.path.isdir(MODEL):
        raise FileNotFoundError(MODEL)

    if not os.path.isdir(IMAGE_DIR):
        raise FileNotFoundError(IMAGE_DIR)

    image_paths = {}

    for filename in FILES:
        path = os.path.join(IMAGE_DIR, filename)

        if not os.path.isfile(path):
            raise FileNotFoundError(
                "Required pilot image missing: " + path
            )

        image_paths[filename] = path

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

    print("Loading Florence-2 models...", flush=True)

    start = time.time()

    def session(filename):
        return ort.InferenceSession(
            os.path.join(MODEL, filename),
            sess_options=options,
            providers=["CPUExecutionProvider"]
        )

    vision = session("vision_encoder_quantized.onnx")
    embedding = session("embed_tokens_quantized.onnx")
    encoder = session("encoder_model_quantized.onnx")
    decoder = session("decoder_model_quantized.onnx")

    tokenizer = AutoTokenizer.from_pretrained(
        MODEL, local_files_only=True
    )

    print(
        "Models loaded in",
        round(time.time() - start, 2),
        "seconds",
        flush=True
    )

    mean = np.array(
        [0.485, 0.456, 0.406], dtype=np.float32
    )
    std = np.array(
        [0.229, 0.224, 0.225], dtype=np.float32
    )

    results = []

    for filename, image_path in image_paths.items():
        print("\nImage:", filename, flush=True)

        pixels = prepare_image(image_path)

        image_features = vision.run(
            ["image_features"],
            {"pixel_values": pixels}
        )[0]

        image_results = {"filename": filename}

        for prompt_name, prompt in PROMPTS.items():
            text = tokenizer(prompt, return_tensors="np")

            input_ids = text["input_ids"].astype(np.int64)
            text_mask = text["attention_mask"].astype(np.int64)

            text_embeddings = embedding.run(
                ["inputs_embeds"],
                {"input_ids": input_ids}
            )[0]

            combined = np.concatenate(
                [image_features, text_embeddings],
                axis=1
            ).astype(np.float32)

            mask = np.concatenate(
                [
                    np.ones(
                        (1, image_features.shape[1]),
                        dtype=np.int64
                    ),
                    text_mask
                ],
                axis=1
            )

            hidden = encoder.run(
                ["last_hidden_state"],
                {
                    "inputs_embeds": combined,
                    "attention_mask": mask
                }
            )[0]

            start = time.time()

            caption, tokens = greedy_decode(
                decoder,
                embedding,
                hidden,
                mask,
                tokenizer,
                config,
                prompt
            )

            elapsed = round(time.time() - start, 3)

            image_results[prompt_name] = {
                "prompt": prompt,
                "caption": caption,
                "token_ids": tokens,
                "generation_seconds": elapsed
            }

            print(
                prompt_name,
                "|",
                elapsed,
                "seconds |",
                caption,
                flush=True
            )

        results.append(image_results)

    output = {
        "status": "completed",
        "model": "Florence-2 quantized ONNX",
        "max_new_tokens": MAX_NEW_TOKENS,
        "decoding": "greedy",
        "results": results
    }

    with open(
        OUTPUT, "w", encoding="utf-8"
    ) as f:
        json.dump(
            output, f, indent=2, ensure_ascii=False
        )

    print("\n===== PROMPT COMPARISON COMPLETE =====")
    print("Images:", len(results))
    print("Prompts per image:", len(PROMPTS))
    print("Total tests:", len(results) * len(PROMPTS))
    print("Output:", OUTPUT)


if __name__ == "__main__":
    main()
