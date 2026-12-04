"""Download the small Jilin delivery split from the official LaDe-D Hub dataset."""
from __future__ import annotations

import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path


REPO_ID = "Cainiao-AI/LaDe-D"
FILENAME = "data/delivery_jl-00000-of-00001-a4fbefe3c368583c.parquet"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output-dir", type=Path,
        default=Path("data/external/lade_last_mile/raw"),
    )
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)

    try:
        from huggingface_hub import hf_hub_download
    except ImportError as exc:
        raise SystemExit("Install optional dependencies first: pip install -r requirements-experiments.txt") from exc

    downloaded = Path(hf_hub_download(
        repo_id=REPO_ID,
        repo_type="dataset",
        filename=FILENAME,
        local_dir=str(args.output_dir),
    ))
    manifest = {
        "dataset": REPO_ID,
        "file": FILENAME,
        "source_url": f"https://huggingface.co/datasets/{REPO_ID}/blob/main/{FILENAME}",
        "license_declared_by_hub": "apache-2.0",
        "retrieved_at_utc": datetime.now(timezone.utc).isoformat(),
        "local_path": str(downloaded),
        "file_size_bytes": downloaded.stat().st_size,
        "sha256": sha256(downloaded),
        "note": (
            "Review the dataset card and terms before research use or redistribution. "
            "Raw data must remain local and must not be committed to this repository."
        ),
    }
    manifest_path = args.output_dir / "download_manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    main()
