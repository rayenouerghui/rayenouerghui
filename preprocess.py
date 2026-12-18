from PIL import Image, ImageEnhance, ImageOps
import sys

input_path = sys.argv[1] if len(sys.argv) > 1 else "source-photo.png"
output_path = sys.argv[2] if len(sys.argv) > 2 else "source-prepped.png"

# Open and convert to grayscale
img = Image.open(input_path).convert("L")

# Enhance contrast significantly
img = ImageEnhance.Contrast(img).enhance(2.0)

# Enhance brightness slightly
img = ImageEnhance.Brightness(img).enhance(1.1)

# Auto contrast to stretch the histogram
img = ImageOps.autocontrast(img, cutoff=2)

# Save
img.save(output_path)
print(f"Preprocessed image saved to {output_path}")
