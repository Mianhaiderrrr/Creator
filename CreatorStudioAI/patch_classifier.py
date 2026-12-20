from pathlib import Path

path = Path("main.py")
content = path.read_text(encoding="utf-8")

target = '''        try:
            classifier_process = subprocess.run(
'''

replacement = '''        try:
            # Preserve previous classification output before a fresh run.
            if os.path.isfile(classification_file):
                stale_classification_backup = classification_file + ".previous"
                if os.path.isfile(stale_classification_backup):
                    os.remove(stale_classification_backup)
                os.replace(classification_file, stale_classification_backup)

            classifier_process = subprocess.run(
'''

if content.count(target) != 1:
    raise SystemExit(
        f"Stopped safely: expected one match, found {content.count(target)}."
    )

updated = content.replace(target, replacement, 1)
path.write_text(updated, encoding="utf-8")

print("Classifier stale-output protection inserted.")
