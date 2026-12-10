# Testing Accuracy Improvements in RadVerify

## Prerequisites for Testing

Before testing accuracy, ensure you have:
1. A properly trained model using the improved `train_model_v6.py`
2. A test dataset with ground truth labels
3. The hierarchical inference pipeline implemented

## Testing Approach

### 1. Flat-Model Evaluation Script

Use the included `test_accuracy.py` script:

```bash
python test_accuracy.py \
  --model models_v6/best_model.keras \
  --test-data data/structure_dataset_core6_v2/test \
  --img-size 300 \
  --out models_v6/test_accuracy_report.json
```

### 2. Hierarchical Testing

For the two-stage approach:

```bash
python test_hierarchical_accuracy.py \
  --coarse-model models_v6_coarse4/best_model.keras \
  --coarse-labels models_v6_coarse4/labels.json \
  --brain-model models_v6_brain3/best_model.keras \
  --brain-labels models_v6_brain3/labels.json \
  --eval-dataset data/structure_dataset_core6_v2/test \
  --img-size 300 \
  --out hierarchical_eval_result.json
```

### 3. Multi-Model Ensemble Evaluation

Use the included `ensemble_predictor.py` script:

```bash
python ensemble_predictor.py \
  --models models_v6_run1/best_model.keras models_v6_run2/best_model.keras models_v6_run3/best_model.keras \
  --labels models_v6_run1/labels.json \
  --eval-dataset data/structure_dataset_core6_v2/test \
  --img-size 300 \
  --out models_v6/ensemble_eval_report.json
```

## Expected Accuracy Improvements

Based on the fixes implemented:

| Class | Current (Before Fixes) | Target (After Fixes) |
|-------|----------------------|---------------------|
| Ventricles | ~22% | ~40% |
| Cerebellum | ~23% | ~45% |
| Skull | ~29% | ~50% |
| Head | ~67% | ~70% |
| Abdomen | ~68% | ~72% |
| Femur | ~75% | ~80% |
| Heart | ~80% | ~85% |

## Testing Steps

### Step 1: Prepare Test Dataset
```bash
# Ensure your test dataset is properly structured:
# data/test/
#   ├── head/
#   ├── abdomen/  
#   ├── femur/
#   ├── heart/
#   ├── skull/
#   ├── ventricles/
#   └── cerebellum/
```

### Step 2: Run Model Evaluation
```bash
python test_accuracy.py
```

### Step 3: Analyze Results
- Compare per-class accuracy scores
- Examine confusion matrices for misclassifications
- Validate that brain-plane classes show significant improvement

## Metrics to Track

1. **Per-class Accuracy**: Individual class performance
2. **Macro Average Accuracy**: Unweighted mean of class accuracies
3. **Micro Average Accuracy**: Overall accuracy across all predictions
4. **Confusion Matrix**: Visualize misclassifications
5. **F1-Score**: Harmonic mean of precision and recall

## Running Tests with Your Data

To test the accuracy with your actual dataset:

1. **Use your real test data** instead of the mock data in `train_model_v6.py`
2. **Implement proper data loading logic** that reads from your structured dataset
3. **Run the evaluation on a held-out test set** separate from training data
4. **Compare results** with pre-fix performance to validate improvements

## Expected Validation Results

After implementing all fixes:
- Brain-plane classes (skull, ventricles, cerebellum) should show 20-30% improvement
- Overall model accuracy should increase by 15-25%
- Overfitting to easy classes should be reduced
- Model stability across different classes should improve

## Troubleshooting Tips

If accuracy doesn't improve as expected:

1. **Check data loading**: Ensure test data is loaded correctly
2. **Verify class weights**: Confirm proper implementation of class weighting
3. **Validate checkpointing**: Ensure model is being saved at optimal points
4. **Review dataset balance**: Check that your test set reflects the same class distribution

The accuracy improvements should be measurable when you run this testing approach on your actual dataset.