import time
from pathlib import Path

from selenium import webdriver
from selenium.webdriver.chrome.options import Options

from utils.helpers import Helpers
from utils.phone_helpers import (
    save_phone_list,
    read_phone_list,
    read_phone_detail_urls,
    save_phone_details,
    mark_phone_details_fetched,
)
from scrapers.scrape_phone_details import scrape_phone_details
from scrapers.scrape_phone_list import scrape_phone_list


SCRAPE_MODE = "details"  # Use "details" or "list" to scrape details or list of phones.
BRAND_NUMBER = 8

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
PHONE_LIST_CSV = DATA_DIR / "phone_list.csv"
PHONE_DETAILS_CSV = DATA_DIR / "phone_details.csv"

SEARCH_URL = "https://www.flipkart.com/search?q=smartphones"


def main():
    if SCRAPE_MODE not in ("list", "details"):
        raise ValueError('SCRAPE_MODE must be either "list" or "details".')

    DATA_DIR.mkdir(exist_ok=True)

    if SCRAPE_MODE == "details":
        products = read_phone_list(PHONE_LIST_CSV)
        if not products:
            print("No phone records available for detail scraping.")
            return
        products = [
            product
            for product in products
            if not product["is_details_fetched"]
        ]
        if not products:
            print("All phone details have already been fetched.")
            return

    options = Options()
    options.add_argument("--start-maximized")
    options.add_experimental_option("excludeSwitches", ["enable-automation"])
    options.add_argument("--disable-blink-features=AutomationControlled")

    driver = webdriver.Chrome(options=options)
    try:
        if SCRAPE_MODE == "list":
            helpers = Helpers(driver)
            driver.get(SEARCH_URL)
            time.sleep(3)

            helpers.open_brand_popup()
            helpers.select_brand(BRAND_NUMBER)
            helpers.apply_filters()

            print("Filtered URL:", driver.current_url)
            products = scrape_phone_list(helpers)
            save_phone_list(products, PHONE_LIST_CSV)
        else:
            detail_urls = read_phone_detail_urls(PHONE_DETAILS_CSV)
            for index, product in enumerate(products, start=1):
                product_url = product.get("url", "").strip()
                if not product_url:
                    print(f"Skipping record {index}: missing product URL.")
                    continue

                print(
                    f"\n========== PHONE {index}/{len(products)}: "
                    f"{product.get('name', '')} =========="
                )
                try:
                    if product_url not in detail_urls:
                        specs = scrape_phone_details(driver, product_url)
                        if not specs:
                            print("No specifications scraped; leaving progress as False.")
                            continue

                        save_phone_details(
                            [{
                                "name": product.get("name", ""),
                                "url": product_url,
                                **specs,
                            }],
                            PHONE_DETAILS_CSV,
                        )
                        detail_urls.add(product_url)
                    else:
                        print(
                            "Details already exist for this URL; "
                            "updating listing progress without scraping."
                        )
                except Exception as error:
                    print(
                        f"Detail scraping or saving failed for {product_url}: "
                        f"{error}"
                    )
                    continue

                try:
                    mark_phone_details_fetched(PHONE_LIST_CSV, product_url)
                except Exception as error:
                    print(
                        f"Details are saved, but listing progress could not be "
                        f"updated for {product_url}: {error}"
                    )
    finally:
        driver.quit()


if __name__ == "__main__":
    main()
