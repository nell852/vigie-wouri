"""M5 : accès à Tesseract (OCR) pour toute la mission 5 et le volet IA."""
from __future__ import annotations

import os

import pytesseract
from PIL import Image

# Un seul fil par appel : l'étape lit déjà plusieurs captures en parallèle.
os.environ.setdefault("OMP_THREAD_LIMIT", "1")


class TesseractAbsent(RuntimeError):
    """Tesseract n'est pas installé, ou TESSERACT_CMD (.env) est faux."""


def configurer(config) -> str:
    """Applique TESSERACT_CMD ; renvoie la version de Tesseract, ou lève TesseractAbsent."""
    if config.tesseract_cmd:
        pytesseract.pytesseract.tesseract_cmd = config.tesseract_cmd
    try:
        return str(pytesseract.get_tesseract_version())
    except pytesseract.TesseractNotFoundError as e:
        raise TesseractAbsent(f"Tesseract introuvable ({pytesseract.pytesseract.tesseract_cmd}) : "
                              "l'installer ou corriger TESSERACT_CMD dans .env") from e


def texte(image: Image.Image, options: str = "") -> str:
    return pytesseract.image_to_string(image, config=options)
