# Document Downloader

A Python-based toolset for scraping publication links, extracting PDF URLs, and downloading documents automatically. This project uses `uv` for dependency management and Selenium for web automation.

## Features

- **Publication Scraper**: Scrapes publication links from target websites using Selenium (with headless support).
- **PDF Link Extractor**: Navigates through publication pages to find direct PDF download links.
- **File Downloader**: Efficiently downloads documents from extracted URLs.
- **Cloudflare Bypass**: Includes mechanisms like human-like scrolling and wait times to handle protected pages.

## Installation

This project uses [uv](https://github.com/astral-sh/uv) for fast Python package management.

1.  **Initialize the environment:**
    ```bash
    uv venv
    ```

2.  **Activate the virtual environment:**
    - **Windows:**
      ```bash
      .venv\Scripts\activate
      ```
    - **macOS/Linux:**
      ```bash
      source .venv/bin/activate
      ```

3.  **Install dependencies:**
    ```bash
    uv add -r requirements.txt
    ```

## Usage

The project follows a three-step pipeline:

### 1. Scrape Publication Links
Scrape the initial list of publication links from the website.
```bash
uv run python src/pub-link-scraper-headless.py
```
*Outputs to: `ifad-links/ifad_publications.json`*

### 2. Extract PDF Links
Process the scraped publication links to find direct PDF URLs.
```bash
uv run python src/pdf-link-extracter.py
```
*Outputs to: `ifad-links/ifad_pdf_links.json`*

### 3. Download Files
Download the PDFs to the local machine.
```bash
uv run python src/file_downloader.py
```
*Files saved in: `pdf-files/`*

## Project Structure

- `src/`: Source code for scrapers and downloaders.
- `ifad-links/`: JSON files containing scraped and processed links.
- `pdf-files/`: Default directory for downloaded documents.
- `pyproject.toml` / `uv.lock`: Dependency management files.
