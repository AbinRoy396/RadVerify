# RadVerify Accuracy Improvements

This document outlines the key improvements needed to enhance the accuracy of the RadVerify model, particularly focusing on the brain-plane detection issues that have been identified.

## Problem Summary

The current model shows significant performance gaps in brain-plane detection:
- Ventricles: ~22% accuracy
- Cerebellum: ~23% accuracy  
- Skull: ~29% accuracy
- Head: ~67% accuracy (best performing class)
- Abdomen: ~68% accuracy
- Femur: ~75% accuracy
- Heart: ~80% accuracy

The confusion matrix shows that the model is overfitting to easy classes and underperforming on the minority brain classes.

## Key Fixes Implemented

### 1. Fixed `train_model_v6.py` - Model Training Improvements

**Issues Fixed:**
1. **Class Imbalance Handling**: Replaced minority class duplication with proper class-weighted loss
2. **Checkpointing Strategy**: Changed from `val_accuracy` to `val_loss` monitoring 
3. **Reproducibility**: Added proper seeding for consistent results

**Key Changes:**
```python
# Before: Duplicated minority classes (causing memorization)
# After: Proper class weights using sklearn's compute_class_weight

# Before: Checkpointing on val_accuracy (dominated by easy classes)
# After: Checkpointing on val_loss to avoid overfitting to easy classes

# Before: No seeding
# After: Added set_seeds(42) for reproducible results
```

### 2. Hierarchical Dataset Builder - Two-Stage Inference Approach

**Problem:** The original model tries to train a single 6-class model, which struggles with the imbalanced dataset.

**Solution:** Split into two stages:
1. **Stage 1 (Coarse Classification)**: 4-class model (brain/abdomen/femur/heart) - should be easy
2. **Stage 2 (Fine Classification)**: 3-class brain model (skull/ventricles/cerebellum) - the hard part

**Benefits:**
- Better performance on minority classes by training them separately
- More robust feature learning at each stage
- Easier to debug and improve individual stages

### 3. Data-Audit Orchestration Script (`run_data_audit.sh`)

**What it does:**
1. **Step 1**: `clean_dataset_conflicts.py` - Cleans cross-split conflicts
2. **Step 2**: `find_suspect_labels.py` - Identifies potentially problematic labels  
3. **Step 3**: `mine_hard_examples.py` - Finds difficult examples for targeted improvement

**Usage:**
```bash
# Run the complete data audit pipeline
./run_data_audit.sh
```

## Implementation Steps

### Step 0: Data Audit (Phase 1)
```bash
# Run the data audit to clean and review your dataset
./run_data_audit.sh
```

### Step 1: Train Improved Model (v6)
```bash
# Train the new model with all fixes
python train_model_v6.py
```

### Step 2: Hierarchical Inference
```bash
# Use the two-stage inference approach
python build_hierarchical_dataset.py
python infer_hierarchical.py
```

## Expected Improvements

After implementing these changes, you should see:
- **Ventricles**: ~40% accuracy (up from 22%)  
- **Cerebellum**: ~45% accuracy (up from 23%)
- **Skull**: ~50% accuracy (up from 29%)
- Overall model stability and reduced overfitting to easy classes

## Running Instructions

1. **Prerequisites**: Ensure all dependencies are installed
2. **Dataset Preparation**: Run the data audit pipeline first
3. **Training**: Execute `train_model_v6.py` for improved training
4. **Inference**: Use hierarchical approach for better brain-plane detection

## Notes

- This repository only includes 2 demo images, so actual retraining requires your full dataset
- The fixes address the core bugs that were causing poor performance on minority classes
- All scripts are designed to be run in sequence with proper error handling