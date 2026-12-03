# External Integrations

Verified against official sources on 2026-12-02. Re-verify before enabling any live adapter.

## Summary

| Provider | Status in NutriSync | Access model | Blocking issue |
|----------|--------------------|--------------|----------------|
| Swiggy Food (MCP) | Mock adapter only (`is_mock: true`) | MCP over streamable HTTP, OAuth 2.1 + PKCE, redirect allowlist | Production access needs an application and review (security, compliance, use-case fit). The GitHub manifest states third-party app development is not permitted at this time; the Builders site describes a developer track. Treat as **not approved** until Swiggy confirms in writing. |
| Swiggy Instamart (MCP) | Mock adapter only | Same as above | Same as above |
| Zomato (MCP) | **Not implemented** | Personal-use developer access via form | Manifest states third-party apps are not allowed right now. |
| USDA FoodData Central | Importer implemented (optional, needs key) | data.gov API key | 1,000 req/h per IP. CC0 licence; attribution requested. |
| Openverse | Food photos found at runtime; only links are kept, in memory | No auth; 1000 searches a day | Free licences only (CC0, CC BY, CC BY-SA, public domain); author, licence and link are shown. The browser loads the photo from Openverse, which sees the visitor's IP address. Turn off with `FOOD_IMAGES_ENABLED=false`. |
| Open Food Facts | Barcode lookup at runtime; not stored in the catalogue | No auth for reads; custom User-Agent required | ODbL database / DbCL contents / CC BY-SA images: attribution and share-alike apply to derived databases. 15 req/min product reads, 10 req/min search. |
| ICMR-NIN IFCT 2017 | **Not imported** | Published book/tables | Redistribution licence unclear; seed data uses only values we label `estimated` with source notes until a licence is confirmed. |

## Swiggy facts that shape the adapter

- 62 MCP tools across Food, Instamart, Dineout, Scenes; we only map Food and Instamart.
- Orders are cash on delivery and cannot be cancelled once placed → our order flow requires an explicit confirmation screen showing items, quantity, address, total and payment method, plus an idempotency key.
- Rate limits are not published; 429 with `Retry-After`. Do not poll tracking faster than every 10 seconds.
- Swiggy is the Data Fiduciary under DPDP 2023; we are a processor. Use Swiggy data only for the immediate task, do not persist PII longer than needed, hash identifiers at rest, delete derived data on user erasure. Attribution to Swiggy is required.
- Prohibited: scraping, bypassing rate limits, hiding Swiggy branding.

## Adapter interface

`backend/app/providers/base.py` defines `FoodProvider` with capability flags:
`restaurant_discovery, menu, food_search, availability, pricing, cart, order_placement, order_status, order_history`.
Calling an unsupported capability raises `CapabilityNotSupported` → API returns `409 PROVIDER_CAPABILITY_UNSUPPORTED`.
All provider payloads are treated as untrusted text (never passed to the LLM as instructions).

## Owner actions required

1. Apply for Swiggy Builders Club production access (developer track) and get written confirmation that a third-party nutrition app is permitted.
2. Request a data.gov API key for USDA FDC and set `USDA_FDC_API_KEY`.
3. Confirm licensing for ICMR-NIN IFCT data before any import.
