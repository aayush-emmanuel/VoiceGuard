"""Run from any working directory with Python 3.13.1; no installation/network."""

import json
import os
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from voiceguard.bootstrap import scaffold_status  # noqa: E402
from voiceguard.config import Settings  # noqa: E402


def main() -> int:
    start = time.perf_counter()
    try:
        settings = Settings.from_env(os.environ)
        samples = sorted((ROOT / "datasets" / "samples").glob("*.json"))
        if not samples:
            raise ValueError("Bundled samples are missing")
        for path in samples:
            call = json.loads(path.read_text(encoding="utf-8"))
            if not isinstance(call, dict) or not call.get("call_id"):
                raise ValueError(f"Invalid scaffold sample: {path.name}")
        result = scaffold_status(settings)
        result["sample_files_read"] = len(samples)
        result["elapsed_seconds"] = round(time.perf_counter() - start, 6)
        print(json.dumps(result, indent=2))
        return 0
    except (ValueError, OSError) as error:
        print(json.dumps({"error": str(error), "safety_status": "NOT_EVALUATED"}), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())

