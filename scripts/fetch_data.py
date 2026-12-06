"""Bounded acquisition of pinned public dialogue corpora into ignored datasets/raw/.

Never commits raw data to Git. Enforces size limits, records SHA-256 checksums,
verifies checksums on re-runs, and inspects schemas for normalization adapters.
"""
import argparse
from datetime import datetime, timezone
import gzip
import hashlib
import json
from pathlib import Path
import httpx

ROOT = Path(__file__).resolve().parents[1]
MANIFEST_PATH = ROOT / "datasets" / "sources.json"
RAW_DIR = ROOT / "datasets" / "raw"

MAX_DOWNLOAD_BYTES = 60_000_000
MAX_DECOMPRESSED_BYTES = 200_000_000

PINNED_FILES = {
    "abcd": {
        "data_url": "https://raw.githubusercontent.com/asappresearch/abcd/6b8700ce67c6b37b062dd7a60abc76d7ef832a97/data/abcd_v1.1.json.gz",
        "license_url": "https://raw.githubusercontent.com/asappresearch/abcd/6b8700ce67c6b37b062dd7a60abc76d7ef832a97/LICENSE",
        "filename": "abcd_v1.1.json.gz",
        "license_filename": "abcd_LICENSE.txt",
        "compressed": "gzip",
    },
    "taskmaster-2": {
        "data_url": "https://raw.githubusercontent.com/google-research-datasets/Taskmaster/d92cb6af3005f1dc09c39e75e7daf4a04905e00b/TM-2-2020/data/food-ordering.json",
        "license_url": "https://raw.githubusercontent.com/google-research-datasets/Taskmaster/d92cb6af3005f1dc09c39e75e7daf4a04905e00b/TM-2-2020/README.md",
        "filename": "tm2_food-ordering.json",
        "license_filename": "tm2_README.md",
        "compressed": None,
    },
}


def bounded_download(url: str, target: Path, max_bytes: int = MAX_DOWNLOAD_BYTES) -> str:
    """Download URL with streaming byte limit and return SHA-256 hex digest."""
    target.parent.mkdir(parents=True, exist_ok=True)
    digest = hashlib.sha256()
    total = 0
    tmp = target.with_suffix(target.suffix + ".part")
    try:
        with httpx.stream("GET", url, follow_redirects=True, timeout=60.0) as resp:
            resp.raise_for_status()
            with tmp.open("wb") as out:
                for chunk in resp.iter_bytes(chunk_size=65536):
                    total += len(chunk)
                    if total > max_bytes:
                        raise ValueError(f"Download exceeded {max_bytes} bytes: {url}")
                    digest.update(chunk)
                    out.write(chunk)
        tmp.replace(target)
    finally:
        if tmp.exists():
            tmp.unlink()
    return digest.hexdigest()


def bounded_read_json(path: Path, compressed: str | None) -> object:
    """Safely read JSON (with bounded gzip decompression if compressed)."""
    if compressed == "gzip":
        chunks = []
        total = 0
        with gzip.open(path, "rb") as gz:
            while True:
                chunk = gz.read(65536)
                if not chunk:
                    break
                total += len(chunk)
                if total > MAX_DECOMPRESSED_BYTES:
                    raise ValueError(f"Decompressed payload exceeded {MAX_DECOMPRESSED_BYTES} bytes")
                chunks.append(chunk)
        return json.loads(b"".join(chunks).decode("utf-8"))
    raw = path.read_bytes()
    if len(raw) > MAX_DECOMPRESSED_BYTES:
        raise ValueError(f"File exceeded {MAX_DECOMPRESSED_BYTES} bytes")
    return json.loads(raw.decode("utf-8"))


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while chunk := f.read(65536):
            h.update(chunk)
    return h.hexdigest()


def fetch_all(verify_only: bool = False) -> dict:
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    summary = {}
    for entry in manifest["sources"]:
        src_id = entry["id"]
        if src_id not in PINNED_FILES:
            continue
        spec = PINNED_FILES[src_id]
        dest = RAW_DIR / src_id / spec["filename"]
        lic_dest = RAW_DIR / src_id / spec["license_filename"]
        if verify_only:
            if not dest.exists():
                raise FileNotFoundError(f"Missing raw file: {dest}")
            actual = sha256_file(dest)
            if entry.get("sha256") and actual != entry["sha256"]:
                raise ValueError(f"Checksum mismatch for {src_id}: {actual} != {entry['sha256']}")
        else:
            if dest.exists() and entry.get("sha256") == sha256_file(dest):
                actual = entry["sha256"]
            else:
                actual = bounded_download(spec["data_url"], dest)
                if entry.get("sha256") and actual != entry["sha256"]:
                    raise ValueError(f"Downloaded checksum mismatch for {src_id}: {actual} != {entry['sha256']}")
                entry["sha256"] = actual
                entry["acquired_at"] = now
            if not lic_dest.exists():
                bounded_download(spec["license_url"], lic_dest, max_bytes=1_000_000)
            entry["status"] = "acquired_raw_verified"
            entry["local_raw_file"] = str(dest.relative_to(ROOT)).replace("\\", "/")
            entry["acquired_file"] = spec["filename"]
        data = bounded_read_json(dest, spec["compressed"])
        if src_id == "abcd":
            # Inspect actual ABCD structure
            splits = {k: len(v) for k, v in data.items() if isinstance(v, list)}
            sample = data["train"][0] if isinstance(data, dict) and data.get("train") else None
            summary[src_id] = {
                "sha256": entry["sha256"],
                "splits": splits,
                "sample_keys": sorted(sample.keys()) if isinstance(sample, dict) else [],
                "sample_turns_type": type(sample.get("original")).__name__ if isinstance(sample, dict) else None,
            }
        else:
            sample = data[0] if isinstance(data, list) and data else None
            summary[src_id] = {
                "sha256": entry["sha256"],
                "records": len(data) if isinstance(data, list) else 0,
                "sample_keys": sorted(sample.keys()) if isinstance(sample, dict) else [],
                "sample_utterance_keys": sorted(sample["utterances"][0].keys()) if isinstance(sample, dict) and sample.get("utterances") else [],
            }
    if not verify_only:
        MANIFEST_PATH.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify-only", action="store_true")
    args = parser.parse_args()
    print(json.dumps(fetch_all(verify_only=args.verify_only), indent=2))
