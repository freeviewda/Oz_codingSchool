
"""
AI 폐렴 예측 모델 성능 평가 스크립트

CSV 형식:
image_path,label
media/evaluation/normal_001.jpg,0
media/evaluation/pneumonia_001.jpg,1

label:
0 = NORMAL
1 = PNEUMONIA
"""

import argparse
import csv
import json
import sys
import time
from pathlib import Path
from statistics import mean

# 프로젝트 루트 경로를 Python import 경로에 추가
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from worker.model import DEFAULT_THRESHOLD, predict_image


def load_dataset(csv_path: Path) -> list[dict]:
    """CSV에서 이미지 경로와 정답 라벨을 읽습니다."""
    if not csv_path.is_file():
        raise FileNotFoundError(f"평가 데이터 CSV를 찾을 수 없습니다: {csv_path}")

    samples = []

    with csv_path.open("r", encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)

        if not {"image_path", "label"}.issubset(reader.fieldnames or []):
            raise ValueError("CSV에는 image_path와 label 컬럼이 필요합니다.")

        for row_number, row in enumerate(reader, start=2):
            image_path = Path(row["image_path"].strip())

            if not image_path.is_absolute():
                image_path = PROJECT_ROOT / image_path

            try:
                label = int(row["label"])
            except (TypeError, ValueError) as exc:
                raise ValueError(
                    f"{row_number}행의 label은 0 또는 1이어야 합니다."
                ) from exc

            if label not in (0, 1):
                raise ValueError(
                    f"{row_number}행의 label은 0 또는 1이어야 합니다."
                )

            if not image_path.is_file():
                raise FileNotFoundError(
                    f"{row_number}행의 이미지 파일을 찾을 수 없습니다: {image_path}"
                )

            samples.append(
                {
                    "image_path": image_path,
                    "label": label,
                }
            )

    if not samples:
        raise ValueError("평가 데이터가 비어 있습니다.")

    return samples


def evaluate(samples: list[dict], threshold: float) -> dict:
    """모델 예측 결과를 바탕으로 성능 지표와 응답 시간을 계산합니다."""
    true_positive = 0
    true_negative = 0
    false_positive = 0
    false_negative = 0

    inference_times = []
    errors = []

    total_start = time.perf_counter()

    for sample in samples:
        image_path = sample["image_path"]
        actual_label = sample["label"]

        try:
            start = time.perf_counter()

            result = predict_image(
                image_path,
                threshold=threshold,
                include_cam=False,
            )

            elapsed_ms = (time.perf_counter() - start) * 1000
            inference_times.append(elapsed_ms)

            predicted_label = int(result["label"])

            if predicted_label == 1 and actual_label == 1:
                true_positive += 1
            elif predicted_label == 0 and actual_label == 0:
                true_negative += 1
            elif predicted_label == 1 and actual_label == 0:
                false_positive += 1
            else:
                false_negative += 1

        except Exception as exc:
            errors.append(
                {
                    "image": str(image_path),
                    "error": str(exc),
                }
            )

    total_elapsed_ms = (time.perf_counter() - total_start) * 1000

    evaluated_count = (
        true_positive + true_negative + false_positive + false_negative
    )

    if evaluated_count == 0:
        raise RuntimeError("평가에 성공한 이미지가 없습니다.")

    accuracy = (true_positive + true_negative) / evaluated_count
    recall_denominator = true_positive + false_negative

    recall = (
        true_positive / recall_denominator
        if recall_denominator > 0
        else None
    )

    return {
        "model_version": "pediatric-cxr-light3-v1.0",
        "threshold": threshold,
        "total_images": len(samples),
        "evaluated_images": evaluated_count,
        "failed_images": len(errors),
        "accuracy": round(accuracy, 4),
        "recall": round(recall, 4) if recall is not None else None,
        "recall_note": (
            None
            if recall is not None
            else "정답이 PNEUMONIA인 이미지가 없어 Recall을 계산할 수 없습니다."
        ),
        "average_inference_ms": round(mean(inference_times), 2),
        "total_elapsed_ms": round(total_elapsed_ms, 2),
        "confusion_matrix": {
            "true_positive": true_positive,
            "true_negative": true_negative,
            "false_positive": false_positive,
            "false_negative": false_negative,
        },
        "errors": errors,
    }


def main():
    parser = argparse.ArgumentParser(
        description="폐렴 예측 AI 모델 성능 평가"
    )
    parser.add_argument(
        "--csv",
        type=Path,
        default=Path("data/evaluation/labels.csv"),
        help="평가 데이터 CSV 경로",
    )
    parser.add_argument(
        "--threshold",
        type=float,
        default=DEFAULT_THRESHOLD,
        help="폐렴 예측 임계값",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("docs/ai_evaluation_result.json"),
        help="평가 결과 JSON 저장 경로",
    )

    args = parser.parse_args()

    csv_path = args.csv
    if not csv_path.is_absolute():
        csv_path = PROJECT_ROOT / csv_path

    output_path = args.output
    if not output_path.is_absolute():
        output_path = PROJECT_ROOT / output_path

    try:
        samples = load_dataset(csv_path)
        result = evaluate(samples, args.threshold)

        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(
            json.dumps(result, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

        print("\n===== AI 모델 성능 평가 결과 =====")
        print(json.dumps(result, ensure_ascii=False, indent=2))
        print(f"\n결과 파일 저장: {output_path}")

    except (FileNotFoundError, ValueError, RuntimeError) as exc:
        print(f"\n평가를 진행할 수 없습니다: {exc}", file=sys.stderr)
        print(
            "CSV와 실제 정답 라벨이 있는 평가 데이터셋을 준비해주세요.",
            file=sys.stderr,
        )
        sys.exit(1)


if __name__ == "__main__":
    main()
