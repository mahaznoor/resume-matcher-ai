"""Score the fixed Golden set once; no label-dependent fitting or tuning."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from matcher.ranking.hybrid_matcher import DEFAULT_CONFIG, HybridMatcher, keyword_baseline_score

DEFAULT_DATASET = ROOT / "data/evaluation/golden_eval_v1.jsonl"
DEFAULT_MANIFEST = ROOT / "data/evaluation/golden_eval_v1.manifest.json"


def load_frozen_dataset(dataset: Path, manifest: Path) -> tuple[list[dict], dict]:
    expected = json.loads(manifest.read_text(encoding="utf-8"))
    raw = dataset.read_bytes()
    checksum = hashlib.sha256(raw).hexdigest()
    if checksum != expected["sha256"]:
        raise ValueError("Golden dataset SHA-256 mismatch; do not evaluate modified holdout")
    rows = [json.loads(line) for line in raw.splitlines() if line.strip()]
    if len(rows) != expected["pairs"]:
        raise ValueError("Golden dataset row count mismatch")
    if any(type(row["relevance"]) is not int or not 0 <= row["relevance"] <= 3 for row in rows):
        raise ValueError("Expected integer relevance grades from 0 to 3")
    return rows, expected


def precision_at_k(labels: list[int], k: int = 5) -> float:
    if k <= 0:
        raise ValueError("k must be positive")
    # Grade 2 and 3 count as shortlist-worthy. Missing results count as misses.
    return sum(label >= 2 for label in labels[:k]) / k


def ndcg_at_k(labels: list[int], k: int = 10) -> float:
    if k <= 0:
        raise ValueError("k must be positive")
    def dcg(values: list[int]) -> float:
        return sum((2**value - 1) / math.log2(index + 2)
                   for index, value in enumerate(values[:k]))
    ideal = dcg(sorted(labels, reverse=True))
    return dcg(labels) / ideal if ideal else 0.0


def evaluate(rows: list[dict], config_path: Path = DEFAULT_CONFIG) -> dict:
    jobs, candidates, queries = {}, {}, defaultdict(dict)
    details = {}
    for row in rows:
        query, job_id = row["query_id"], row["job"]["job_id"]
        if job_id in jobs and jobs[job_id] != row["job"]:
            raise ValueError("Inconsistent job definition")
        if query in candidates and candidates[query] != row["candidate"]:
            raise ValueError("Inconsistent query candidate")
        if job_id in queries[query]:
            raise ValueError("Duplicate query/job pair")
        jobs[job_id] = row["job"]
        candidates[query] = row["candidate"]
        queries[query][job_id] = row
        details[query] = row
    matcher = HybridMatcher(list(jobs.values()), config_path)
    records = []
    for query, pairs in sorted(queries.items()):
        candidate = candidates[query]
        baseline = sorted(pairs, key=lambda j: (-keyword_baseline_score(candidate, jobs[j]), j))
        hybrid = [row["job_id"] for row in matcher.rank(candidate, pairs)]
        for name, ranking in (("Keyword baseline", baseline), ("Hybrid matcher", hybrid)):
            labels = [pairs[j]["relevance"] for j in ranking]
            records.append({
                "query_id": query, "method": name,
                "role_family": details[query]["role_family"],
                "experience_slice": details[query]["experience_slice"],
                "resume_length": details[query]["resume_length"],
                "precision_at_5": precision_at_k(labels),
                "ndcg_at_10": ndcg_at_k(labels),
                "hard_negatives_top5": sum(pairs[j]["hard_negative"] for j in ranking[:5]),
            })

    def averages(items):
        return {metric: sum(row[metric] for row in items) / len(items)
                for metric in ("precision_at_5", "ndcg_at_10", "hard_negatives_top5")}

    methods = ("Keyword baseline", "Hybrid matcher")
    overall = {method: averages([r for r in records if r["method"] == method]) for method in methods}
    slices = {}
    for dimension in ("role_family", "experience_slice", "resume_length"):
        slices[dimension] = {
            value: {method: averages([r for r in records if r["method"] == method and r[dimension] == value])
                    for method in methods}
            for value in sorted({r[dimension] for r in records})
        }
    return {"query_count": len(queries), "pair_count": len(rows),
            "overall": overall, "slices": slices, "per_query": records}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, default=DEFAULT_DATASET)
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    parser.add_argument("--output", type=Path, help="Optional JSON report path")
    args = parser.parse_args()
    rows, manifest = load_frozen_dataset(args.dataset, args.manifest)
    result = evaluate(rows, args.config)
    print(f"Golden set: {manifest['version']} | {result['pair_count']} pairs | {result['query_count']} queries")
    print(f"SHA-256: {manifest['sha256']}")
    print("| Method | Precision@5 | NDCG@10 |")
    print("| --- | ---: | ---: |")
    for method, metrics in result["overall"].items():
        print(f"| {method} | {metrics['precision_at_5']:.4f} | {metrics['ndcg_at_10']:.4f} |")
    print("\nMean hard negatives in top 5:")
    for method, metrics in result["overall"].items():
        print(f"{method}: {metrics['hard_negatives_top5']:.4f}")
    print("\nEvaluation slices (Precision@5 / NDCG@10):")
    for dimension, values in result["slices"].items():
        for value, methods in values.items():
            print(dimension, value, " | ".join(f"{m}: {s['precision_at_5']:.4f} / {s['ndcg_at_10']:.4f}" for m,s in methods.items()))
    if args.output:
        args.output.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
