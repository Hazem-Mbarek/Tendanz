"""Test RapidOCR API"""
from rapidocr import RapidOCR
import numpy as np

# Create a simple test image
img = np.ones((100, 100, 3), dtype=np.uint8) * 255

ocr = RapidOCR()
result = ocr(img)

print(f"Result type: {type(result)}")
print(f"Result: {result}")
if hasattr(result, '__dict__'):
    print(f"Result attributes: {list(result.__dict__.keys())}")
if hasattr(result, 'detected'):
    print(f"Has detected: {result.detected}")
    print(f"Detected type: {type(result.detected)}")
