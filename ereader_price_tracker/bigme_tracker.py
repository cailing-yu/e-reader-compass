import csv
import sys
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from html.parser import HTMLParser
from pathlib import Path
from time import sleep
from urllib.error import HTTPError, URLError
from urllib.request import urlopen

BASE_URL = "https://store.bigme.vip/products/"
PRODUCTS = [
    ("Bigme B751C S", "b751c",
     "bigme-b751c-s-upgraded-7inch-color-ereder-with-android-14-os"),
    ("Bigme B6 Color 64GB", "bigme b6",
     "bigme-b6-ai-color-ereader-with-android-14os"),
    ("Bigme B6 Pro", "b6 pro",
     "bigme-b6-pro-6premium-color-ebook-reader-with-up-to-75fps"),
]

OUTPUT = Path(__file__).resolve().with_name("price_history.csv")
FIELDS = ["sku", "model", "price", "currency", "source", "collected_at_utc"]


class ProductMetadata(HTMLParser):
    def __init__(self):
        super().__init__()
        self.values = {}

    def handle_starttag(self, tag, attrs):
        if tag != "meta":
            return
        fields = dict(attrs)
        key = fields.get("property") or fields.get("name")
        value = (fields.get("content") or "").strip()
        if key and value:
            self.values.setdefault(key, set()).add(value)


def fetch_quote(url, expected_title):
    with urlopen(url, timeout=20) as response:
        html = response.read().decode(
            response.headers.get_content_charset() or "utf-8",
            errors="replace",
        )
        source_url = response.geturl()

    metadata = ProductMetadata()
    metadata.feed(html)
    values = metadata.values

    titles = values.get("og:title", set())
    if len(titles) != 1 or expected_title not in next(iter(titles)).casefold():
        raise ValueError("Could not verify the product title.")

    quotes = set()
    for prefix in ("product:price", "og:price"):
        amounts = values.get(f"{prefix}:amount", set())
        currencies = values.get(f"{prefix}:currency", set())
        if len(amounts) == 1 and len(currencies) == 1:
            quotes.add((Decimal(next(iter(amounts))), next(iter(currencies))))

    if len(quotes) != 1:
        raise ValueError("Could not verify a single price and currency.")

    price, currency = quotes.pop()
    if currency != "USD" or not price.is_finite() or price <= 0:
        raise ValueError("Expected a positive USD price.")
    return price, currency, source_url


def append_quote(model, price, currency, source_url):
    write_header = not OUTPUT.exists() or OUTPUT.stat().st_size == 0
    timestamp = datetime.now(timezone.utc).isoformat(timespec="seconds")
    with OUTPUT.open("a", encoding="utf-8", newline="") as file:
        writer = csv.writer(file)
        if write_header:
            writer.writerow(FIELDS)
        writer.writerow(["", model, f"{price:.2f}", currency, source_url, timestamp])


def main():
    if OUTPUT.exists() and OUTPUT.stat().st_size:
        with OUTPUT.open(encoding="utf-8", newline="") as file:
            if next(csv.reader(file), None) != FIELDS:
                raise SystemExit("Stopped: price_history.csv has a different header.")

    saved = 0
    for index, (model, expected_title, slug) in enumerate(PRODUCTS):
        if index:
            sleep(3)

        try:
            price, currency, source_url = fetch_quote(BASE_URL + slug, expected_title)
        except HTTPError as error:
            if error.code == 429:
                retry_after = error.headers.get("Retry-After")
                detail = f" Retry-After: {retry_after}." if retry_after else ""
                print(f"Stopped at {model}: HTTP 429.{detail}", file=sys.stderr)
                break
            print(f"Skipped {model}: HTTP {error.code}.", file=sys.stderr)
            continue
        except (URLError, TimeoutError, ValueError, InvalidOperation) as error:
            print(f"Skipped {model}: {error}", file=sys.stderr)
            continue

        append_quote(model, price, currency, source_url)
        saved += 1
        print(f"Saved {model}: {currency} {price:.2f}", flush=True)

    print(f"Saved {saved}/{len(PRODUCTS)} records to {OUTPUT.name}")
    return 0 if saved == len(PRODUCTS) else 1


if __name__ == "__main__":
    sys.exit(main())
