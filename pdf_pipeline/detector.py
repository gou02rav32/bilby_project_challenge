import pdfplumber
import io
import logging
from typing import Optional

logger = logging.getLogger(__name__)


class DocumentTypeDetector:
    """
    Detects document type based on keywords found in the first page.
    This is a heuristic-based approach as required.
    """

    # Chinese keywords for detection [cite: 17, 56]
    # These would be refined by analyzing sample documents
    DETECTION_KEYWORDS = {
        "board_meeting": ["董事会", "决议公告", "会议"],  # "Board of Directors", "Resolution Announcement", "Meeting"
        "bulk_deal": ["大宗交易", "股份", "成交"],  # "Bulk Transaction", "Shares", "Transaction"
        "shareholding_pattern": ["股权结构", "持股", "股东"]  # "Shareholding Structure", "Holdings", "Shareholder"
    }

    def detect(self, pdf_content: bytes) -> str:
        """
        Reads the first page of a PDF and matches keywords to determine type.
        """
        try:
            with io.BytesIO(pdf_content) as f_in:
                with pdfplumber.open(f_in) as pdf:
                    if not pdf.pages:
                        logger.warning("PDF has no pages, cannot detect type.")
                        return "unknown"

                    first_page_text = pdf.pages[0].extract_text()
                    if not first_page_text:
                        logger.warning("PDF first page has no extractable text.")
                        return "unknown"

                    # Normalize text for matching
                    text_lower = first_page_text.replace(" ", "").lower()

                    for doc_type, keywords in self.DETECTION_KEYWORDS.items():
                        for keyword in keywords:
                            if keyword in text_lower:
                                logger.info(f"Detected doc_type: {doc_type} (found keyword: '{keyword}')")
                                return doc_type

                    logger.info("No specific keywords found. Defaulting to 'generic'.")
                    return "generic"  # Fulfills requirement to default [cite: 77]

        except Exception as e:
            logger.error(f"Failed to read PDF content for type detection: {e}", exc_info=True)
            return "error"