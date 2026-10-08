import logging
from pathlib import Path

import cv2
import pytesseract
from PIL import Image

from health_records.models import MedicalReport
from .laboratory_service import create_laboratory_results

logger = logging.getLogger(__name__)

# Tesseract OCR executable on Windows.
pytesseract.pytesseract.tesseract_cmd = (
    r"C:\Program Files\Tesseract-OCR\tesseract.exe"
)

SUPPORTED_IMAGE_EXTENSIONS = {
    ".jpg",
    ".jpeg",
    ".png",
    ".bmp",
    ".tif",
    ".tiff",
    ".webp",
}


def extract_text_from_cv2_image(cv_img):
    """
    Perform grayscale, 2x cubic resize, Gaussian blur, Otsu binarization
    and PSM 6 OCR on an OpenCV image buffer.
    """
    grayscale = cv2.cvtColor(cv_img, cv2.COLOR_BGR2GRAY)
    resized = cv2.resize(
        grayscale,
        None,
        fx=2,
        fy=2,
        interpolation=cv2.INTER_CUBIC,
    )
    denoised = cv2.GaussianBlur(resized, (5, 5), 0)
    thresholded = cv2.threshold(
        denoised,
        0,
        255,
        cv2.THRESH_BINARY + cv2.THRESH_OTSU,
    )[1]
    text = pytesseract.image_to_string(thresholded, config="--psm 6")
    return text.strip()


def extract_text_from_image(image_path):
    """
    Extract text from an image using OpenCV preprocessing and Tesseract OCR.
    """
    image_path = Path(image_path)
    if not image_path.exists():
        raise FileNotFoundError(f"Image not found: {image_path}")

    ext = image_path.suffix.lower()
    if ext not in SUPPORTED_IMAGE_EXTENSIONS:
        raise ValueError(
            f"Unsupported image format '{ext}'. Supported formats: JPG, JPEG, PNG, BMP, TIF, TIFF, WEBP."
        )

    image = cv2.imread(str(image_path))
    if image is None:
        # Fallback to PIL in case OpenCV codec fails
        try:
            pil_img = Image.open(image_path).convert("RGB")
            text = pytesseract.image_to_string(pil_img, config="--psm 6")
            return text.strip()
        except Exception as e:
            raise ValueError(f"Unable to read image file: {e}")

    return extract_text_from_cv2_image(image)


def extract_text_from_pdf(pdf_path):
    """
    Attempt to convert PDF pages to images using pdf2image and perform OCR.
    Gracefully handles missing poppler binaries.
    """
    try:
        from pdf2image import convert_from_path
        import numpy as np

        pages = convert_from_path(str(pdf_path), first_page=1, last_page=3)
        extracted_pages = []
        for page in pages:
            open_cv_image = np.array(page.convert("RGB"))
            # Convert RGB to BGR for OpenCV
            open_cv_image = open_cv_image[:, :, ::-1].copy()
            page_text = extract_text_from_cv2_image(open_cv_image)
            if page_text:
                extracted_pages.append(page_text)
        return "\n\n--- PAGE BREAK ---\n\n".join(extracted_pages).strip()
    except Exception as exc:
        logger.warning("PDF conversion failed: %s", exc)
        raise ValueError(
            "PDF OCR requires Poppler utilities on the host system. "
            "Please upload report as an image (PNG, JPG, WEBP, TIFF)."
        ) from exc


def process_medical_report(report):
    """
    Process a MedicalReport using OCR, save extracted text,
    and create structured laboratory results safely without silent failure.
    """
    report.ocr_status = MedicalReport.OCRStatus.PROCESSING
    report.save(update_fields=["ocr_status"])

    try:
        file_path = Path(report.file.path)
        ext = file_path.suffix.lower()

        if ext == ".pdf":
            extracted_text = extract_text_from_pdf(file_path)
        elif ext in SUPPORTED_IMAGE_EXTENSIONS:
            extracted_text = extract_text_from_image(file_path)
        else:
            raise ValueError(f"Unsupported file type: {ext}")

        report.extracted_text = extracted_text
        report.ocr_status = MedicalReport.OCRStatus.COMPLETED
        report.save(update_fields=["extracted_text", "ocr_status", "updated_at"])

        # Populate structured laboratory results
        create_laboratory_results(report)
        return extracted_text

    except Exception as exc:
        logger.error("OCR processing failed for report #%s: %s", report.id, exc)
        report.ocr_status = MedicalReport.OCRStatus.FAILED
        report.save(update_fields=["ocr_status", "updated_at"])
        # Return empty rather than crashing request view
        return ""