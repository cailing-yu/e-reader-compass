import argparse
import csv
import json
import re
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path
from urllib.request import Request, urlopen


def products(data):
    if isinstance(data, list):
        for item in data:
            yield from products(item)
    elif isinstance(data, dict):
        types = data.get("@type", [])
        if types == "Product" or (isinstance(types, list) and "Product" in types):
            yield data
        yield from products(data.get("@graph", []))
        yield from products(data.get("hasVariant", []))


def extract_price(html, sku):
    blocks = re.findall(
        r'''<script\b[^>]*\btype\s*=\s*["']application/ld\+json["'][^>]*>(.*?)</script>''',
        html,
        flags=re.IGNORECASE | re.DOTALL,
    )
    matches = []
    for block in blocks:
        try:
            data = json.loads(block)
        except json.JSONDecodeError:
            continue
        matches.extend(product for product in products(data) if str(product.get("sku")) == sku)

    if len(matches) != 1:
        raise ValueError(f"Expected one Product with SKU {sku}. Found {len(matches)}.")

    product = matches[0]
    offer = product.get("offers")
    if not isinstance(offer, dict) or offer.get("@type") != "Offer":
        raise ValueError("Expected one explicit Offer.")
    if offer.get("priceCurrency") != "USD":
        raise ValueError("Expected a USD price.")
    try:
        price = Decimal(str(offer.get("price")))
    except InvalidOperation as exc:
        raise ValueError("The Offer has no valid price.") from exc
    if not price.is_finite() or price <= 0:
        raise ValueError("Expected a positive, finite price.")

    return product.get("name", sku), price


def main():
    parser = argparse.ArgumentParser()
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--html", type=Path)
    source.add_argument("--url")
    parser.add_argument("--sku", required=True)
    args = parser.parse_args()

    try:
        if args.html:
            html = args.html.read_text(encoding="utf-8")
            source_name = args.html.name
            output = Path("price_history_test.csv")
        else:
            request = Request(args.url, headers={"User-Agent": "EReaderCompass/0.1"})
            with urlopen(request, timeout=15) as response:
                html = response.read().decode(
                    response.headers.get_content_charset() or "utf-8",
                    errors="replace",
                )
                source_name = response.geturl()
            output = Path("price_history.csv")

        model, price = extract_price(html, args.sku)
    except (OSError, ValueError) as exc:
        parser.exit(1, f"Price not recorded: {exc}\n")

    write_header = not output.exists() or output.stat().st_size == 0
    with output.open("a", encoding="utf-8", newline="") as file:
        writer = csv.writer(file)
        if write_header:
            writer.writerow(["sku", "model", "price", "currency", "source", "collected_at_utc"])
        timestamp = datetime.now(timezone.utc).isoformat(timespec="seconds")
        writer.writerow([args.sku, model, price, "USD", source_name, timestamp])

    print(f"Saved {model}: ${price} → {output}")


if __name__ == "__main__":
    main()
