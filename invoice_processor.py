import os
import json
import hashlib
import fitz  # PyMuPDF
import pytesseract
from PIL import Image
from io import BytesIO
from openai import OpenAI
from dotenv import load_dotenv

load_dotenv()

client = OpenAI(
    base_url=os.getenv("OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1"),
    api_key=os.getenv("OPENROUTER_API_KEY"),
)

MODEL_NAME = os.getenv("OPENROUTER_MODEL", "google/gemini-2.0-flash-001")


def compute_file_hash(file_bytes: bytes) -> str:
    return hashlib.sha256(file_bytes).hexdigest()


def extract_raw_text(file_bytes: bytes, file_name: str) -> tuple[str, bool]:
    """
    Extracts raw text from PDF or image bytes.
    Returns (extracted_text, used_ocr_flag).
    """
    ext = os.path.splitext(file_name)[1].lower()

    if ext == ".pdf":
        doc = fitz.open(stream=file_bytes, filetype="pdf")
        text = "\n".join(page.get_text() for page in doc).strip()
        if len(text) > 30:
            return text, False

        # Fallback to OCR if PDF has no selectable text
        ocr_text = []
        for page in doc:
            pix = page.get_pixmap(dpi=200)
            img = Image.open(BytesIO(pix.tobytes("png")))
            ocr_text.append(pytesseract.image_to_string(img))
        return "\n".join(ocr_text).strip(), True

    elif ext in [".png", ".jpg", ".jpeg", ".tiff", ".bmp"]:
        img = Image.open(BytesIO(file_bytes))
        text = pytesseract.image_to_string(img).strip()
        return text, True

    else:
        raise ValueError(f"Unsupported file format: {ext}")


def parse_invoice_with_ai(raw_text: str) -> dict:
    """Uses OpenRouter API to convert raw invoice text into structured JSON."""
    if not raw_text or len(raw_text.strip()) < 10:
        return {}

    system_prompt = (
        "You are a financial data extraction engine. Extract invoice fields from the text below "
        "and return ONLY valid JSON with these exact keys:\n"
        "- supplier_name (string or null)\n"
        "- invoice_number (string or null)\n"
        "- invoice_date (string in YYYY-MM-DD format, or null)\n"
        "- currency (3-letter ISO code such as ZAR, USD, EUR, or null)\n"
        "- subtotal (float or null)\n"
        "- tax_amount (float or null)\n"
        "- total_amount (float or null)\n\n"
        "Rules:\n"
        "1. Do NOT guess or fabricate missing fields—return null.\n"
        "2. Remove currency symbols and commas from numeric values.\n"
        "3. Return ONLY raw JSON with no markdown formatting."
    )

    response = client.chat.completions.create(
        model=MODEL_NAME,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": f"Extract invoice fields from:\n\n{raw_text}"}
        ],
        temperature=0.0,
        response_format={"type": "json_object"}
    )

    content = response.choices[0].message.content.strip()
    return json.loads(content)
