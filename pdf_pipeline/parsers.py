import pdfplumber
from camelot.io import read_pdf  # Correct import
import io
import re
import logging
import tempfile  # <-- 1. IMPORT TEMPFILE
from abc import ABC, abstractmethod
from typing import Tuple, Dict, Any, List

from .models import ParsedDocument, BoardMeetingDetails, BulkDealRecord, BoardMeetingResolution, DataQuality
from . import utils

logger = logging.getLogger(__name__)


class BaseParser(ABC):
    """
    Abstract Base Class for all document parsers.
    Fulfills requirement for extensible architecture.
    """

    def __init__(self, pdf_content: bytes, source_url: str):
        self.pdf_content = pdf_content
        self.source_url = source_url
        self.doc = ParsedDocument(source_url=source_url, doc_type=self.get_doc_type())
        self.full_text = ""

    @abstractmethod
    def parse(self) -> ParsedDocument:
        """Main parsing method to be implemented by subclasses."""
        pass

    @abstractmethod
    def get_doc_type(self) -> str:
        """Returns the document type string for this parser."""
        pass

    def _extract_full_text(self):
        """Utility to extract full text from the PDF using pdfplumber."""
        try:
            with io.BytesIO(self.pdf_content) as f_in:
                with pdfplumber.open(f_in) as pdf:
                    self.full_text = "\n".join(page.extract_text() or "" for page in pdf.pages)
            self.doc.full_text_context = self.full_text
        except Exception as e:
            logger.warning(f"Failed to extract full text for {self.source_url}: {e}")
            self.full_text = ""  # Ensure it's a string

    def _calculate_completeness(self, data_dict: Dict, required_fields: List[str]) -> float:
        """Calculates a simple completeness score."""
        if not required_fields:
            return 1.0
        filled_count = sum(1 for field in required_fields if data_dict.get(field))
        return round(filled_count / len(required_fields), 2)


class BoardMeetingParser(BaseParser):
    """
    Parser for semi-structured Board Meeting announcements.
    Uses regex and keyword matching.
    """

    def get_doc_type(self) -> str:
        return "board_meeting"

    def parse(self) -> ParsedDocument:
        self._extract_full_text()
        text = self.full_text

        try:
            # --- Metadata Extraction ---
            # These regex patterns would be refined based on document samples
            company_name_match = re.search(r"(?P<name>[\u4e00-\u9fa5]+)\s*董事会", text)  # "XYZ Board of Directors"
            self.doc.metadata["company_name"] = company_name_match.group("name") if company_name_match else None

            announcement_date = utils.extract_date(text)
            self.doc.metadata["report_date"] = announcement_date

            # --- Details Extraction ---
            purpose_match = re.search(r"会议目的[:：\s](?P<purpose>.+?)(\n|。)", text)  # "Meeting Purpose: ..."
            purpose = purpose_match.group("purpose").strip() if purpose_match else "N/A"

            meeting_date_match = re.search(r"会议日期[:：\s](?P<date>[\d\-\s年/月日]+)", text)
            meeting_date = utils.extract_date(
                meeting_date_match.group("date")) if meeting_date_match else announcement_date

            # --- Resolution Extraction (Simplified) ---
            resolutions = []
            # Finds text like "Resolution 1: Approved ..."
            for match in re.finditer(r"决议(?P<num>[\d一二三]+)[:：\s](?P<desc>.+?)(?P<status>通过|否决|批准)", text):
                resolutions.append(
                    BoardMeetingResolution(
                        resolution_number=match.group("num"),
                        description=utils.clean_text(match.group("desc")),
                        status=match.group("status")
                    )
                )

            details = BoardMeetingDetails(
                meeting_date=meeting_date,
                purpose=purpose,
                resolutions=resolutions
            )
            self.doc.report_data = details.dict()

            # --- Data Quality ---
            score = self._calculate_completeness(details.dict(), ["meeting_date", "purpose"])
            self.doc.data_quality = DataQuality(status="success", completeness_score=score)
            if not resolutions:
                self.doc.data_quality.validation_warnings.append("No resolutions found or parsed.")

        except Exception as e:
            logger.error(f"Failed to parse BoardMeeting {self.source_url}: {e}", exc_info=True)
            self.doc.data_quality = DataQuality(status="error", error_message=str(e))

        return self.doc


class BulkDealParser(BaseParser):
    """
    Parser for tabular Bulk Deal reports.
    Uses camelot-py for table extraction.
    """

    def get_doc_type(self) -> str:
        return "bulk_deal"

    def parse(self) -> ParsedDocument:
        self._extract_full_text()
        records = []

        try:
            # --- Metadata (from text) ---
            self.doc.metadata["report_date"] = utils.extract_date(self.full_text)
            self.doc.metadata["currency"] = "CNY"  # Assumption

            # --- Table Extraction (FIXED) ---
            # Use a secure, unique temporary file for camelot
            tables = []
            with tempfile.NamedTemporaryFile(suffix=".pdf") as temp_pdf:
                temp_pdf.write(self.pdf_content)
                temp_pdf.flush()  # Ensure all content is written to disk

                # Use 'stream' for better layout handling
                # temp_pdf.name holds the unique OS-level path to the file
                tables = read_pdf(temp_pdf.name, flavor='stream', pages='all')

            if not tables:
                raise ValueError("No tables found by camelot.")

            # Assume the first large table is the correct one
            main_table = tables[0].df

            # --- Data Mapping & Cleaning ---
            # This is fragile and depends on column order.
            # A better approach would be header name matching (if consistent)
            # For now, we assume a structure like [Name, Code, Client, Type, Qty, Price, Value]

            # Skip header row(s) - often 1 or 2
            data_rows = main_table.iloc[1:]  # Simple assumption

            for _, row in data_rows.iterrows():
                if len(row) < 7:  # Skip rows that are clearly not data
                    continue

                record = BulkDealRecord(
                    security_name=utils.clean_text(row[0]),
                    security_code=utils.clean_text(row[1]),
                    client_name=utils.clean_text(row[2]),
                    transaction_type=utils.clean_text(row[3]),
                    quantity=utils.extract_number(row[4]),
                    price=utils.extract_float(row[5]),
                    value=utils.extract_float(row[6])
                )
                records.append(record.dict())

            self.doc.report_data = {"records": records}

            # --- Data Quality ---
            completeness = 0.0
            if records:
                # Avg completeness of all records
                completeness = sum(
                    self._calculate_completeness(r, ["security_name", "quantity", "price"]) for r in records
                ) / len(records)

            self.doc.data_quality = DataQuality(status="success", completeness_score=round(completeness, 2))
            if not records:
                self.doc.data_quality.validation_warnings.append("No deal records extracted from tables.")

        except Exception as e:
            logger.error(f"Failed to parse BulkDeal {self.source_url}: {e}", exc_info=True)
            self.doc.data_quality = DataQuality(status="error", error_message=str(e))

        return self.doc


class ShareholdingPatternParser(BaseParser):
    """
    Parser for hybrid Shareholding Pattern documents.
    Combines text and table parsing.
    """

    def get_doc_type(self) -> str:
        return "shareholding_pattern"

    def parse(self) -> ParsedDocument:
        self._extract_full_text()

        # This would be a complex parser combining logic from both
        # BulkDealParser (for tables of shareholders) and
        # BoardMeetingParser (for text summaries).

        logger.info(f"Parsing ShareholdingPattern (SKIPPED): {self.source_url}")

        # Placeholder implementation
        self.doc.report_data = {"summary": "Shareholding parser not fully implemented."}
        self.doc.data_quality = DataQuality(status="success", completeness_score=0.1)
        self.doc.data_quality.validation_warnings.append("Parser is a placeholder.")

        return self.doc


class GenericParser(BaseParser):
    """
    Fallback parser for 'unknown' document types.
    Fulfills requirement for default handling.
    """

    def get_doc_type(self) -> str:
        return "generic"

    def parse(self) -> ParsedDocument:
        self._extract_full_text()

        self.doc.doc_type = "generic"
        self.doc.metadata["report_date"] = utils.extract_date(self.full_text)
        self.doc.data_quality = DataQuality(
            status="success",
            completeness_score=0.1,
            validation_warnings=["Document type was 'generic', only full text was extracted."]
        )
        return self.doc


# --- Parser Factory ---

PARSER_MAP = {
    "board_meeting": BoardMeetingParser,
    "bulk_deal": BulkDealParser,
    "shareholding_pattern": ShareholdingPatternParser,
    "generic": GenericParser,
}


def get_parser(doc_type: str, pdf_content: bytes, url: str) -> BaseParser:
    """Factory function to get the correct parser instance."""
    ParserClass = PARSER_MAP.get(doc_type, GenericParser)
    return ParserClass(pdf_content, url)