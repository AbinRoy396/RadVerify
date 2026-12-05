"""
Input Handler Module
Validates and processes uploaded scan images and doctor's report text.
"""

from pathlib import Path
from typing import Tuple, Dict, Any, Optional
from PIL import Image
import numpy as np


class InputHandler:
    """Handles validation and loading of input data."""
    
    ALLOWED_IMAGE_EXTENSIONS = {'.jpg', '.jpeg', '.png', '.bmp', '.tiff', '.dcm'}
    MAX_IMAGE_SIZE_MB = 50
    MIN_IMAGE_SIZE = (100, 100)
    
    def __init__(self):
        """Initialize InputHandler."""
        self.errors = []
    
    def validate_image(self, image_file) -> Tuple[bool, Optional[str]]:
        """
        Validate uploaded image file.
        
        Args:
            image_file: Uploaded image file object
            
        Returns:
            Tuple of (is_valid, error_message)
        """
        try:
            # Check if file exists
            if image_file is None:
                return False, "No image file provided"
            
            # Check file extension
            file_ext = Path(image_file.name).suffix.lower()
            if file_ext not in self.ALLOWED_IMAGE_EXTENSIONS:
                return False, f"Invalid file type. Allowed: {', '.join(self.ALLOWED_IMAGE_EXTENSIONS)}"
            
            # Check file size
            image_file.seek(0, 2)  # Seek to end
            file_size_mb = image_file.tell() / (1024 * 1024)
            image_file.seek(0)  # Reset to beginning
            
            if file_size_mb > self.MAX_IMAGE_SIZE_MB:
                return False, f"File too large. Maximum size: {self.MAX_IMAGE_SIZE_MB}MB"
            
            # Try to load image
            try:
                if file_ext == '.dcm':
                    image_file.seek(0)
                    import pydicom

                    dicom = pydicom.dcmread(image_file)
                    if int(dicom.get("NumberOfFrames", 1)) != 1:
                        return False, "Select a single DICOM frame before upload"
                    image = dicom.pixel_array
                    if image is None or image.size == 0:
                        return False, "Invalid DICOM file: empty pixel data"

                    if image.ndim >= 2:
                        height, width = image.shape[:2]
                        if width < self.MIN_IMAGE_SIZE[0] or height < self.MIN_IMAGE_SIZE[1]:
                            return False, f"Image too small. Minimum size: {self.MIN_IMAGE_SIZE}"

                    image_file.seek(0)
                else:
                    img = Image.open(image_file)
                    img.verify()  # Verify it's a valid image
                    image_file.seek(0)  # Reset after verify

                    # Reload for size check
                    img = Image.open(image_file)
                    width, height = img.size

                    if width < self.MIN_IMAGE_SIZE[0] or height < self.MIN_IMAGE_SIZE[1]:
                        return False, f"Image too small. Minimum size: {self.MIN_IMAGE_SIZE}"

                    image_file.seek(0)  # Reset for future use

            except Exception as e:
                return False, f"Invalid or corrupted image file: {str(e)}"
            
            return True, None
            
        except Exception as e:
            return False, f"Error validating image: {str(e)}"
    
    def validate_report(self, report_text: str) -> Tuple[bool, Optional[str]]:
        """
        Validate doctor's report text.
        
        Args:
            report_text: Text content of the report
            
        Returns:
            Tuple of (is_valid, error_message)
        """
        if not report_text or not report_text.strip():
            return False, "Report text is empty"
        
        if len(report_text.strip()) < 50:
            return False, "Report text too short (minimum 50 characters)"
        
        if len(report_text) > 50000:
            return False, "Report text too long (maximum 50,000 characters)"
        
        return True, None
    
    @staticmethod
    def _ultrasound_spacing(dicom, shape):
        # DICOM PS3.3 C.8.5.5. This value applies to the entire original frame.
        regions = dicom.get("SequenceOfUltrasoundRegions", ())
        if len(regions) != 1:
            return None
        region = regions[0]
        height, width = shape[:2]
        if (
            region.get("RegionSpatialFormat") != 1
            or region.get("RegionDataType") != 1
            or region.get("PhysicalUnitsXDirection") != 3
            or region.get("PhysicalUnitsYDirection") != 3
            or region.get("RegionLocationMinX0") != 0
            or region.get("RegionLocationMinY0") != 0
            or region.get("RegionLocationMaxX1") != width - 1
            or region.get("RegionLocationMaxY1") != height - 1
        ):
            return None
        try:
            spacing = 10 * np.abs(np.array([region.PhysicalDeltaX, region.PhysicalDeltaY], dtype=float))
        except (AttributeError, TypeError, ValueError):
            return None
        return tuple(map(float, spacing)) if np.isfinite(spacing).all() and (spacing > 0).all() else None

    def load_image(self, image_file) -> Tuple[Optional[np.ndarray], Optional[Dict[str, Any]]]:
        """
        Load image file into memory.
        
        Args:
            image_file: Image file object
            
        Returns:
            Tuple of (image_array, metadata)
        """
        try:
            # Validate first
            is_valid, error = self.validate_image(image_file)
            if not is_valid:
                raise ValueError(error)
            
            file_ext = Path(image_file.name).suffix.lower()
            if file_ext == '.dcm':
                image_file.seek(0)
                try:
                    import pydicom
                    try:
                        from pydicom.pixels import apply_voi_lut
                    except Exception:  # pragma: no cover - compatibility fallback
                        from pydicom.pixel_data_handlers.util import apply_voi_lut
                except Exception as e:
                    raise RuntimeError(f"pydicom is required for DICOM files: {e}")

                dicom = pydicom.dcmread(image_file)
                if int(dicom.get("NumberOfFrames", 1)) != 1:
                    raise ValueError("Select a single DICOM frame before upload")
                image = dicom.pixel_array
                image = apply_voi_lut(image, dicom)

                denom = float(image.max() - image.min())
                if denom > 0:
                    image = ((image - image.min()) / denom * 255).astype(np.uint8)
                else:
                    image = np.zeros_like(image, dtype=np.uint8)

                # Convert grayscale DICOM to RGB
                if image.ndim == 2:
                    img_array = np.stack([image] * 3, axis=-1)
                else:
                    img_array = image
            else:
                # Load image with PIL
                img = Image.open(image_file)

                # Convert to RGB if necessary
                if img.mode != 'RGB':
                    img = img.convert('RGB')

                # Convert to numpy array
                img_array = np.array(img)
            
            # Extract metadata
            metadata = {
                'filename': image_file.name,
                'format': 'DICOM' if file_ext == '.dcm' else img.format,
                'mode': 'RGB' if file_ext == '.dcm' else img.mode,
                'size': (img_array.shape[1], img_array.shape[0]),
                'width': img_array.shape[1],
                'height': img_array.shape[0],
                'channels': img_array.shape[2] if img_array.ndim == 3 else 1
            }
            
            if file_ext == '.dcm':
                metadata['pixel_spacing_mm_xy'] = self._ultrasound_spacing(dicom, img_array.shape)
            return img_array, metadata
            
        except Exception as e:
            raise RuntimeError(f"Error loading image: {str(e)}")
    
    def process_inputs(self, image_file, report_text: str) -> Dict[str, Any]:
        """
        Process and validate all inputs.
        
        Args:
            image_file: Uploaded image file
            report_text: Doctor's report text
            
        Returns:
            Dictionary containing processed inputs and validation results
        """
        results = {
            'valid': True,
            'errors': [],
            'image_array': None,
            'image_metadata': None,
            'report_text': None
        }
        
        # Validate and load image
        is_valid, error = self.validate_image(image_file)
        if not is_valid:
            results['valid'] = False
            results['errors'].append(f"Image validation failed: {error}")
        else:
            try:
                img_array, metadata = self.load_image(image_file)
                results['image_array'] = img_array
                results['image_metadata'] = metadata
            except Exception as e:
                results['valid'] = False
                results['errors'].append(f"Image loading failed: {str(e)}")
        
        # Validate report
        is_valid, error = self.validate_report(report_text)
        if not is_valid:
            results['valid'] = False
            results['errors'].append(f"Report validation failed: {error}")
        else:
            results['report_text'] = report_text.strip()
        
        return results
