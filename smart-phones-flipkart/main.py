import signal
import time
from pathlib import Path
from threading import Event

from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.common.exceptions import WebDriverException
from urllib3.exceptions import MaxRetryError

from utils.helpers import Helpers
from utils.phone_helpers import (
    save_phone_list,
    read_phone_list,
    read_phone_detail_urls,
    save_phone_details,
    mark_phone_details_fetched,
    read_completed_brands,
    save_completed_brands,
)
from scrapers.scrape_phone_details import scrape_phone_details
from scrapers.scrape_phone_list import scrape_phone_list


SCRAPE_MODE = "details"  # Use "details" or "list" to scrape details or list of phones.

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
PHONE_LIST_CSV = DATA_DIR / "phone_list.csv"
PHONE_DETAILS_CSV = DATA_DIR / "phone_details.csv"
BRAND_PROGRESS_JSON = DATA_DIR / "brand_progress.json"

SEARCH_URL = "https://www.flipkart.com/search?q=smartphones"
STOP_REQUESTED = Event()


def _request_stop(_signum, _frame):
    if not STOP_REQUESTED.is_set():
        STOP_REQUESTED.set()
        item = "brand" if SCRAPE_MODE == "list" else "phone"
        print(
            f"\nStop requested. I will finish scraping the current {item}, "
            "save its results, and then stop."
        )


def create_driver():
    options = Options()
    options.add_argument("--start-maximized")
    options.add_experimental_option("excludeSwitches", ["enable-automation"])
    options.add_argument("--disable-blink-features=AutomationControlled")
    return webdriver.Chrome(options=options)


def scrape_all_brand_lists(driver, helpers):
    driver.get(SEARCH_URL)
    time.sleep(3)
    helpers.open_brand_popup()
    brand_names = helpers.get_brand_names()
    if not brand_names:
        raise RuntimeError("No brands were found in the brand filter.")

    completed_brands = read_completed_brands(BRAND_PROGRESS_JSON)
    popup_is_open = True

    for brand_name in brand_names:
        if brand_name in completed_brands:
            print(f"Skipping completed brand: {brand_name}")
            continue
        if STOP_REQUESTED.is_set():
            break

        while True:
            try:
                if not popup_is_open:
                    driver.get(SEARCH_URL)
                    time.sleep(3)
                    helpers.open_brand_popup()
                    popup_is_open = True

                current_brand_names = helpers.get_brand_names()
                if brand_name not in current_brand_names:
                    raise RuntimeError(
                        f"Brand '{brand_name}' is no longer available in the filter."
                    )

                brand_number = current_brand_names.index(brand_name) + 1
                print(
                    f"\n========== BRAND {brand_number}/"
                    f"{len(current_brand_names)}: {brand_name} =========="
                )
                helpers.select_brand(brand_number)
                helpers.apply_filters()

                print("Filtered URL:", driver.current_url)
                products = scrape_phone_list(helpers)
                save_phone_list(products, PHONE_LIST_CSV)

                completed_brands.add(brand_name)
                save_completed_brands(BRAND_PROGRESS_JSON, completed_brands)
                popup_is_open = False
                print(f"Completed brand: {brand_name}")
                break
            except (WebDriverException, MaxRetryError) as error:
                if not STOP_REQUESTED.is_set():
                    raise

                print(
                    f"WebDriver disconnected while finishing {brand_name}: "
                    f"{error}. Restarting the browser and retrying this brand."
                )
                try:
                    driver.quit()
                except (WebDriverException, MaxRetryError) as quit_error:
                    print(f"Previous browser session was already disconnected: {quit_error}")
                driver = create_driver()
                helpers = Helpers(driver)
                popup_is_open = False

        if STOP_REQUESTED.is_set():
            break

    if STOP_REQUESTED.is_set():
        print("Stopped after the current brand. Rerun to continue with remaining brands.")
    elif all(name in completed_brands for name in brand_names):
        print("All brands have been scraped.")
    return driver


def scrape_one_phone_details(driver, product, detail_urls):
    product_url = product.get("url", "").strip()
    if not product_url:
        return driver

    while True:
        try:
            if product_url not in detail_urls:
                specs = scrape_phone_details(driver, product_url)
                if not specs:
                    print("No specifications scraped; leaving progress as False.")
                    return driver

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
            break
        except (WebDriverException, MaxRetryError) as error:
            if not STOP_REQUESTED.is_set():
                print(f"Detail scraping failed for {product_url}: {error}")
                return driver

            print(
                f"WebDriver disconnected while finishing {product.get('name', '')}: "
                f"{error}. Restarting the browser and retrying this phone."
            )
            try:
                driver.quit()
            except (WebDriverException, MaxRetryError) as quit_error:
                print(f"Previous browser session was already disconnected: {quit_error}")
            driver = create_driver()
        except Exception as error:
            print(f"Detail scraping or saving failed for {product_url}: {error}")
            return driver

    try:
        mark_phone_details_fetched(PHONE_LIST_CSV, product_url)
    except Exception as error:
        print(
            f"Details are saved, but listing progress could not be "
            f"updated for {product_url}: {error}"
        )
        return driver

    print(f"Marked details as fetched for {product_url}")
    return driver


def main():
    if SCRAPE_MODE not in ("list", "details"):
        raise ValueError('SCRAPE_MODE must be either "list" or "details".')

    DATA_DIR.mkdir(exist_ok=True)

    signal.signal(signal.SIGINT, _request_stop)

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

    driver = create_driver()
    try:
        if SCRAPE_MODE == "list":
            helpers = Helpers(driver)
            driver = scrape_all_brand_lists(driver, helpers)
        else:
            detail_urls = read_phone_detail_urls(PHONE_DETAILS_CSV)
            for index, product in enumerate(products, start=1):
                if STOP_REQUESTED.is_set():
                    break

                product_url = product.get("url", "").strip()
                if not product_url:
                    print(f"Skipping record {index}: missing product URL.")
                    continue

                print(
                    f"\n========== PHONE {index}/{len(products)}: "
                    f"{product.get('name', '')} =========="
                )
                driver = scrape_one_phone_details(
                    driver,
                    product,
                    detail_urls,
                )
                if STOP_REQUESTED.is_set():
                    break

            if STOP_REQUESTED.is_set():
                print("Stopped after the current phone. Rerun to continue with remaining phones.")
            else:
                print("Phone detail scraping completed.")
    finally:
        driver.quit()


if __name__ == "__main__":
    main()
