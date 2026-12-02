import csv
import json
import os
import tempfile


LIST_FIELDS = (
    "name",
    "url",
    "price",
    "avg_rating",
    "ratings_and_reviews",
    "memory_info",
    "display_info",
    "camera_info",
    "battery_info",
    "processor_info",
    "warranty_info",
    "is_details_fetched",
)


def _read_csv(csv_path):
    if not csv_path.exists() or csv_path.stat().st_size == 0:
        return [], []

    with csv_path.open("r", newline="", encoding="utf-8") as csv_file:
        reader = csv.DictReader(csv_file)
        if not reader.fieldnames:
            return [], []
        return list(reader), list(reader.fieldnames)


def _write_csv_atomically(csv_path, fieldnames, rows):
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            newline="",
            encoding="utf-8",
            dir=csv_path.parent,
            delete=False,
        ) as csv_file:
            temporary_path = csv_file.name
            writer = csv.DictWriter(csv_file, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(rows)
        os.replace(temporary_path, csv_path)
    finally:
        if temporary_path and os.path.exists(temporary_path):
            os.remove(temporary_path)


def _write_json_atomically(json_path, data):
    json_path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=json_path.parent,
            delete=False,
        ) as json_file:
            temporary_path = json_file.name
            json.dump(data, json_file, ensure_ascii=False, indent=2)
            json_file.write("\n")
        os.replace(temporary_path, json_path)
    finally:
        if temporary_path and os.path.exists(temporary_path):
            os.remove(temporary_path)


def read_completed_brands(json_path):
    if not json_path.exists() or json_path.stat().st_size == 0:
        return set()

    with json_path.open("r", encoding="utf-8") as json_file:
        progress = json.load(json_file)

    if not isinstance(progress, dict):
        raise ValueError(f"Invalid progress data in JSON file: {json_path}")
    completed = progress.get("completed_brands", [])
    if not isinstance(completed, list) or not all(
        isinstance(brand, str) for brand in completed
    ):
        raise ValueError(
            f"Invalid completed_brands data in progress file: {json_path}"
        )
    return set(completed)


def save_completed_brands(json_path, completed_brands):
    _write_json_atomically(
        json_path,
        {"completed_brands": sorted(completed_brands)},
    )


def _is_true(value):
    return str(value).strip().lower() in ("true", "1", "yes", "y")


def save_phone_list(products, csv_path):
    previous_rows, previous_fields = _read_csv(csv_path)
    products_by_url = {}
    for previous in previous_rows:
        product_url = previous.get("url")
        if not product_url or product_url in products_by_url:
            continue
        previous["is_details_fetched"] = _is_true(
            previous.get("is_details_fetched", False)
        )
        products_by_url[product_url] = previous

    for product in products:
        product_url = product.get("url")
        if not product_url:
            continue

        previous = products_by_url.get(product_url, {})
        merged_product = dict(previous)
        merged_product.update(product)
        merged_product["is_details_fetched"] = _is_true(
            previous.get("is_details_fetched", False)
        )
        products_by_url[product_url] = merged_product

    fieldnames = list(LIST_FIELDS)
    for field in previous_fields:
        if field not in fieldnames:
            fieldnames.append(field)
    unique_products = list(products_by_url.values())
    for product in unique_products:
        for field in product:
            if field not in fieldnames:
                fieldnames.append(field)

    _write_csv_atomically(csv_path, fieldnames, unique_products)
    print(f"Saved {len(unique_products)} unique phones to {csv_path}")


def read_phone_list(csv_path):
    products, fieldnames = _read_csv(csv_path)
    if not fieldnames:
        print(f"Phone listing CSV is missing or empty: {csv_path}")
        return []
    if "url" not in fieldnames:
        raise ValueError(f"Phone listing CSV has no 'url' column: {csv_path}")

    needs_update = "is_details_fetched" not in fieldnames
    if needs_update:
        fieldnames.append("is_details_fetched")

    for product in products:
        raw_value = product.get("is_details_fetched", "")
        fetched = _is_true(raw_value)
        expected_value = "True" if fetched else "False"
        if raw_value != expected_value:
            needs_update = True
        product["is_details_fetched"] = fetched

    if needs_update:
        _write_csv_atomically(csv_path, fieldnames, products)

    return products


def read_phone_detail_urls(csv_path):
    rows, fieldnames = _read_csv(csv_path)
    if rows and "url" not in fieldnames:
        raise ValueError(f"Phone details CSV has no 'url' column: {csv_path}")
    return {row.get("url") for row in rows if row.get("url")}


def save_phone_details(details_rows, csv_path):
    rows, fieldnames = _read_csv(csv_path)
    if rows and "url" not in fieldnames:
        raise ValueError(f"Phone details CSV has no 'url' column: {csv_path}")

    existing_urls = {row.get("url") for row in rows if row.get("url")}
    saved_count = 0

    for detail in details_rows:
        product_url = detail.get("url")
        if not product_url:
            raise ValueError("Cannot save phone details without a product URL.")
        if product_url in existing_urls:
            continue

        if not fieldnames:
            fieldnames = ["name", "url"]
        for field in detail:
            if field not in fieldnames:
                fieldnames.append(field)

        rows.append(detail)
        _write_csv_atomically(csv_path, fieldnames, rows)
        existing_urls.add(product_url)
        saved_count += 1

    print(f"Saved details for {saved_count} phones to {csv_path}")


def mark_phone_details_fetched(csv_path, product_url):
    products, fieldnames = _read_csv(csv_path)
    if not fieldnames or "url" not in fieldnames:
        raise ValueError(f"Phone listing CSV has no 'url' column: {csv_path}")
    if "is_details_fetched" not in fieldnames:
        fieldnames.append("is_details_fetched")

    matched = False
    for product in products:
        if product.get("url") == product_url:
            product["is_details_fetched"] = True
            matched = True

    if not matched:
        raise ValueError(
            f"No phone listing record found for product URL: {product_url}"
        )

    _write_csv_atomically(csv_path, fieldnames, products)

