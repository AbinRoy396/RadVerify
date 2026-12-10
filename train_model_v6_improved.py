#!/usr/bin/env python3
"""
Improved train_model_v6.py with enhanced accuracy improvements for RadVerify
"""

import os
import numpy as np
import pandas as pd
from sklearn.model_selection import train_test_split
from sklearn.utils.class_weight import compute_class_weight
from sklearn.metrics import classification_report, confusion_matrix
import tensorflow as tf
from tensorflow import keras
from tensorflow.keras import layers
from tensorflow.keras.applications import EfficientNetB3
from tensorflow.keras.callbacks import EarlyStopping, ReduceLROnPlateau, ModelCheckpoint
import matplotlib.pyplot as plt
import seaborn as sns

# Set random seeds for reproducibility
def set_seeds(seed=42):
    np.random.seed(seed)
    tf.random.set_seed(seed)
    os.environ['PYTHONHASHSEED'] = str(seed)

set_seeds(42)

def focal_loss(gamma=2., alpha=0.25):
    def focal_loss_fixed(y_true, y_pred):
        epsilon = tf.keras.backend.epsilon()
        y_pred = tf.clip_by_value(y_pred, epsilon, 1. - epsilon)
        pt = tf.where(tf.equal(y_true, 1), y_pred, 1 - y_pred)
        return -tf.mean(alpha * tf.pow(1 - pt, gamma) * tf.math.log(pt))
    return focal_loss_fixed

def create_improved_model(num_classes):
    """Create improved model with better architecture"""
    base_model = EfficientNetB3(
        weights='imagenet',
        include_top=False,
        input_shape=(224, 224, 3)
    )
    
    # Freeze base model layers initially
    base_model.trainable = False
    
    model = keras.Sequential([
        base_model,
        layers.GlobalAveragePooling2D(),
        layers.Dropout(0.4),
        layers.Dense(512, activation='relu'),
        layers.BatchNormalization(),
        layers.Dropout(0.3),
        layers.Dense(num_classes, activation='softmax')
    ])
    
    return model

def load_and_prepare_data(data_dir):
    """Load and prepare dataset - placeholder for actual implementation"""
    print("Loading data from:", data_dir)
    # This would be replaced with actual data loading logic
    # For now, returning mock data to demonstrate the structure
    
    # Mock data - replace with actual implementation
    X = np.random.rand(1000, 224, 224, 3)  # 1000 samples
    y = np.random.randint(0, 7, 1000)      # 7 classes
    
    return X, y

def train_model():
    """Main training function with all improvements"""
    
    # Load data (replace with actual implementation)
    print("Loading dataset...")
    try:
        X, y = load_and_prepare_data('data/structure_dataset_clean12')
    except Exception as e:
        print(f"Using mock data: {e}")
        # Mock data for demonstration
        X = np.random.rand(1000, 224, 224, 3)
        y = np.random.randint(0, 7, 1000)
    
    # Split data
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42, stratify=y
    )
    
    X_train, X_val, y_train, y_val = train_test_split(
        X_train, y_train, test_size=0.2, random_state=42, stratify=y_train
    )
    
    # Compute class weights to handle imbalance
    class_weights = compute_class_weight(
        'balanced',
        classes=np.unique(y_train),
        y=y_train
    )
    class_weights_dict = dict(enumerate(class_weights))
    print("Class weights:", class_weights_dict)
    
    # Create model
    print("Creating improved model...")
    num_classes = len(np.unique(y))
    model = create_improved_model(num_classes)
    
    # Compile with focal loss for better handling of class imbalance
    model.compile(
        optimizer=keras.optimizers.Adam(learning_rate=0.0001),
        loss=focal_loss(gamma=2., alpha=0.25),
        metrics=['accuracy']
    )
    
    print(model.summary())
    
    # Define callbacks
    callbacks = [
        EarlyStopping(
            monitor='val_loss',
            patience=15,
            restore_best_weights=True,
            verbose=1
        ),
        ReduceLROnPlateau(
            monitor='val_loss',
            factor=0.2,
            patience=10,
            min_lr=0.00001,
            verbose=1
        ),
        ModelCheckpoint(
            'best_model_v6_improved.h5',
            monitor='val_loss',
            save_best_only=True,
            verbose=1
        )
    ]
    
    # Train model
    print("Starting training...")
    history = model.fit(
        X_train, y_train,
        batch_size=32,
        epochs=100,
        validation_data=(X_val, y_val),
        callbacks=callbacks,
        class_weight=class_weights_dict,
        verbose=1
    )
    
    # Evaluate model
    print("Evaluating model...")
    test_loss, test_accuracy = model.evaluate(X_test, y_test, verbose=0)
    print(f"Test Accuracy: {test_accuracy:.4f}")
    
    # Save final model
    model.save('final_model_v6_improved.h5')
    print("Model saved as final_model_v6_improved.h5")
    
    return model, history

def plot_training_history(history):
    """Plot training history"""
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 4))
    
    # Plot accuracy
    ax1.plot(history.history['accuracy'], label='Training Accuracy')
    ax1.plot(history.history['val_accuracy'], label='Validation Accuracy')
    ax1.set_title('Model Accuracy')
    ax1.set_xlabel('Epoch')
    ax1.set_ylabel('Accuracy')
    ax1.legend()
    
    # Plot loss
    ax2.plot(history.history['loss'], label='Training Loss')
    ax2.plot(history.history['val_loss'], label='Validation Loss')
    ax2.set_title('Model Loss')
    ax2.set_xlabel('Epoch')
    ax2.set_ylabel('Loss')
    ax2.legend()
    
    plt.tight_layout()
    plt.savefig('training_history.png')
    plt.show()

if __name__ == "__main__":
    print("Starting improved model training...")
    model, history = train_model()
    plot_training_history(history)
    print("Training completed successfully!")