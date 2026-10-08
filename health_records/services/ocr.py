from pathlib import Path

import cv2
import pytesseract

from health_records.models import MedicalReport
from .laboratory_service import create_laboratory_results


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
}


def extract_text_from_image(image_path):
    """
    Extract text from an image using OpenCV preprocessing
    and Tesseract OCR.
    """

    image_path = Path(image_path)

    if not image_path.exists():
        raise FileNotFoundError(
            f"Image not found: {image_path}"
        )

    if image_path.suffix.lower() not in SUPPORTED_IMAGE_EXTENSIONS:
        raise ValueError(
            "Unsupported image format. "
            "Supported formats: JPG, JPEG, PNG, BMP, TIF, TIFF."
        )

    # Read image.
    image = cv2.imread(str(image_path))

    if image is None:
        raise ValueError("Unable to read the image.")

    # Convert to grayscale.
    grayscale = cv2.cvtColor(
        image,
        cv2.COLOR_BGR2GRAY,
    )

    # Increase resolution for better OCR.
    resized = cv2.resize(
        grayscale,
        None,
        fx=2,
        fy=2,
        interpolation=cv2.INTER_CUBIC,
    )

    # Reduce noise.
    denoised = cv2.GaussianBlur(
        resized,
        (5, 5),
        0,
    )

    # Convert to binary image.
    thresholded = cv2.threshold(
        denoised,
        0,
        255,
        cv2.THRESH_BINARY + cv2.THRESH_OTSU,
    )[1]

    # Extract text with Tesseract.
    text = pytesseract.image_to_string(
        thresholded,
        config="--psm 6",
    )

    return text.strip()


def process_medical_report(report):
    """
    Process a MedicalReport using OCR,
    save the extracted text,
    and create structured laboratory results.
    """

    report.ocr_status = MedicalReport.OCRStatus.PROCESSING
    report.save(update_fields=["ocr_status"])

    try:
        file_path = report.file.path

        extracted_text = extract_text_from_image(file_path)

        report.extracted_text = extracted_text
        report.ocr_status = MedicalReport.OCRStatus.COMPLETED
        report.save(
            update_fields=[
                "extracted_text",
                "ocr_status",
                "updated_at",
            ]
        )

    except Exception:
        report.ocr_status = MedicalReport.OCRStatus.FAILED
        report.save(
            update_fields=[
                "ocr_status",
                "updated_at",
            ]
        )
        raise

    # Create structured laboratory results
    # from the extracted OCR text.
    create_laboratory_results(report)

    return extracted_text