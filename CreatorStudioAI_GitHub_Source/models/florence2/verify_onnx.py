import os
import gc
import onnxruntime as ort

root = r"C:\CreatorStudioAI\models\florence2"

files = [
    "vision_encoder_quantized.onnx",
    "encoder_model_quantized.onnx",
    "decoder_model_quantized.onnx",
    "embed_tokens_quantized.onnx",
]

options = ort.SessionOptions()
options.intra_op_num_threads = 2
options.inter_op_num_threads = 1
options.log_severity_level = 3

print("ONNX Runtime:", ort.__version__)
print("Provider: CPUExecutionProvider")

for name in files:
    path = os.path.join(root, name)
    print(f"\n===== {name} =====")

    if not os.path.isfile(path):
        print("FAIL: FILE MISSING")
        continue

    try:
        session = ort.InferenceSession(
            path,
            sess_options=options,
            providers=["CPUExecutionProvider"]
        )

        print("STATUS: LOAD SUCCESS")

        for item in session.get_inputs():
            print("INPUT:", item.name, item.shape, item.type)

        for item in session.get_outputs():
            print("OUTPUT:", item.name, item.shape, item.type)

        del session
        gc.collect()

    except Exception as error:
        print("STATUS: LOAD FAILED")
        print(type(error).__name__ + ":", error)

print("\n===== MODEL CHECK FINISHED =====")
