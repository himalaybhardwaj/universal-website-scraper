# Design Notes

## Static vs JS Fallback
- The scraper always begins with static HTML fetching using `httpx` + `BeautifulSoup`.
- A heuristic determines whether the static content is insufficient:
  - `<body>` text length < 500 characters, OR
  - No `<main>` and no `<section>` elements present.
- If the heuristic triggers, the system falls back to Playwright JS rendering.
- The final parsed DOM is whichever is richer: static by default, JS-rendered when needed.

## Wait Strategy for JS
- Playwright navigation uses:
  - `wait_until="networkidle"`
  - 30-second timeout
- After each click or scroll action, we add small waits (`page.wait_for_timeout(...)`) to allow dynamic content to load.
- A few generic selectors are attempted to close cookie banners or modal overlays.

## Click & Scroll Strategy
- **Click Flows**
  - Attempt clicking “Load more”, “Show more”, and similar buttons.
  - Attempt clicking the first few `[role="tab"]` elements.
- **Infinite Scroll**
  - Perform 3 scroll-to-bottom operations with pauses.
- **Pagination**
  - Follow `a[rel='next']` or `a:has-text('Next')` links.
  - Limit to a total depth of 3 pages.
- **Stop Conditions**
  - Maximum 3 scrolls.
  - Maximum 3 pages visited (including initial page).
  - Playwright navigation timeout of 30 seconds.

## Section Grouping & Labels
- Semantic landmarks (`header`, `nav`, `main`, `section`, `footer`) are extracted as sections.
- If none exist, fall back to wrapping `<body>`.
- Section `type` is inferred from:
  - tag name,
  - class names,
  - id patterns (e.g., `faq`, `pricing`, `grid`, `hero`).
- Labels:
  - Prefer the first heading (h1–h3).
  - If no heading exists, use the first 5–7 words of text content.

## Noise Filtering & Truncation
- Noise filtered:
  - JS: attempt closing cookie banners, modals, popups.
  - Static HTML: skip components whose class names include keywords like `cookie`, `modal`, `popup`, `newsletter`, `subscribe`.
- HTML truncation:
  - `rawHtml` is truncated at 2000 characters for safety and readability.
  - `truncated = true` when raw HTML exceeds this limit.
