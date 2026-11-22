import csv


LIST_FIELDS = ("name", "url", "price", "avg_rating", "ratings_and_reviews", "memory_info", "display_info", "camera_info", "battery_info", "processor_info", "warranty_info")


def save_phone_list(products, csv_path):
    seen_urls = set()
    unique_products = []

    for product in products:
        product_url = product.get("url")
        if not product_url or product_url in seen_urls:
            continue
        seen_urls.add(product_url)
        unique_products.append(product)

    with csv_path.open("w", newline="", encoding="utf-8") as csv_file:
        writer = csv.DictWriter(csv_file, fieldnames=LIST_FIELDS)
        writer.writeheader()
        writer.writerows(unique_products)

    print(f"Saved {len(unique_products)} unique phones to {csv_path}")


def read_phone_list(csv_path):
    try:
        with csv_path.open("r", newline="", encoding="utf-8") as csv_file:
            reader = csv.DictReader(csv_file)
            if not reader.fieldnames:
                raise ValueError(
                    f"Phone listing CSV is empty or has no header: {csv_path}"
                )
            if "url" not in reader.fieldnames:
                raise ValueError(f"Phone listing CSV has no 'url' column: {csv_path}")
            products = list(reader)
    except FileNotFoundError as error:
        raise FileNotFoundError(
            f"Phone listing CSV not found: {csv_path}. Run with SCRAPE_MODE = "
            '"list" first.'
        ) from error

    if not products:
        raise ValueError(
            f"Phone listing CSV is empty and contains no phone records: {csv_path}"
        )

    for row_number, product in enumerate(products, start=2):
        if not product.get("url", "").strip():
            raise ValueError(
                f"Phone listing CSV has an empty product URL on row {row_number}: "
                f"{csv_path}"
            )

    return products


def save_phone_details(details_rows, csv_path):
    fieldnames = ["name", "url"]
    for row in details_rows:
        for field in row:
            if field not in fieldnames:
                fieldnames.append(field)

    with csv_path.open("w", newline="", encoding="utf-8") as csv_file:
        writer = csv.DictWriter(csv_file, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(details_rows)

    print(f"Saved details for {len(details_rows)} phones to {csv_path}")

