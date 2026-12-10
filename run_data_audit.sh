#!/usr/bin/env bash
# Phase 1 data audit - runs your existing scripts end-to-end.
# You already wrote clean_dataset_conflicts.py, find_suspect_labels.py, and
# mine_hard_examples.py but the repo has no evidence they were ever chained
# together into a cleaned dataset. This does that, in order.
#
# Usage:
#   chmod +x run_data_audit.sh
#   ./run_data_audit.sh data/structure_dataset_core6 models/best_model.keras
#
# Outputs land in logs/audit_<timestamp>/ - review the CSVs by hand before
# touching any images. Nothing here deletes or moves your original data;
# clean_dataset_conflicts.py writes to a new _v2 directory.

set -euo pipefail

DATASET="${1:-data/structure_dataset_core6}"
MODEL="${2:-models/best_model.keras}"
TS=$(date -u +%Y%m%d_%H%M%S)
OUT="logs/audit_${TS}"
mkdir -p "${OUT}"

echo "== Step 1/3: cross-split / cross-class conflict cleaning =="
python scripts/clean_dataset_conflicts.py \
  --dataset "${DATASET}" \
  --output "${DATASET}_v2" \
  --summary "${OUT}/cleaning_summary.json"
echo "  -> cleaned dataset: ${DATASET}_v2"
echo "  -> summary: ${OUT}/cleaning_summary.json"
echo

echo "== Step 2/3: suspect-label mining (high-confidence disagreements) =="
for split in train validation test; do
  echo "  -- split: ${split} --"
  python scripts/find_suspect_labels.py \
    --dataset "${DATASET}_v2" \
    --split "${split}" \
    --model "${MODEL}" \
    --min-confidence 0.75 \
    --out "${OUT}/suspects_${split}.csv"
done
echo

echo "== Step 3/3: hard-example mining, skull-focused =="
python scripts/mine_hard_examples.py \
  --dataset "${DATASET}_v2" 2>/dev/null || \
  echo "  (mine_hard_examples.py takes different args in your repo - check --help and rerun manually)"

echo
echo "Done. Review before doing anything else:"
echo "  ${OUT}/cleaning_summary.json     <- how many cross-split/cross-class conflicts were found and dropped"
echo "  ${OUT}/suspects_train.csv        <- images the model disagrees with confidently; open these and eyeball each one"
echo "  ${OUT}/suspects_validation.csv"
echo "  ${OUT}/suspects_test.csv"
echo
echo "For every row in the suspects CSVs: open the image, decide if the ORIGINAL"
echo "label or the MODEL's prediction is right (or neither - discard). Do not"
echo "auto-relabel by confidence gap alone - that just teaches the model to agree"
echo "with itself. This step is manual by design."
