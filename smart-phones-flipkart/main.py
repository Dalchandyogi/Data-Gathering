import csv
import time
from pathlib import Path

from selenium import webdriver
from selenium.webdriver.chrome.options import Options

from utils.helpers import Helpers
from utils.phone_helpers import save_phone_list, read_phone_list, save_phone_details
from scrapers.scrape_phone_details import scrape_phone_details
from scrapers.scrape_phone_list import scrape_phone_list


SCRAPE_MODE = "list"  # Use "details" or "list" to scrape details or list of phones.
BRAND_NUMBER = 2

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
PHONE_LIST_CSV = DATA_DIR / "phone_list.csv"
PHONE_DETAILS_CSV = DATA_DIR / "phone_details.csv"

SEARCH_URL = "https://www.flipkart.com/search?q=smartphones"
LIST_FIELDS = ("name", "url", "price", "avg_rating", "ratings_and_reviews", "memory_info", "display_info", "camera_info", "battery_info", "processor_info", "warranty_info")



def main():
    if SCRAPE_MODE not in ("list", "details"):
        raise ValueError('SCRAPE_MODE must be either "list" or "details".')

    DATA_DIR.mkdir(exist_ok=True)

    if SCRAPE_MODE == "details":
        products = read_phone_list(PHONE_LIST_CSV)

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
            details_rows = []
            for index, product in enumerate(products, start=1):
                print(
                    f"\n========== PHONE {index}/{len(products)}: "
                    f"{product.get('name', '')} =========="
                )
                specs = scrape_phone_details(driver, product["url"])
                if specs:
                    details_rows.append({
                        "name": product.get("name", ""),
                        "url": product["url"],
                        **specs,
                    })

            save_phone_details(details_rows, PHONE_DETAILS_CSV)
    finally:
        driver.quit()


if __name__ == "__main__":
    main()
