from __future__ import annotations

from typing import List, Tuple, Optional, Set
from urllib.parse import urljoin
from pathlib import Path
import time
import json

from bs4 import BeautifulSoup
from playwright.sync_api import sync_playwright

# Ruta del JSON de salida en la raíz del proyecto
ROOT_DIR = Path(__file__).resolve().parent
OUTPUT_JSON_PATH = ROOT_DIR / "specialties_urls.json"


def _get_rendered_html(url: str, timeout_ms: int = 45000) -> str:
    """
    Abre la URL en un navegador Chromium (headless) usando Playwright
    y devuelve el HTML ya renderizado (con el JavaScript ejecutado).
    """
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page()
        page.goto(url, wait_until="networkidle", timeout=timeout_ms)
        html = page.content()
        browser.close()
    return html


def extract_city_specialty_links(
    base_url: str,
    limit: Optional[int] = None,
) -> Tuple[List[str], int, float]:
    """
    Descarga la página de especialidades (renderizada con JS) y devuelve:

    - una lista de URLs completas ciudad+especialidad (respetando el límite si se indica),
    - el número total de URLs encontradas,
    - el tiempo total de ejecución en segundos.
    """
    start = time.perf_counter()

    html = _get_rendered_html(base_url)
    soup = BeautifulSoup(html, "html.parser")

    all_urls: List[str] = []
    seen: Set[str] = set()

    # En la página las ciudades están en enlaces con class="places-link"
    for a in soup.select("a.places-link"):
        href = a.get("href")
        if not href:
            continue

        href = href.strip()

        # Queremos cosas tipo "/bogota/acupuntura/"
        # Evitamos URLs muy genéricas tipo "/acupuntura/"
        parts = href.strip("/").split("/")
        if len(parts) < 2:
            continue

        full_url = urljoin(base_url, href)
        if full_url in seen:
            continue

        seen.add(full_url)
        all_urls.append(full_url)

    total_found = len(all_urls)

    if limit is not None and limit > 0:
        sliced_urls = all_urls[:limit]
    else:
        sliced_urls = all_urls

    elapsed = time.perf_counter() - start
    return sliced_urls, total_found, elapsed


def save_urls_to_json(urls: List[str], output_path: Path = OUTPUT_JSON_PATH) -> None:
    """
    Guarda la lista de URLs en un archivo JSON (array simple de strings).
    """
    output_path.write_text(
        json.dumps(urls, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
