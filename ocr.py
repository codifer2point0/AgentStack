import os
from typing import Optional

from PIL import Image
import pytesseract


def set_tesseract_cmd(tesseract_cmd: Optional[str] = None) -> None:
    """Set pytesseract.tesseract_cmd if provided.

    If not provided, we keep pytesseract's current configuration.
    """
    if tesseract_cmd:
        pytesseract.pytesseract.tesseract_cmd = tesseract_cmd


def ocr_image_to_text(image_path: str, lang: str = "eng", tesseract_cmd: Optional[str] = None,
                       tessdata_dir: Optional[str] = None) -> str:
    """OCR an image file and return extracted text.

    tessdata_dir defaults to ../tessdata relative to this file if it exists.
    """
    if tesseract_cmd:
        set_tesseract_cmd(tesseract_cmd)

    if not os.path.exists(image_path):
        return f"Error: Image not found: {image_path}"

    if tessdata_dir is None:
        # Default to repository-local tessdata if present
        repo_tessdata = os.path.join(os.path.dirname(__file__), "tessdata")
        if os.path.isdir(repo_tessdata):
            tessdata_dir = repo_tessdata
        else:
            tessdata_dir = None

    config_parts = []
    if tessdata_dir:
        # Point Tesseract to the local language data folder
        config_parts.append(f"--tessdata-dir \"{tessdata_dir}\"")
    config_parts.append(f"-l {lang}")

    try:
        img = Image.open(image_path)
        text = pytesseract.image_to_string(img, config=" ".join(config_parts))
        return text.strip()
    except Exception as e:
        return f"OCR error: {e}"

