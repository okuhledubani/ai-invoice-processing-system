from datetime import datetime

from db_manager import check_duplicate


def validate_invoice(extracted: dict, raw_text: str, used_ocr: bool) -> tuple[str, list[str]]:
    """
    Validates extracted invoice data and checks for duplicates.
    Returns (status, list_of_exception_reasons).
    """
    exceptions = []

    # 1. Low-quality OCR / unreadable text check
    if not raw_text or len(raw_text.strip()) < 25:
        exceptions.append("Low-Quality Extraction: Very little readable text detected.")

    # 2. Required fields completeness check
    required_fields = ["supplier_name", "invoice_number", "invoice_date", "total_amount"]
    for field in required_fields:
        val = extracted.get(field)
        if val is None or str(val).strip() == "":
            exceptions.append(f"Missing Required Field: '{field}' could not be extracted.")

    # 3. Date format & future-date validation
    inv_date_str = extracted.get("invoice_date")
    if inv_date_str:
        try:
            parsed_date = datetime.strptime(str(inv_date_str).strip(), "%Y-%m-%d")
            if parsed_date > datetime.now():
                exceptions.append(f"Invalid Date: Invoice date ({inv_date_str}) is in the future.")
        except ValueError:
            exceptions.append(f"Invalid Date Format: '{inv_date_str}' is not YYYY-MM-DD.")

    # 4. Financial math check: subtotal + tax_amount == total_amount
    subtotal = extracted.get("subtotal")
    tax = extracted.get("tax_amount")
    total = extracted.get("total_amount")

    if subtotal is not None and tax is not None and total is not None:
        try:
            expected_total = float(subtotal) + float(tax)
            if abs(expected_total - float(total)) > 0.02:
                exceptions.append(
                    f"Calculation Mismatch: Subtotal ({subtotal}) + Tax ({tax}) = {expected_total:.2f}, but Total is {float(total):.2f}."
                )
        except (ValueError, TypeError):
            exceptions.append("Invalid Numeric Values: Could not verify subtotal, tax, and total math.")
    elif total is not None:
        try:
            if float(total) <= 0:
                exceptions.append(f"Invalid Total Amount: Total ({total}) must be greater than zero.")
        except (ValueError, TypeError):
            exceptions.append("Invalid Numeric Value: Could not verify the total amount.")

    # 5. Duplicate check against SQLite
    dup_flags = check_duplicate(
        supplier_name=extracted.get("supplier_name"),
        invoice_number=extracted.get("invoice_number"),
        total_amount=total,
        invoice_date=inv_date_str
    )
    exceptions.extend(dup_flags)

    # 6. Routing decision
    status = "Needs Review" if exceptions else "Approved"
    return status, exceptions
