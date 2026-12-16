"""Creates a SYNTHETIC, typed test prescription (not a real patient or doctor)."""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

LINES = ["SYNTHETIC TEST PRESCRIPTION",
         "1. Tab Dolo 650  1 tab  1-0-1  x 5 days  after food",
         "2. Tab Combiflam  1 tab  BD  x 3 days",
         "3. Tab Ecosprin 75  1 tab  OD  x 30 days",
         "4. Tab Zyqorin 10  1 tab  HS  x 5 days"]

SECOND = ["SYNTHETIC TEST PRESCRIPTION B",
          "1. Tab Calpol 650  1 tab  TDS  x 3 days",
          "2. Tab Qrixotil 20  1 tab  OD  x 5 days"]


def render(lines, name):
    img = Image.new("RGB", (1500, 520), "white")
    draw = ImageDraw.Draw(img)
    try:
        font = ImageFont.truetype("DejaVuSans.ttf", 38)
    except OSError:
        font = ImageFont.load_default(38)
    for n, line in enumerate(lines):
        draw.text((50, 50 + n * 90), line, fill="black", font=font)
    out = Path(__file__).parent / "fixtures" / name
    img.save(out)
    print(out)


render(LINES, "sample_prescription.png")
render(SECOND, "sample_prescription_2.png")
