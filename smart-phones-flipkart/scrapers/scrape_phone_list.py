
from bs4 import BeautifulSoup


def scrape_phone_list(helpers):

    all_products = []
    seen_urls = set()
    page_number = 1

    # while True:
    while page_number <= 1:  # Limit to 1 pages for testing; remove this line for full scraping   

        print(f"\n========== PAGE {page_number} ==========")

        # Scroll and extract current page HTML
        html = helpers.scroll_current_page()

        soup = BeautifulSoup(html, "html.parser")

        all_phones_divs = soup.find_all(
            "div",
            class_="lvJbLV col-12-12"
        )

        print("Total containers:", len(all_phones_divs))

        new_products = 0

        for phone in all_phones_divs:

            # Extract product name
            name_tag = phone.find("div", class_="RG5Slk")

            # Skip containers without a product name
            if not name_tag:
                continue

            phone_name = name_tag.get_text(strip=True)

            # Extract product URL
            link_tag = phone.find("a", class_="k7wcnx")

            if not link_tag or not link_tag.get("href"):
                continue

            product_url = helpers.get_full_url(link_tag.get("href"))

            # Extract price
            price_tag = phone.select_one("div.hZ3P6w.DeU9vF")
            price = price_tag.get_text(strip=True) if price_tag else None

            # Extract average rating
            avg_rating_tag = phone.find("div", class_="MKiFS6")
            avg_rating = avg_rating_tag.get_text(strip=True) if avg_rating_tag else None

            # Extract number of ratings and reviews
            ratings_and_reviews_tag = phone.find("span", class_="PvbNMB")
            ratings_and_reviews = ratings_and_reviews_tag.get_text(strip=True) if ratings_and_reviews_tag else None


            # Extract memory/storage and display info from the features list
            feature_tags = phone.find_all("li", class_="DTBslk")
            features = [
                tag.get_text(strip=True)
                for tag in feature_tags
            ]

            memory_info = next(
                (f for f in features if "RAM" in f and "ROM" in f),
                None
            )

            display_info = next(
                (f for f in features if "inch" in f.lower() and "display" in f.lower()),
                None
            )

            camera_info = next(
                (f for f in features if "camera" in f.lower()),
                None
            )

            battery_info = next(
                (f for f in features if "mAh" in f),
                None
            )

            processor_info = next(
                (f for f in features if "processor" in f.lower()),
                None
            )

            warranty_info = next(
                (f for f in features if "warranty" in f.lower()),
                None
            )
            
            if product_url in seen_urls:
                continue

            seen_urls.add(product_url)
            new_products += 1

            all_products.append({
            "name": phone_name,
            "url": product_url,
            "price": price,
            "avg_rating": avg_rating,
            "ratings_and_reviews": ratings_and_reviews,

            "memory_info": memory_info,
            "display_info": display_info,
            "camera_info": camera_info,
            "battery_info": battery_info,
            "processor_info": processor_info,
            "warranty_info": warranty_info,
            "is_details_fetched": False
        })

            print(
                f"{len(all_products)}. {phone_name} | "
                f"{price} | {avg_rating}"
            )

        print("New products on this page:", new_products)

        # Stop if no new products
        if new_products == 0:
            print("No new products found. Stopping.")
            break

        # Go to next page
        if not helpers.click_next_page():
            break

        page_number += 1

    print("\n========== LIST SCRAPING COMPLETED ==========")
    print("Total pages visited:", page_number)
    print("Total unique products:", len(all_products))

    return all_products
