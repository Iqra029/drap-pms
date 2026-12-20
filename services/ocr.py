"""Label reader: EasyOCR reads the image, Levenshtein matches known products."""
import re

from Levenshtein import ratio

_reader = None


def read_text(image_bytes):
    """Return the text lines found in an image."""
    global _reader
    import cv2
    import easyocr
    import numpy as np

    image = cv2.imdecode(np.frombuffer(image_bytes, np.uint8), cv2.IMREAD_GRAYSCALE)
    if image is None:
        raise ValueError("That file is not a readable image.")
    if _reader is None:  # first call downloads the model, then it is reused
        _reader = easyocr.Reader(["en"], gpu=False)
    return _reader.readtext(image, detail=0)


BATCH = re.compile(r"(?:batch|lot|b\.)\s*(?:no|number|#)?\s*[.:#\-]*\s*([A-Z0-9][A-Z0-9\-/]{2,})", re.I)
REG = re.compile(r"\breg(?:istration|d)?\b\.?\s*(?:no|number|#)?\s*[.:#\-]*\s*([0-9]{3,8})", re.I)


def extract_fields(lines, products, threshold=0.75):
    """products: list of Product rows already in the registry."""
    text = "\n".join(lines)
    found = {"batch_no": "", "registration_no": "", "product_name": "",
             "general_name": "", "company_name": "", "dosage_form": ""}

    batch = next((m for m in BATCH.findall(text) if any(c.isdigit() for c in m)), None)
    if batch:
        found["batch_no"] = batch.upper()
    reg = REG.search(text)
    if reg:
        found["registration_no"] = reg.group(1)

    best, best_score = None, 0.0
    for p in products:
        if p.registration_no == found["registration_no"]:
            best, best_score = p, 1.0
            break
        for line in lines:
            score = ratio(line.lower().strip(), p.product_name.lower())
            if score > best_score:
                best, best_score = p, score
    if best and best_score >= threshold:
        found.update(product_name=best.product_name, general_name=best.general_name,
                     company_name=best.manufacturer.name, dosage_form=best.dosage_form,
                     registration_no=found["registration_no"] or best.registration_no)
    return found
