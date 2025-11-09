import re
from typing import Optional


def clean_text(text: str) -> str:
    """Removes excessive whitespace and control characters."""
    if not text:
        return ""
    text = re.sub(r'\s+', ' ', text)  # Replace multiple whitespace with single space
    text = re.sub(r'[\n\r]+', ' ', text) # Replace newlines with space
    return text.strip()

def normalize_string(text: str) -> str:
    """Converts to lowercase and strips whitespace."""
    return clean_text(text).lower()

def extract_number(text: str) -> Optional[int]:
    """Extracts the first integer from a string."""
    if not text:
        return None
    match = re.search(r'\d+', text.replace(',', ''))
    return int(match.group(0)) if match else None

def extract_float(text: str) -> Optional[float]:
    """Extracts the first float from a string."""
    if not text:
        return None
    match = re.search(r'[\d,]+\.?\d*', text.replace(',', ''))
    return float(match.group(0).replace(',', '')) if match else None

def extract_date(text: str) -> Optional[str]:
    """Finds and standardizes a YYYY-MM-DD date."""
    # This regex can be expanded to handle more formats like DD/MM/YYYY
    match = re.search(r'(\d{4})[年\-/](\d{1,2})[月\-/](\d{1,2})[日]?', text)
    if match:
        year, month, day = match.groups()
        return f"{year}-{int(month):02d}-{int(day):02d}"
    return None