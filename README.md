# PDF Parsing Pipeline and Search Architecture

This project implements a robust PDF parsing pipeline for heterogeneous financial documents and provides the system architecture for a natural language search system, as specified in the hiring task.

The pipeline can download, classify, and parse various financial reports (Bulk Deals, Board Meetings, Shareholding Patterns) from URLs, handling multi-language content (Chinese) and varied document structures.

## 1. Project Structure

. ├── architecture/ │ ├── search_architecture.md # Written explanation of the RAG architecture │ └── search_architecture.png # Diagram of the RAG architecture ├── pdf_pipeline/ │ ├── init.py # Package initializer │ ├── detector.py # Logic for classifying document types (e.g., 'bulk_deal', 'board_meeting') │ ├── downloader.py # Asynchronous PDF downloader │ ├── models.py # Pydantic data schemas for validation (input/output) │ ├── parsers.py # Abstract parser base and concrete implementations (e.g., BulkDealParser) │ ├── pipeline.py # Main orchestration logic for the parsing flow │ └── utils.py # Shared helper functions (e.g., logging setup, cleaning text) ├── sample_output/ │ └── parsed_results.json # Example of the final structured output ├── tests/ │ ├── init.py │ └── test_parsers.py # Unit tests for core parsing and detection logic ├── .gitignore # Specifies files to ignore in Git ├── Dockerfile # Configuration for containerized deployment ├── parse_pdfs.py # Main CLI entry point to run the pipeline └── requirements.txt # List of Python dependencies

## 2. Setup and Installation

1.  **Clone the repository (or create the files locally).**

2.  **Create a virtual environment:**
    ```bash
    python3 -m venv venv
    source venv/bin/activate
    ```

3.  **Install dependencies:**
    The `camelot-py` library requires `ghostscript`. You may need to install it on your system first.
    * **macOS (using Homebrew):** `brew install ghostscript`
    * **Linux (using apt):** `sudo apt-get install ghostscript`

    Then, install the Python requirements:
    ```bash
    pip install -r requirements.txt
    ```

## 3. Usage (CLI)

The main script `parse_pdfs.py` provides a command-line interface as required[cite: 171].

To run the pipeline, provide the path to your `documents.csv` file and specify an output JSON file:

```bash
python parse_pdfs.py --urls documents.csv --output parsed_results.json


### `Dockerfile`
(This file fulfills deliverable 2. [cite: 272])

```dockerfile
# Use a base image with Python 3.9+
FROM python:3.9-slim

# Install system dependencies required by camelot-py
RUN apt-get update && apt-get install -y \
    ghostscript \
    && rm -rf /var/lib/apt/lists/*

# Set the working directory
WORKDIR /app

# Copy the requirements file and install dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy the entire project
COPY . .

# Set the default command to run the pipeline
# The user will need to mount their CSV and output directory
CMD [ "python", "parse_pdfs.py", "--urls", "/app/data/documents.csv", "--output", "/app/data/parsed_results.json" ]