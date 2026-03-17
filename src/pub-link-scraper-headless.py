from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
import time
import random
import json

BASE_URL = (
    "https://www.ifad.org/en/v/48663846"
    "?filter_category_49204753=48866099"
    "&page_number_ea78ffff-bf75-09e8-e799-48d5bf09d696={page}"
)
TOTAL_PAGES = 3
OUTPUT_FILE = "ifad-links/ifad_publications.json"

SELECTORS = [
    "a[href*='/publications/']",
    "a[href*='/publication/']",
    "a[href*='publications']",
    ".publication a",
    "article a",
    ".card a",
    ".list-item a",
    "h2 a",
    "h3 a",
]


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
    # Hide webdriver property from JS (Cloudflare checks this)
    driver.execute_cdp_cmd(
        "Page.addScriptToEvaluateOnNewDocument",
        {"source": "Object.defineProperty(navigator, 'webdriver', {get: () => undefined})"}
    )
    return driver


def human_scroll(driver: webdriver.Chrome):
    """Scroll down gradually to simulate a human reading the page."""
    total_height = driver.execute_script("return document.body.scrollHeight")
    steps = random.randint(4, 7)
    for i in range(1, steps + 1):
        scroll_to = int((total_height / steps) * i)
        driver.execute_script(f"window.scrollTo(0, {scroll_to});")
        time.sleep(random.uniform(0.3, 0.8))


def wait_for_content(driver: webdriver.Chrome, timeout: int = 20):
    """Wait for body, then scroll, then wait a bit more for lazy-loaded content."""
    WebDriverWait(driver, timeout).until(
        EC.presence_of_element_located((By.TAG_NAME, "body"))
    )
    time.sleep(random.uniform(3, 5))
    human_scroll(driver)
    time.sleep(random.uniform(2, 4))


def is_cloudflare_blocked(driver: webdriver.Chrome) -> bool:
    return "cloudflare" in driver.page_source.lower() and len(
        driver.find_elements(By.TAG_NAME, "a")
    ) <= 3


def scrape_page(driver: webdriver.Chrome, page: int) -> set[str]:
    url = BASE_URL.format(page=page)
    print(f"  Loading: {url}")
    driver.get(url)
    wait_for_content(driver)

    if is_cloudflare_blocked(driver):
        print("  ⚠ Cloudflare challenge detected — waiting 15s for it to clear...")
        time.sleep(15)
        if is_cloudflare_blocked(driver):
            print("  ✗ Still blocked. Skipping this page.")
            return set()

    found_links: set[str] = set()
    for selector in SELECTORS:
        for el in driver.find_elements(By.CSS_SELECTOR, selector):
            href = el.get_attribute("href")
            if href and href.startswith("http"):
                found_links.add(href)

    return found_links


def main():
    all_publications: set[str] = set()

    for page in range(1, TOTAL_PAGES + 1):
        print(f"\nScraping page {page}/{TOTAL_PAGES}...")
        driver = init_driver()
        try:
            page_links = scrape_page(driver, page)
            all_publications.update(page_links)
            print(f"  Found {len(page_links)} links | Total unique: {len(all_publications)}")
        finally:
            driver.quit()
            print(f"  Browser closed.")

        if page < TOTAL_PAGES:
            delay = random.uniform(5, 10)
            print(f"  Waiting {delay:.1f}s before opening next browser...")
            time.sleep(delay)

    publication_list = sorted(all_publications)

    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        json.dump(publication_list, f, indent=4)

    print(f"\nDone. Saved {len(publication_list)} unique links to '{OUTPUT_FILE}'")


if __name__ == "__main__":
    main()