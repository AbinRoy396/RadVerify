#!/usr/bin/env python3
"""Test the integrated pipeline."""

import sys
import os
import numpy as np
import cv2

# Add project root to path
sys.path.insert(0, '/mnt/d/New folder/RadVerify-0.2.0')

from radverify.integrated_pipeline import get_pipeline
from radverify.config import get_config

def create_test_image():
    """Create a synthetic ultrasound-like test image."""
    # Create a 512x512 grayscale image with some structure
    img = np.zeros((512, 512), dtype=np.uint8)
    
    # Add some noise
    noise = np.random.normal(0, 20, img.shape).astype(np.int16)
    img = np.clip(img + noise, 0, 255).astype(np.uint8)
    
    # Add elliptical structure (simulating fetal head)
    center = (256, 256)
    axes = (100, 80)
    cv2.ellipse(img, center, axes, 0, 0, 360, 180, -1)
    
    # Add smaller ellipse (simulating abdomen)
    cv2.ellipse(img, (256, 380), (60, 55), 0, 0, 360, 150, -1)
    
    # Add line (simulating femur)
    cv2.line(img, (400, 400), (480, 400), 120, 3)
    
    # Convert to RGB
    img_rgb = cv2.cvtColor(img, cv2.COLOR_GRAY2RGB)
    return img_rgb

def test_pipeline():
    """Test the full pipeline."""
    print("Creating test image...")
    test_image = create_test_image()
    
    # Sample fetal ultrasound report
    test_report = """
    FETAL ULTRASOUND REPORT
    
    Gestational Age: 22 weeks 3 days
    
    Biometry:
    BPD: 52.4 mm
    HC: 198.2 mm
    AC: 172.5 mm
    FL: 28.3 mm
    
    Anatomy:
    Head: Skull intact, ventricles normal, cerebellum visualized
    Face: Profile normal
    Heart: Four-chamber view normal
    Spine: Vertebrae aligned, skin coverage intact
    Abdomen: Stomach visualized, kidneys normal
    Limbs: Femurs and humeri present
    Placenta: Anterior, grade 1
    Amniotic fluid: Normal volume
    
    Impression: Normal fetal anatomy for gestational age.
    """
    
    print("Initializing pipeline...")
    pipeline = get_pipeline()
    
    print("Running verification...")
    result = pipeline.run(test_image, test_report)
    
    print("\n=== PIPELINE RESULTS ===")
    print(f"Total time: {result['timing']['total_ms']:.1f}ms")
    print(f"  Enhancement: {result['timing']['enhancement_ms']:.1f}ms")
    print(f"  Classification: {result['timing']['classification_ms']:.1f}ms")
    print(f"  Biometry: {result['timing']['biometry_ms']:.1f}ms")
    print(f"  NLP Parsing: {result['timing']['nlp_parsing_ms']:.1f}ms")
    print(f"  Verification: {result['timing']['verification_ms']:.1f}ms")
    
    print(f"\nClassification: {result['classification']['top_class']} ({result['classification']['top_confidence']:.2%})")
    print(f"All predictions:")
    for k, v in result['classification']['predictions'].items():
        det = result['classification']['detected_structures'][k]
        print(f"  {k}: {v:.2%} -> present={det['present']} (thresh={det['threshold_used']:.2f})")
    
    print(f"\nBiometry:")
    for k, v in result['biometry'].items():
        print(f"  {k}: {v['value']} {v['unit']} (conf={v['confidence']}, method={v['method']})")
    
    print(f"\nParsed Report:")
    print(f"  Measurements mentioned: {sum(1 for m in result['parsed_report']['measurements'].values() if m['mentioned'])}")
    print(f"  Structures mentioned: {sum(len(cat) for cat in result['parsed_report']['structures'].values())}")
    
    print(f"\nVerification:")
    print(f"  Semantic Similarity: {result['verification']['semantic_similarity']:.3f}")
    print(f"  Confidence Score: {result['verification']['confidence_score']:.3f}")
    print(f"  Discrepancy Score: {result['verification']['discrepancy_score']:.3f}")
    print(f"  CRS: {result['verification']['crs']['crs']:.3f}")
    print(f"  Decision: {result['verification']['crs']['decision']}")
    print(f"  Agreement Rate: {result['verification']['agreement_rate']:.2%}")
    print(f"  Risk Level: {result['verification']['risk_level']}")
    print(f"  Discrepancy Counts:")
    for k, v in result['verification']['discrepancy_counts'].items():
        if v > 0:
            print(f"    {k}: {v}")
    
    print("\n=== Measurement Comparisons ===")
    for comp in result['verification']['measurement_comparisons']:
        print(f"  {comp['finding']}: {comp['status']} (AI={comp['ai_value']}, Report={comp['report_value']}, severity={comp['severity']})")
    
    print("\n=== Structure Comparisons ===")
    for comp in result['verification']['structure_comparisons']:
        print(f"  {comp['finding']}: {comp['status']} (AI={comp['ai_present']}, Report={comp['report_mentioned']}, severity={comp['severity']})")
    
    print("\n✅ Pipeline test completed successfully!")
    return result

if __name__ == "__main__":
    test_pipeline()