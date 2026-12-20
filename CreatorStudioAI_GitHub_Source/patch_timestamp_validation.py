from pathlib import Path
from datetime import datetime
import ast
import shutil
import re

path = Path("main.py")
source = path.read_text(encoding="utf-8")

# Ensure math is imported.
if not re.search(r"(?m)^import math\s*$", source):
    source = re.sub(
        r"(?m)^(import [^\n]+|from [^\n]+ import [^\n]+)\s*$",
        lambda m: m.group(0),
        source,
        count=1
    )
    lines = source.splitlines()
    insert_at = 0
    for i, line in enumerate(lines):
        if line.startswith("import ") or line.startswith("from "):
            insert_at = i + 1
    lines.insert(insert_at, "import math")
    source = "\n".join(lines) + "\n"

old = '''        try:
            original_start = float(original[0])
            original_end = float(original[1])
        except (TypeError, ValueError, IndexError):
            raise HTTPException(status_code=400, detail="Invalid original timestamps")

        start = original_start
        end = original_end

        if status == "modified":
            if decision["from_s"] is None or decision["to_s"] is None:
                raise HTTPException(
                    status_code=400,
                    detail="Modified decisions require both timestamps"
                )

            start = float(decision["from_s"])
            end = float(decision["to_s"])

        if status in ("approved", "modified"):
            if start < 0 or end <= start:
                raise HTTPException(
                    status_code=400,
                    detail="Invalid editing decision timestamps"
                )
'''

new = '''        try:
            original_start = float(original[0])
            original_end = float(original[1])
        except (TypeError, ValueError, IndexError, OverflowError):
            raise HTTPException(status_code=400, detail="Invalid original timestamps")

        if not math.isfinite(original_start) or not math.isfinite(original_end):
            raise HTTPException(status_code=400, detail="Original timestamps must be finite")

        if original_start < 0 or original_end <= original_start:
            raise HTTPException(status_code=400, detail="Invalid original timestamp range")

        start = original_start
        end = original_end

        if status == "modified":
            if decision["from_s"] is None or decision["to_s"] is None:
                raise HTTPException(
                    status_code=400,
                    detail="Modified decisions require both timestamps"
                )

            try:
                start = float(decision["from_s"])
                end = float(decision["to_s"])
            except (TypeError, ValueError, OverflowError):
                raise HTTPException(status_code=400, detail="Modified timestamps must be numbers")

        if status in ("approved", "modified"):
            if (
                not math.isfinite(start)
                or not math.isfinite(end)
                or start < 0
                or end <= start
            ):
                raise HTTPException(
                    status_code=400,
                    detail="Invalid editing decision timestamps"
                )
'''

if source.count(old) != 1:
    raise RuntimeError(
        f"Expected exactly one timestamp validation block; found {source.count(old)}. No files changed."
    )

updated = source.replace(old, new, 1)

# Verify syntax before writing.
ast.parse(updated)

backup = path.with_name(
    f"main_before_finite_timestamp_validation_{datetime.now().strftime('%Y%m%d_%H%M%S')}.py"
)
shutil.copy2(path, backup)
path.write_text(updated, encoding="utf-8")

print("SUCCESS: Timestamp validation hardened.")
print(f"Backup: {backup}")
print("Python syntax: valid")
