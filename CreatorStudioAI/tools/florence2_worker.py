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


def prepare_image(source, padding="neutral", size=768):
    image = source.convert("RGB")
    width, height = image.size

    scale = min(size / width, size / height)
    new_width = max(1, round(width * scale))
    new_height = max(1, round(height * scale))

    image = image.resize(
        (new_width, new_height),
        Image.Resampling.BICUBIC
    )

    background = (124, 116, 104) if padding == "neutral" else (0, 0, 0)
    canvas = Image.new("RGB", (size, size), background)

    left = (size - new_width) // 2
    top = (size - new_height) // 2
    canvas.paste(image, (left, top))

    return canvas


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--work-path", required=True)
    parser.add_argument("--model-dir", default=r"C:\CreatorStudioAI\models\florence2")
    parser.add_argument("--max-frames", type=int, default=6)
    parser.add_argument(
        "--padding",
        choices=["neutral", "black"],
        default="neutral"
    )
    args = parser.parse_args()

    work_path = os.path.abspath(args.work_path)
    model_dir = os.path.abspath(args.model_dir)
    input_json = os.path.join(work_path, "scene_analysis.json")
    output_json = os.path.join(work_path, "visual_analysis.json")

    result = {
        "status": "failed",
        "model": "Florence-2 quantized ONNX",
        "source": "local_onnx",
        "frame_count": 0,
        "results": [],
        "note": (
            "Captions are machine-generated and unverified. "
            "They are not automatic editing decisions."
        )
    }

    try:
        if not os.path.isfile(input_json):
            raise FileNotFoundError("scene_analysis.json was not found")

        if not os.path.isdir(model_dir):
            raise FileNotFoundError("Florence-2 model folder was not found")

        with open(input_json, "r", encoding="utf-8") as f:
            scene_data = json.load(f)

        candidates = scene_data.get("candidates", [])
        eligible_frames = []

        for candidate in candidates:
            if candidate.get("selection_status") != "selected_for_evidence":
                continue

            evidence = candidate.get("frame_evidence") or {}

            for frame in evidence.get("frames", []):
                if frame.get("label") != "after":
                    continue

                if frame.get("status") not in ("extracted", "extracted_retry"):
                    continue

                relative_file = frame.get("file")
                if not relative_file:
                    continue

                frame_path = os.path.abspath(
                    os.path.join(work_path, relative_file.replace("/", os.sep))
                )

                if os.path.commonpath([work_path, frame_path]) != work_path:
                    continue

                if not os.path.isfile(frame_path):
                    continue

                eligible_frames.append({
                    "candidate_id": candidate.get("id"),
                    "frame_label": frame.get("label", "unknown"),
                    "timestamp_seconds": frame.get("timestamp_seconds"),
                    "frame_file": relative_file,
                    "frame_path": frame_path,
                    "evidence_quality": {
                        "brightness": frame.get("brightness"),
                        "contrast": frame.get("contrast"),
                        "width": frame.get("image_width"),
                        "height": frame.get("image_height"),
                        "extraction_status": frame.get("status")
                    }
                })

        eligible_frames.sort(
            key=lambda item: float(item["timestamp_seconds"])
        )

        requested_count = max(1, args.max_frames)
        total_available = len(eligible_frames)
        sample_count = min(requested_count, total_available)

        if sample_count == 1:
            sample_indices = [0]
        else:
            sample_indices = [
                round(i * (total_available - 1) / (sample_count - 1))
                for i in range(sample_count)
            ]

        frames_to_process = [
            eligible_frames[index] for index in sample_indices
        ]
        if not frames_to_process:
            result["status"] = "unavailable"
            result["note"] = "No usable extracted frames were available."
            save_json(output_json, result)
            print(json.dumps(result, ensure_ascii=False))
            return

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

        print("Models loaded in", round(time.time() - start, 2), "seconds",
              flush=True)

        mean = np.array([0.485, 0.456, 0.406], dtype=np.float32)
        std = np.array([0.229, 0.224, 0.225], dtype=np.float32)

        for item in frames_to_process:
            record = {
                "candidate_id": item["candidate_id"],
                "frame_label": item["frame_label"],
                "timestamp_seconds": item["timestamp_seconds"],
                "frame_file": item["frame_file"],
                "caption": None,
                "caption_status": "failed",
                "review_status": "pending",
                "visually_verified": False,
                "classification": "unclassified",
                "importance_score": None,
                "evidence_quality": item["evidence_quality"]
            }

            try:
                with Image.open(item["frame_path"]) as source:
                    image = prepare_image(source, padding=args.padding)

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

                decoder_ids = [
                    int(config["decoder_start_token_id"])
                ]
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
                        next_token = int(
                            np.argmax(logits[0, -1, :])
                        )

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
                    "Frame:", item["frame_file"],
                    "| Caption:", caption,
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

        if successful == len(result["results"]):
            result["status"] = "completed"
        elif successful:
            result["status"] = "partial"
        else:
            result["status"] = "failed"

        result["successful_captions"] = successful

    except Exception as error:
        result["status"] = "failed"
        result["error"] = str(error)
        result["traceback"] = traceback.format_exc()

    save_json(output_json, result)
    print("\nSaved:", output_json, flush=True)
    print(json.dumps(result, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
