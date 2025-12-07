# app/main.py
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.templating import Jinja2Templates
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from .scraper import scrape_url

app = FastAPI(title="Universal Scraper MVP")

templates = Jinja2Templates(directory="app/templates")


class ScrapeRequest(BaseModel):
    url: str


@app.get("/healthz")
def healthz():
    return {"status": "ok"}


@app.post("/scrape")
def scrape_endpoint(payload: ScrapeRequest):
    """
    Body:
    {
      "url": "https://example.com"
    }
    """
    result = scrape_url(payload.url)
    return JSONResponse({"result": result})


@app.get("/")
def index(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})
