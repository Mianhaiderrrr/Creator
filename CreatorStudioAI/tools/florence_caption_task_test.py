import os
import json
import time
import argparse
import traceback
import numpy as np
import onnxruntime as ort
from PIL import Image
from transformers import AutoTokenizer

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--work-path", required=True)
    parser.add_argument("--model-dir", default=r"C:\CreatorStudioAI\models\florence2")
    args = parser.parse_args()

    work = os.path.abspath(args.work_path)
    model = os.path.abspath(args.model_dir)
    input_file = os.path.join(work, "interior_samples_v2.json")
    output_file = os.path.join(work, "caption_task_test_results.json")

    if os.path.exists(output_file):
        raise FileExistsError("Refusing to overwrite existing test results.")
    if not os.path.isfile(input_file):
        raise FileNotFoundError(input_file)

    with open(input_file, encoding="utf-8-sig") as f:
        samples = json.load(f).get("samples", [])

    with open(os.path.join(model, "generation_config.json"), encoding="utf-8") as f:
        config = json.load(f)

    options = ort.SessionOptions()
    options.intra_op_num_threads = 4
    options.inter_op_num_threads = 1
    options.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL

    def load(name):
        path = os.path.join(model, name)
        if not os.path.isfile(path):
            raise FileNotFoundError(path)
        return ort.InferenceSession(
            path, sess_options=options, providers=["CPUExecutionProvider"]
        )

    print("Loading Florence-2 models...", flush=True)
    start = time.time()
    vision = load("vision_encoder_quantized.onnx")
    embedding = load("embed_tokens_quantized.onnx")
    encoder = load("encoder_model_quantized.onnx")
    decoder = load("decoder_model_quantized.onnx")
    tokenizer = AutoTokenizer.from_pretrained(model, local_files_only=True)
    print("Models loaded:", round(time.time() - start, 2), "seconds", flush=True)

    mean = np.array([0.485, 0.456, 0.406], dtype=np.float32)
    std = np.array([0.229, 0.224, 0.225], dtype=np.float32)
    results = []

    for sample in samples:
        filename = sample.get("filename")
        frame_path = os.path.join(
            work, "scene_evidence", "interior_samples_v2", filename or ""
        )
        record = {
            "interval": sample.get("interval"),
            "timestamp_seconds": sample.get("timestamp"),
            "frame_file": filename,
            "prompt": "<CAPTION>",
            "caption": None,
            "status": "failed"
        }

        try:
            if not filename or not os.path.isfile(frame_path):
                raise FileNotFoundError(str(frame_path))

            with Image.open(frame_path) as source:
                image = source.convert("RGB").resize(
                    (768, 768), Image.Resampling.BICUBIC
                )

            pixels = np.asarray(image, dtype=np.float32) / 255.0
            pixels = (pixels - mean) / std
            pixel_values = np.transpose(pixels, (2, 0, 1))[None, ...]

            image_features = vision.run(
                ["image_features"], {"pixel_values": pixel_values}
            )[0]

            tokens = tokenizer("<CAPTION>", return_tensors="np")
            input_ids = tokens["input_ids"].astype(np.int64)
            text_mask = tokens["attention_mask"].astype(np.int64)

            text_embeddings = embedding.run(
                ["inputs_embeds"], {"input_ids": input_ids}
            )[0]

            combined = np.concatenate(
                [image_features, text_embeddings], axis=1
            ).astype(np.float32)

            mask = np.concatenate([
                np.ones((1, image_features.shape[1]), dtype=np.int64),
                text_mask
            ], axis=1)

            hidden = encoder.run(
                ["last_hidden_state"],
                {"inputs_embeds": combined, "attention_mask": mask}
            )[0]

            ids = [int(config["decoder_start_token_id"])]
            eos = int(config["eos_token_id"])
            forced_bos = config.get("forced_bos_token_id")

            for step in range(40):
                decoder_embeddings = embedding.run(
                    ["inputs_embeds"],
                    {"input_ids": np.array([ids], dtype=np.int64)}
                )[0]

                logits = decoder.run(
                    ["logits"],
                    {
                        "encoder_attention_mask": mask,
                        "encoder_hidden_states": hidden,
                        "inputs_embeds": decoder_embeddings
                    }
                )[0]

                token = int(forced_bos) if step == 0 and forced_bos is not None \
                    else int(np.argmax(logits[0, -1, :]))

                if token == eos:
                    break
                ids.append(token)

            caption = tokenizer.decode(
                ids, skip_special_tokens=True
            ).strip()

            if caption:
                record["caption"] = caption
                record["status"] = "generated"

            print(
                f"{filename} | {record['timestamp_seconds']}s | {caption}",
                flush=True
            )

        except Exception as error:
            record["error"] = str(error)
            print("FAILED:", filename, str(error), flush=True)

        results.append(record)

    successful = sum(r["status"] == "generated" for r in results)
    output = {
        "status": "completed" if successful == len(results) else
                  "partial" if successful else "failed",
        "prompt": "<CAPTION>",
        "frame_count": len(results),
        "successful_captions": successful,
        "results": results,
        "note": "Machine-generated captions; not visually verified."
    }

    temporary = output_file + ".tmp"
    with open(temporary, "w", encoding="utf-8") as f:
        json.dump(output, f, indent=2, ensure_ascii=False)
    os.replace(temporary, output_file)

    print("\nSaved:", output_file)
    print("Status:", output["status"])
    print("Successful captions:", successful)

if __name__ == "__main__":
    main()
