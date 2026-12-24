-- The dashboard export has display names rather than device IDs.
-- Match its display key first, then use device_id to check price provenance.
CREATE VIEW dashboard_provenance AS
SELECT d.brand, d.model, d.price, s.device_id,
       p.device_id AS quote_id, p.price AS source_price, p.method, p.source_url
FROM dashboard AS d
LEFT JOIN device_specs AS s ON s.brand = d.brand AND s.model = d.model
LEFT JOIN price_sources AS p ON p.device_id = s.device_id;

CREATE VIEW validation_issues AS
SELECT 'Blank device ID in device_specs' AS issue,
       coalesce(brand || ' / ' || model, '(unnamed device)') AS record
FROM device_specs WHERE device_id IS NULL
UNION ALL
SELECT 'Blank device ID in price_sources', coalesce(source_url, '(unknown source)')
FROM price_sources WHERE device_id IS NULL
UNION ALL
SELECT 'Non-unique device ID in device_specs', device_id
FROM device_specs WHERE device_id IS NOT NULL GROUP BY device_id HAVING count(*) > 1
UNION ALL
SELECT 'Non-unique device ID in price_sources', device_id
FROM price_sources WHERE device_id IS NOT NULL GROUP BY device_id HAVING count(*) > 1
UNION ALL
SELECT 'Invalid or non-unique display key in device_specs',
       coalesce(brand || ' / ' || model, '(incomplete display key)')
FROM device_specs GROUP BY brand, model
HAVING brand IS NULL OR model IS NULL OR count(*) > 1
UNION ALL
SELECT 'Invalid or non-unique display key in dashboard',
       coalesce(brand || ' / ' || model, '(incomplete display key)')
FROM dashboard GROUP BY brand, model
HAVING brand IS NULL OR model IS NULL OR count(*) > 1
UNION ALL
SELECT 'Dashboard row without matching specs', coalesce(brand || ' / ' || model, '(unnamed device)')
FROM dashboard_provenance WHERE device_id IS NULL
UNION ALL
SELECT 'Specs missing from dashboard', s.device_id
FROM device_specs AS s
WHERE s.device_id IS NOT NULL AND NOT EXISTS (
    SELECT 1 FROM dashboard AS d WHERE d.brand = s.brand AND d.model = s.model
)
UNION ALL
SELECT 'Price source without matching specs', p.device_id
FROM price_sources AS p
WHERE p.device_id IS NOT NULL AND NOT EXISTS (
    SELECT 1 FROM device_specs AS s WHERE s.device_id = p.device_id
)
UNION ALL
SELECT 'Priced dashboard row without provenance', device_id
FROM dashboard_provenance
WHERE price IS NOT NULL AND device_id IS NOT NULL
  AND (quote_id IS NULL OR source_url IS NULL OR method IS NULL OR method = 'missing')
UNION ALL
SELECT 'Invalid dashboard price', coalesce(device_id, brand || ' / ' || model, '(unnamed device)')
FROM dashboard_provenance
WHERE price IS NOT NULL AND (
    price GLOB '*[^0-9.]*' OR price GLOB '*.*.*' OR CAST(price AS REAL) <= 0
)
UNION ALL
SELECT 'Invalid source price', coalesce(device_id, '(unknown device)')
FROM price_sources
WHERE price IS NOT NULL AND (
    price GLOB '*[^0-9.]*' OR price GLOB '*.*.*' OR CAST(price AS REAL) <= 0
)
UNION ALL
SELECT 'Dashboard price differs from source', device_id
FROM dashboard_provenance
WHERE quote_id IS NOT NULL AND CAST(price AS REAL) IS NOT CAST(source_price AS REAL);

-- Diagnostic output. A retained price is valid historical data.
CREATE VIEW retained_dashboard_prices AS
SELECT device_id, brand, model, price
FROM dashboard_provenance
WHERE method = 'historical_retained' AND price IS NOT NULL;
