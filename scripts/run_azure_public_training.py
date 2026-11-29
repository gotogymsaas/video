from __future__ import annotations

import json
import os
from pathlib import Path

from huggingface_hub import snapshot_download

from qaf_video.generative_research.train_video_dataset import train_micro_dataset


def main() -> None:
    repo_root = Path("/tmp/genai-mvs")
    snapshot_download(
        repo_id="AvihaiNaam/GenAI-MVS",
        repo_type="dataset",
        revision="main",
        local_dir=str(repo_root),
        allow_patterns=[
            "*.mp4",
            "README.md",
            "dataset_card.yaml",
            "annotations.json",
        ],
    )

    reference_dir = repo_root / "qaf_reference_frames"
    reference_dir.mkdir(parents=True, exist_ok=True)
    samples = []
    for index, video in enumerate(sorted(repo_root.rglob("*.mp4")), 1):
        relative = video.relative_to(repo_root)
        exercise = relative.parts[0]
        split = relative.parts[1]
        reference = reference_dir / f"{index:03d}-{video.stem}.jpg"
        import subprocess

        subprocess.run(
            [
                "ffmpeg",
                "-nostdin",
                "-v",
                "error",
                "-i",
                str(video),
                "-frames:v",
                "1",
                "-vf",
                "scale=576:-1",
                "-q:v",
                "2",
                "-y",
                str(reference),
            ],
            check=True,
            timeout=60,
        )
        import hashlib

        samples.append(
            {
                "id": f"azure-genai-mvs-{index:03d}",
                "split": split,
                "subject_id": f"public-subject-{index:03d}",
                "garment_id": f"public-garment-{index:03d}",
                "reference_image": reference.relative_to(repo_root).as_posix(),
                "video": relative.as_posix(),
                "prompt": f"Public CC BY 4.0 exercise: {exercise}",
                "rights": "CC BY 4.0",
                "consent_record": "Public dataset license; no identity matching",
                "fps": 12,
                "training_frame_count": 5,
            }
        )

    manifest = repo_root / "qaf_genai_mvs_82.json"
    manifest.write_text(
        json.dumps(
            {"schema": "qaf_cinematic_training_dataset_v1", "samples": samples},
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )

    output = Path(os.environ.get("AZUREML_OUTPUT_CHECKPOINTS", "/tmp/qaf-output"))
    report = train_micro_dataset(manifest, output, steps=100, seed=22, device="cpu")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
