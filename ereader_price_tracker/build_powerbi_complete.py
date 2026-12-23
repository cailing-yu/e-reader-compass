from decimal import Decimal

import build_powerbi_all as report

readmoo_usd = Decimal("4988") / Decimal("7.8")

report.REFERENCE_QUOTES.update({
    "pocketbook-verse-pro-azure-16gb": (
        "156.65",
        "https://www.lambda-tek.com/shop/?catid=1573&condition=&itemsperpage=50&makemfr=&orderby=stock&region=US&searchString=&show=",
        "LambdaTek US-region catalog; PB634-A-WW Azure; pre-tax USD listing",
    ),
    "ireader-a6-8gb": (
        "145.00",
        "https://www.e-ink-info.com/xiaomi-ireader-a6",
        "Historical reference; May 2019 China launch price CNY 998; "
        "approximate USD conversion as reported by source",
    ),
    "readmoo-mooink-pro-2-103-128gb": (
        f"{readmoo_usd:.2f}",
        "https://www.wilsoncomm.com.hk/category/computing/e-reader/mooink-pro-2-10-3",
        "Hong Kong retail reference; HKD 4988 / 7.8; estimated USD equivalent",
    ),
    "hisense-a9-128gb": (
        "274.99",
        "https://www.ebay.com/itm/860225650028",
        "US eBay asking price; pre-owned; 4GB RAM / 128GB storage",
    ),
})

if __name__ == "__main__":
    report.main()
