import argparse
import asyncio
import json
import logging
from pathlib import Path
from pdf_pipeline.pipeline import DocumentPipeline

from datetime import datetime

class DateTimeEncoder(json.JSONEncoder):
    def default(self, obj):
        if isinstance(obj, datetime):
            return obj.isoformat()
        return super().default(obj)


# --- Setup Logging ---
# Fulfills requirement for comprehensive logging [cite: 181, 265]
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("pipeline.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

def main(url_file: str, output_file: str):
    """
    Main entry point for the PDF parsing CLI.
    """
    logger.info(f"Starting PDF parsing pipeline...")
    logger.info(f"Loading URLs from: {url_file}")
    logger.info(f"Output will be saved to: {output_file}")

    url_path = Path(url_file)
    output_path = Path(output_file)

    if not url_path.exists():
        logger.error(f"Input file not found: {url_file}")
        return

    output_path.parent.mkdir(parents=True, exist_ok=True)

    pipeline = DocumentPipeline()

    try:
        results = asyncio.run(pipeline.run(url_path))
    except Exception as e:
        logger.critical(f"Pipeline failed with critical error: {e}", exc_info=True)
        return

    final_output = []
    success_count = 0
    error_count = 0

    # Convert ParsedDocument objects to dictionaries
    for result in results:
        doc_dict = result.dict(exclude_none=True)  # Convert to dict
        final_output.append(doc_dict)
        if doc_dict['data_quality']['status'] == "success":
            success_count += 1
        else:
            error_count += 1

    # Write the list of dictionaries to JSON
    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump(final_output, f, cls=DateTimeEncoder, ensure_ascii=False, indent=4)

    logger.info("--- Pipeline Execution Summary ---")
    logger.info(f"Total documents processed: {len(results)}")
    logger.info(f"Successfully parsed: {success_count}")
    logger.info(f"Failed/Error: {error_count}")
    logger.info(f"Results saved to {output_path}")
    logger.info("Pipeline finished.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="PDF Parsing Pipeline for financial documents."
    )
    parser.add_argument(
        "--urls",
        type=str,
        required=True,
        help="Path to the input CSV file containing document URLs (e.g., documents.csv)"
    )
    parser.add_argument(
        "--output",
        type=str,
        required=True,
        help="Path to the output JSON file (e.g., parsed_results.json)"
    )

    args = parser.parse_args()
    main(args.urls, args.output)