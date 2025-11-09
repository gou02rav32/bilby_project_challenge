import csv
import asyncio
import logging
import httpx  # <-- 1. IMPORT httpx HERE
from pathlib import Path
from typing import List
from tqdm.asyncio import tqdm
import io

from .models import ParsedDocument, DataQuality
from .downloader import download_pdf
from .detector import DocumentTypeDetector
from .parsers import get_parser

logger = logging.getLogger(__name__)


class DocumentPipeline:
    """
    Orchestrates the entire PDF processing workflow:
    Load URLs -> Download -> Detect Type -> Parse -> Validate
    """

    def __init__(self):
        self.detector = DocumentTypeDetector()

    def _load_urls(self, csv_filepath: Path) -> List[str]:
        """
        Loads URLs from the provided CSV file.
        Handles the case of multi-URL-in-one-cell.
        """
        urls = []
        try:
            with open(csv_filepath, 'r', encoding='utf-8') as f:
                reader = csv.DictReader(f)
                for row in reader:
                    url_cell = row.get("document_urls")
                    if not url_cell:
                        continue

                    cleaned_cell = url_cell.strip('[]"')

                    # Split if it's a list, then add
                    urls.extend([u.strip() for u in cleaned_cell.split(',')])

        except Exception as e:
            logger.critical(f"Failed to read URL CSV file: {e}")
            return []

        logger.info(f"Loaded {len(urls)} URLs to process.")
        return list(set(urls))  # De-duplicate

    async def process_single_url(self, client: httpx.AsyncClient,
                                 url: str) -> ParsedDocument:  # <-- 2. ADD 'client' ARG
        """
        Runs the full download-detect-parse-validate workflow for one URL.
        """
        try:
            # 1. Download
            pdf_content = await download_pdf(client, url)  # <-- 3. PASS 'client'
            if not pdf_content:
                raise IOError("PDF download failed (check network logs).")

            # 2. Detect Type
            doc_type = self.detector.detect(pdf_content)
            if doc_type == "error":
                raise ValueError("Failed to read PDF content for type detection.")

            parser = get_parser(doc_type, pdf_content, url)
            parsed_doc = parser.parse()

            return parsed_doc

        except Exception as e:
            # Handle network, parsing, or any other error gracefully
            logger.error(f"Failed to process {url}: {e}")
            return ParsedDocument(
                source_url=url,
                doc_type="error",
                data_quality=DataQuality(status="error", error_message=str(e))
            )

    async def run(self, csv_filepath: Path) -> List[ParsedDocument]:
        """
        Asynchronously runs the full pipeline on all URLs from the CSV.
        """
        urls = self._load_urls(csv_filepath)
        if not urls:
            return []

        results = []

        async with httpx.AsyncClient(timeout=20.0, follow_redirects=True) as client:

            # Create a list of async tasks
            tasks = [self.process_single_url(client, url) for url in urls]

            # Run tasks concurrently with a progress bar
            logger.info(f"Processing {len(tasks)} documents concurrently...")
            for task in tqdm.as_completed(tasks, total=len(tasks)):
                results.append(await task)

        # The client is now safely closed
        return results