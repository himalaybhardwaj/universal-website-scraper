# Universal Website Scraper (MVP)

This project is a full-stack scraping system that:

- Scrapes arbitrary websites (static + JavaScript-rendered).
- Performs a basic click & scroll flow (Load More, tabs, pagination).
- Returns section-aware JSON following the required schema.
- Provides a minimal frontend JSON viewer for inspecting results.

---

## 🚀 Tech Stack

**Backend**
- Python 3.10+
- FastAPI
- Uvicorn

**Static Scraping**
- `httpx`
- `BeautifulSoup4`
- `lxml`

**JS Rendering**
- Playwright (Chromium)

**Frontend**
- Jinja2 template
- Vanilla JavaScript

---

## ▶️ How to Run the Project

Make sure you have Python 3.10+ installed.

1. Give execute permissions:

```bash
chmod +x run.sh
./run.sh 
### Test URLs used
 1. https://news.ycombinator.com/ - Static + pagination; good for Stage 2 & 4. 
 2. https://vercel.com/ - JS-rendered marketing site; good for Stage 3. 
 3. https://en.wikipedia.org/wiki/Artificial_intelligence - Pure static; good for Stage 2.