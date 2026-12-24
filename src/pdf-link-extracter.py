from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
import time
import random
import json
import os

INPUT_FILE  = "ifad-links/ifad_publications.json"
OUTPUT_FILE = "ifad-links/ifad_pdf_links.json"


def init_driver() -> webdriver.Chrome:
    options = Options()
    options.add_argument("--headless=new")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--window-size=1920,1080")
    options.add_argument("--disable-blink-features=AutomationControlled")
    options.add_experimental_option("excludeSwitches", ["enable-automation"])
    options.add_experimental_option("useAutomationExtension", False)
    options.add_argument(
        "--user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    )
    driver = webdriver.Chrome(options=options)
    driver.execute_cdp_cmd(
        "Page.addScriptToEvaluateOnNewDocument",
        {"source": "Object.defineProperty(navigator, 'webdriver', {get: () => undefined})"}
    )
    return driver


def human_scroll(driver: webdriver.Chrome):
    total_height = driver.execute_script("return document.body.scrollHeight")
    steps = random.randint(3, 5)
    for i in range(1, steps + 1):
        driver.execute_script(f"window.scrollTo(0, {int((total_height / steps) * i)});")
        time.sleep(random.uniform(0.3, 0.7))


def is_cloudflare_blocked(driver: webdriver.Chrome) -> bool:
    return "cloudflare" in driver.page_source.lower() and len(
        driver.find_elements(By.TAG_NAME, "a")
    ) <= 3


def extract_pdf_link(publication_url: str) -> str | None:
    """Open a fresh browser, load the publication page, return the first PDF link found."""
    driver = init_driver()
    try:
        driver.get(publication_url)

        WebDriverWait(driver, 20).until(
            EC.presence_of_element_located((By.TAG_NAME, "body"))
        )
        time.sleep(random.uniform(3, 5))
        human_scroll(driver)
        time.sleep(random.uniform(1, 3))

        if is_cloudflare_blocked(driver):
            print("    ⚠ Cloudflare detected — waiting 15s...")
            time.sleep(15)
            if is_cloudflare_blocked(driver):
                print("    ✗ Still blocked. Skipping.")
                return None

        # Look for PDF links
        for link in driver.find_elements(By.TAG_NAME, "a"):
            href = link.get_attribute("href")
            if href and ".pdf" in href.lower():
                return href

        return None

    finally:
        driver.quit()


def main():
    # Load publication links
    with open(INPUT_FILE, "r", encoding="utf-8") as f:
        publication_links: list[str] = json.load(f)

    print(f"Loaded {len(publication_links)} publication links from '{INPUT_FILE}'\n")

    # Resume: keep links found in an earlier run and only visit the rest.
    # Set RETRY_MISSING=1 to try again the pages where no PDF was found.
    results: dict[str, str | None] = {}
    if os.path.exists(OUTPUT_FILE):
        with open(OUTPUT_FILE, "r", encoding="utf-8") as f:
            text = f.read().strip()
        results = json.loads(text) if text else {}
    retry_missing = os.getenv("RETRY_MISSING") == "1"
    todo = [u for u in publication_links
            if u not in results or (retry_missing and not results[u])]
    if len(todo) < len(publication_links):
        print(f"Resuming: {len(publication_links) - len(todo)} already done, {len(todo)} to go\n")

    for i, pub_url in enumerate(todo, start=1):
        print(f"[{i}/{len(todo)}] {pub_url}")
        pdf_link = extract_pdf_link(pub_url)

        if pdf_link:
            print(f"    ✔ PDF: {pdf_link}")
        else:
            print(f"    ✗ No PDF found")

        results[pub_url] = pdf_link

        # Save progress after every link (resume-safe)
        with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
            json.dump(results, f, indent=4)

        # Random delay between requests
        if i < len(todo):
            delay = random.uniform(5, 10)
            print(f"    Waiting {delay:.1f}s...\n")
            time.sleep(delay)

    # Summary
    found     = sum(1 for v in results.values() if v)
    not_found = sum(1 for v in results.values() if not v)
    print(f"\nDone. {found} PDFs found, {not_found} not found.")
    print(f"Results saved to '{OUTPUT_FILE}'")


if __name__ == "__main__":
    main()