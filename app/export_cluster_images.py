import argparse
import json
import os
import shutil
from pathlib import Path

from process_data import ProcessData


DEFAULT_IMAGE_ROOT = "/home/mialo/shanmu/retailsense/data_to_run_for_retailsense_client/data/img"


def copy_cluster_images(result, labels, image_root, output_dir):
    image_root = Path(image_root).expanduser()
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    wanted_labels = set(labels)
    manifest = []

    for cluster in result:
        cluster_label = int(cluster.get("cluster_label"))
        if cluster_label not in wanted_labels:
            continue

        cluster_dir = output_dir / f"cluster_{cluster_label}"
        cluster_dir.mkdir(parents=True, exist_ok=True)

        cluster_manifest = {
            "cluster_label": cluster_label,
            "logs": []
        }

        for log in cluster.get("logs", []):
            event_id = log.get("event_id")
            event_dir = cluster_dir / f"event_{event_id}"
            event_dir.mkdir(parents=True, exist_ok=True)

            image_names = log.get("image_paths") or []
            copied_images = []
            missing_images = []

            for image_name in image_names:
                source_path = image_root / image_name
                target_path = event_dir / image_name

                if source_path.exists():
                    shutil.copy2(source_path, target_path)
                    copied_images.append(image_name)
                else:
                    missing_images.append(image_name)

            cluster_manifest["logs"].append({
                "event_id": event_id,
                "reference_no": log.get("reference_no"),
                "image_paths": image_names,
                "copied_images": copied_images,
                "missing_images": missing_images
            })

        manifest.append(cluster_manifest)

    manifest_path = output_dir / "manifest.json"
    with manifest_path.open("w") as f:
        json.dump(manifest, f, indent=2)

    return manifest_path, manifest


def parse_label_range(value):
    if "-" in value:
        start, end = value.split("-", 1)
        return list(range(int(start), int(end) + 1))
    return [int(part.strip()) for part in value.split(",") if part.strip()]


def main():
    parser = argparse.ArgumentParser(description="Export clustered event images for manual verification.")
    parser.add_argument("--store-id", type=int, required=True)
    parser.add_argument("--target-date", required=True)
    parser.add_argument("--threshold-seconds", type=int, default=60)
    parser.add_argument("--best-eps", type=float, default=0.02)
    parser.add_argument("--labels", default="0-11")
    parser.add_argument("--image-root", default=DEFAULT_IMAGE_ROOT)
    parser.add_argument("--output-dir", default="data/cluster_verification")
    args = parser.parse_args()

    labels = parse_label_range(args.labels)

    obj = ProcessData(load_model=False)
    result = obj.cluster_and_mark_customers(
        store_id=args.store_id,
        target_date=args.target_date,
        threshold_seconds=args.threshold_seconds,
        best_eps=args.best_eps
    )

    manifest_path, manifest = copy_cluster_images(
        result=result,
        labels=labels,
        image_root=args.image_root,
        output_dir=args.output_dir
    )

    total_events = sum(len(cluster["logs"]) for cluster in manifest)
    total_copied = sum(
        len(log["copied_images"])
        for cluster in manifest
        for log in cluster["logs"]
    )
    total_missing = sum(
        len(log["missing_images"])
        for cluster in manifest
        for log in cluster["logs"]
    )

    print(f"exported_clusters: {len(manifest)}")
    print(f"exported_events: {total_events}")
    print(f"copied_images: {total_copied}")
    print(f"missing_images: {total_missing}")
    print(f"manifest: {manifest_path}")


if __name__ == "__main__":
    main()
