# app/scraper.py
from __future__ import annotations

from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from typing import List, Dict, Any
from urllib.parse import urljoin, urlparse

import httpx
from bs4 import BeautifulSoup, Tag
from playwright.sync_api import sync_playwright


# ------------------------------
# Interaction Tracking
# ------------------------------
@dataclass
class InteractionData:
    clicks: List[str]
    scrolls: int
    pages: List[str]


# ------------------------------
# URL Validation
# ------------------------------
def is_http_url(url: str) -> bool:
    try:
        parsed = urlparse(url)
        return parsed.scheme in ("http", "https")
    except Exception:
        return False


# ------------------------------
# STATIC SCRAPING (IGNORES NON-FATAL ERRORS)
# ------------------------------
def fetch_static_html(url: str, nonfatal_errors: List[str]) -> str:
    try:
        resp = httpx.get(
            url,
            timeout=20,
            follow_redirects=True,
            headers={
                "User-Agent": (
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:120.0) "
                    "Gecko/20100101 Firefox/120.0"
                ),
                "Accept": (
                    "text/html,application/xhtml+xml,application/xml;"
                    "q=0.9,*/*;q=0.8"
                ),
                "Accept-Language": "en-US,en;q=0.9",
                "Referer": "https://www.google.com/"
            },
        )
        resp.raise_for_status()
        return resp.text

    except Exception as e:
        # NON-FATAL: We let JS fallback handle it silently
        nonfatal_errors.append(str(e))
        return ""


# ------------------------------
# META EXTRACTION
# ------------------------------
def extract_meta(soup: BeautifulSoup, url: str) -> Dict[str, Any]:
    title = soup.title.string.strip() if soup.title and soup.title.string else ""
    desc_meta = soup.find("meta", attrs={"name": "description"})
    desc = desc_meta["content"].strip() if desc_meta and desc_meta.get("content") else ""

    language = "en"
    html_tag = soup.find("html")
    if html_tag and html_tag.get("lang"):
        language = html_tag["lang"].split("-")[0]

    canonical = None
    link_tag = soup.find("link", rel="canonical")
    if link_tag and link_tag.get("href"):
        canonical = urljoin(url, link_tag["href"])

    return {
        "title": title,
        "description": desc,
        "language": language,
        "canonical": canonical,
    }


# ------------------------------
# STATIC -> JS FALLBACK CHECK
# ------------------------------
def is_static_html_insufficient(soup: BeautifulSoup) -> bool:
    body = soup.body
    if not body:
        return True
    text = body.get_text(" ", strip=True)
    if len(text) < 500:
        return True
    if not soup.find("main") and not soup.find_all("section"):
        return True
    return False


# ------------------------------
# JS RENDERING WITH SANDBOX + HIDDEN NON-FATAL ERRORS
# ------------------------------
def run_js_render(url: str, fatal_errors: List[str], interactions: InteractionData) -> str:
    html = ""
    orig_domain = urlparse(url).netloc

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)

            context = browser.new_context()

            # BLOCK EXTERNAL NAVIGATION SILENTLY
            def allow_or_block(route, request):
                req_domain = urlparse(request.url).netloc
                if req_domain != orig_domain:
                    return route.abort()  # no logging = hidden non-fatal
                return route.continue_()

            context.route("**/*", allow_or_block)

            page = context.new_page()
            page.goto(url, wait_until="networkidle", timeout=30000)
            interactions.pages.append(page.url)

            # Close popups
            for selector in [
                "button[aria-label*='cookie']",
                "button:has-text('Accept')",
                "button:has-text('I agree')",
                "button:has-text('Close')",
            ]:
                try:
                    btn = page.query_selector(selector)
                    if btn:
                        btn.click()
                        interactions.clicks.append(selector)
                except:
                    pass

            # Load More buttons
            for sel in [
                "text=Load more",
                "text=Show more",
                "button:has-text('More')",
            ]:
                try:
                    btn = page.query_selector(sel)
                    if btn:
                        btn.click()
                        interactions.clicks.append(sel)
                        page.wait_for_timeout(1200)
                except:
                    continue

            # Tab clicks
            try:
                tabs = page.query_selector_all("[role='tab']")
                for i, tab in enumerate(tabs[:3]):
                    try:
                        tab.click()
                        interactions.clicks.append(f"tab-{i}")
                        page.wait_for_timeout(800)
                    except:
                        continue
            except:
                pass

            # Scroll
            for _ in range(3):
                page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
                interactions.scrolls += 1
                page.wait_for_timeout(1200)

            # Pagination
            for _ in range(2):
                next_link = page.query_selector("a[rel='next']")
                if not next_link:
                    next_link = page.query_selector("a:has-text('Next')")
                if not next_link:
                    break

                href = next_link.get_attribute("href")
                if not href:
                    break

                next_url = urljoin(page.url, href)
                if urlparse(next_url).netloc != orig_domain:
                    # silently block
                    break

                page.goto(next_url, wait_until="networkidle", timeout=30000)
                interactions.pages.append(page.url)

            html = page.content()

            context.close()
            browser.close()

    except Exception as e:
        # FATAL ERROR: JS failed completely
        fatal_errors.append(str(e))

    return html


# ------------------------------
# SAFE TABLE PARSING
# ------------------------------
def first_words(text: str, n: int = 7) -> str:
    return " ".join(text.split()[:n])


def derive_section_type(tag: Tag) -> str:
    tname = tag.name.lower()
    classes = " ".join(tag.get("class", [])).lower()
    id_ = (tag.get("id") or "").lower()

    if tname == "header":
        return "hero"
    if tname == "nav":
        return "nav"
    if tname == "footer":
        return "footer"
    if "faq" in classes or "faq" in id_:
        return "faq"
    if "pricing" in classes or "pricing" in id_:
        return "pricing"
    if "grid" in classes:
        return "grid"
    if tname in ("ul", "ol"):
        return "list"
    return "section"


def extract_section_content(tag: Tag, base_url: str) -> Dict[str, Any]:
    headings = [
        h.get_text(" ", strip=True)
        for h in tag.find_all(["h1", "h2", "h3"])
        if h.get_text(" ", strip=True)
    ]

    full_text = tag.get_text(" ", strip=True)

    links = [
        {"text": a.get_text(" ", strip=True), "href": urljoin(base_url, a["href"])}
        for a in tag.find_all("a", href=True)
    ]

    images = [
        {"src": urljoin(base_url, img["src"]), "alt": img.get("alt", "")}
        for img in tag.find_all("img", src=True)
    ]

    lists = []
    for lst in tag.find_all(["ul", "ol"]):
        items = [
            li.get_text(" ", strip=True)
            for li in lst.find_all("li")
            if li.get_text(" ", strip=True)
        ]
        if items:
            lists.append(items)

    # ----------- SAFE TABLE EXTRACTION ----------
    tables = []
    for tb in tag.find_all("table"):
        first_row = tb.find("tr", recursive=False)

        headers = []
        if first_row:
            for th in first_row.find_all(["th", "td"]):
                headers.append(th.get_text(" ", strip=True))

        rows = []
        all_rows = tb.find_all("tr")
        if len(all_rows) > 1:
            for tr in all_rows[1:]:
                row = [
                    cell.get_text(" ", strip=True)
                    for cell in tr.find_all(["td", "th"])
                ]
                rows.append(row)

        tables.append({"headers": headers, "rows": rows})

    return {
        "headings": headings,
        "text": full_text,
        "links": links,
        "images": images,
        "lists": lists,
        "tables": tables,
    }


# ------------------------------
# SECTION GROUPING
# ------------------------------
def group_into_sections(soup: BeautifulSoup, base_url: str) -> List[Dict[str, Any]]:
    sections = []
    candidates = []

    for sel in ["header", "nav", "main", "section", "footer"]:
        candidates.extend(soup.find_all(sel))

    if not candidates and soup.body:
        candidates.append(soup.body)

    for idx, tag in enumerate(candidates):
        if not isinstance(tag, Tag):
            continue

        content = extract_section_content(tag, base_url)
        if not content["text"] and not content["headings"]:
            continue

        label = content["headings"][0] if content["headings"] else first_words(content["text"])

        section_type = derive_section_type(tag)
        raw_html = str(tag)
        truncated = len(raw_html) > 2000

        if truncated:
            raw_html = raw_html[:2000]

        sections.append({
            "id": f"{section_type}-{idx}",
            "type": section_type,
            "label": label,
            "sourceUrl": base_url,
            "content": content,
            "rawHtml": raw_html,
            "truncated": truncated,
        })

    return sections


# ------------------------------
# MAIN SCRAPER (ONLY SHOW FATAL ERRORS)
# ------------------------------
def scrape_url(url: str) -> Dict[str, Any]:
    fatal_errors: List[str] = []
    nonfatal_errors: List[str] = []

    interactions = InteractionData(clicks=[], scrolls=0, pages=[url])

    if not is_http_url(url):
        return {
            "url": url,
            "scrapedAt": datetime.now(timezone.utc).isoformat(),
            "meta": {},
            "sections": [],
            "interactions": asdict(interactions),
            "errors": [{"message": "Invalid URL scheme"}],
        }

    # STATIC SCRAPE
    static_html = fetch_static_html(url, nonfatal_errors)
    soup = BeautifulSoup(static_html or "", "lxml")

    use_js = is_static_html_insufficient(soup)

    # JS FALLBACK
    if use_js:
        js_html = run_js_render(url, fatal_errors, interactions)
        if js_html:
            soup = BeautifulSoup(js_html, "lxml")

    meta = extract_meta(soup, url)
    sections = group_into_sections(soup, url)

    # FATAL ERROR = NO SECTIONS EXTRACTED
    errors_out = []
    if not sections:
        errors_out = [{"message": e} for e in fatal_errors]

    return {
        "url": url,
        "scrapedAt": datetime.now(timezone.utc).isoformat(),
        "meta": meta,
        "sections": sections,
        "interactions": asdict(interactions),
        "errors": errors_out,
    }
