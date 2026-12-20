import os
import json
import time
import argparse
import traceback
import numpy as np
import onnxruntime as ort
from PIL import Image
from transformers import AutoTokenizer


def save_json(path, data):
    temporary = path + ".tmp"
    with open(temporary, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    os.replace(temporary, path)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--work-path", required=True)
    parser.add_argument("--model-dir", default=r"C:\CreatorStudioAI\models\florence2")
    parser.add_argument("--max-frames", type=int, default=10)
    args = parser.parse_args()

    work_path = os.path.abspath(args.work_path)
    model_dir = os.path.abspath(args.model_dir)

    input_json = os.path.join(work_path, "interior_samples_v2.json")
    output_json = os.path.join(work_path, "interior_visual_analysis.json")

    result = {
        "status": "failed",
        "model": "Florence-2 quantized ONNX",
        "source": "local_onnx",
        "analysis_type": "interior_scene_samples",
        "frame_count": 0,
        "results": [],
        "note": (
            "Captions are machine-generated and unverified. "
            "They are visual evidence, not automatic editing decisions."
        )
    }

    try:
        if not os.path.isfile(input_json):
            raise FileNotFoundError("interior_samples_v2.json was not found")

        if os.path.exists(output_json):
            raise FileExistsError(
                "Output already exists. Refusing to overwrite it."
            )

        if not os.path.isdir(model_dir):
            raise FileNotFoundError("Florence-2 model folder was not found")

        with open(input_json, "r", encoding="utf-8") as f:
            sample_data = json.load(f)

        samples = sample_data.get("samples", [])
        frames_to_process = []

        for sample in samples:
            relative_file = sample.get("filename")
            if not relative_file:
                continue

            frame_path = os.path.abspath(os.path.join(
                work_path,
                "scene_evidence",
                "interior_samples_v2",
                relative_file
            ))

            if os.path.commonpath([work_path, frame_path]) != work_path:
                continue

            if not os.path.isfile(frame_path):
                continue

            frames_to_process.append({
                "interval": sample.get("interval"),
                "interval_start": sample.get("interval_start"),
                "interval_end": sample.get("interval_end"),
                "timestamp_seconds": sample.get("timestamp"),
                "frame_file": relative_file,
                "frame_path": frame_path,
                "evidence_quality": {
                    "brightness": sample.get("brightness"),
                    "contrast": sample.get("contrast"),
                    "width": sample.get("width"),
                    "height": sample.get("height")
                }
            })

            if len(frames_to_process) >= max(1, args.max_frames):
                break

        if not frames_to_process:
            raise RuntimeError("No usable interior frames were found")

        with open(os.path.join(model_dir, "generation_config.json"),
                  "r", encoding="utf-8") as f:
            config = json.load(f)

        options = ort.SessionOptions()
        options.intra_op_num_threads = 4
        options.inter_op_num_threads = 1
        options.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL

        def load_model(name):
            path = os.path.join(model_dir, name)
            if not os.path.isfile(path):
                raise FileNotFoundError("Missing model file: " + name)
            return ort.InferenceSession(
                path,
                sess_options=options,
                providers=["CPUExecutionProvider"]
            )

        print("Loading Florence-2 ONNX models...", flush=True)
        start = time.time()

        vision = load_model("vision_encoder_quantized.onnx")
        embedding = load_model("embed_tokens_quantized.onnx")
        encoder = load_model("encoder_model_quantized.onnx")
        decoder = load_model("decoder_model_quantized.onnx")

        tokenizer = AutoTokenizer.from_pretrained(
            model_dir,
            local_files_only=True
        )

        print(
            "Models loaded in",
            round(time.time() - start, 2),
            "seconds",
            flush=True
        )

        mean = np.array([0.485, 0.456, 0.406], dtype=np.float32)
        std = np.array([0.229, 0.224, 0.225], dtype=np.float32)

        for item in frames_to_process:
            record = {
                "interval": item["interval"],
                "interval_start": item["interval_start"],
                "interval_end": item["interval_end"],
                "timestamp_seconds": item["timestamp_seconds"],
                "frame_file": item["frame_file"],
                "caption": None,
                "caption_status": "failed",
                "review_status": "pending",
                "visually_verified": False,
                "evidence_quality": item["evidence_quality"]
            }

            try:
                with Image.open(item["frame_path"]) as source:
                    image = source.convert("RGB")
                    image = image.resize(
                        (768, 768),
                        Image.Resampling.BICUBIC
                    )

                pixels = np.asarray(image, dtype=np.float32) / 255.0
                pixels = (pixels - mean) / std
                pixel_values = np.transpose(
                    pixels, (2, 0, 1)
                )[None, ...]

                image_features = vision.run(
                    ["image_features"],
                    {"pixel_values": pixel_values}
                )[0]

                tokens = tokenizer(
                    "What does the image describe?",
                    return_tensors="np"
                )

                input_ids = tokens["input_ids"].astype(np.int64)
                text_mask = tokens["attention_mask"].astype(np.int64)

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

                decoder_ids = [int(config["decoder_start_token_id"])]
                eos = int(config["eos_token_id"])
                forced_bos = config.get("forced_bos_token_id")

                for step in range(40):
                    ids = np.array([decoder_ids], dtype=np.int64)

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
                        next_token = int(np.argmax(logits[0, -1, :]))

                    if next_token == eos:
                        break

                    decoder_ids.append(next_token)

                caption = tokenizer.decode(
                    decoder_ids,
                    skip_special_tokens=True
                ).strip()

                if caption:
                    record["caption"] = caption
                    record["caption_status"] = "generated"

                print(
                    f"Interval {item['interval']} | "
                    f"{item['timestamp_seconds']}s | "
                    f"{item['frame_file']} | Caption: {caption}",
                    flush=True
                )

            except Exception as frame_error:
                record["error"] = str(frame_error)
                print(
                    "Frame failed:",
                    item["frame_file"],
                    str(frame_error),
                    flush=True
                )

            result["results"].append(record)

        result["frame_count"] = len(result["results"])
        successful = sum(
            1 for r in result["results"]
            if r["caption_status"] == "generated"
        )

        result["successful_captions"] = successful

        if successful == len(result["results"]):
            result["status"] = "completed"
        elif successful:
            result["status"] = "partial"
        else:
            result["status"] = "failed"

    except Exception as error:
        result["status"] = "failed"
        result["error"] = str(error)
        result["traceback"] = traceback.format_exc()

    save_json(output_json, result)
    print("\nSaved:", output_json, flush=True)
    print("Status:", result["status"], flush=True)
    print("Frames:", result["frame_count"], flush=True)
    print("Successful captions:", result.get("successful_captions", 0), flush=True)


if __name__ == "__main__":
    main()
