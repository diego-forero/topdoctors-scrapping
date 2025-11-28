from __future__ import annotations

from typing import List, Tuple, Set, Dict, Any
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
) -> Tuple[List[str], int, float]:
    """
    Descarga la página de especialidades (renderizada con JS) y devuelve:

    - una lista de URLs completas ciudad+especialidad,
    - el número total de URLs encontradas,
    - el tiempo total de ejecución en segundos.

    OJO: aquí NO se maneja ningún estado ni límite de procesamiento;
    eso se controla desde run_scraper.py usando el JSON de estado.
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
    elapsed = time.perf_counter() - start
    return all_urls, total_found, elapsed


def load_specialty_entries(
    output_path: Path = OUTPUT_JSON_PATH,
) -> List[Dict[str, Any]]:
    """
    Carga el archivo specialties_urls.json y lo normaliza a una lista de
    objetos con al menos:
      { "url": "...", "status": "pending" | "done" | ... }

    Si el JSON antiguo era un array de strings, se migra automáticamente.
    Si el archivo no existe, devuelve lista vacía.
    """
    if not output_path.exists():
        return []

    raw = output_path.read_text(encoding="utf-8")
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        # Si el archivo está corrupto, devolvemos lista vacía para no romper
        return []

    entries: List[Dict[str, Any]] = []

    # Formato antiguo: ["url1", "url2", ...]
    if isinstance(data, list) and data and isinstance(data[0], str):
        for url in data:
            entries.append({"url": url, "status": "pending"})
        return entries

    # Formato nuevo: [{ "url": "...", "status": "..." }, ...]
    if isinstance(data, list):
        for item in data:
            if not isinstance(item, dict):
                continue
            url = item.get("url")
            if not url:
                continue
            status = item.get("status") or "pending"
            cleaned = dict(item)
            cleaned["url"] = url
            cleaned["status"] = status
            entries.append(cleaned)

    return entries


def save_urls_to_json(
    entries: List[Dict[str, Any]],
    output_path: Path = OUTPUT_JSON_PATH,
) -> None:
    """
    Guarda la lista de entradas (con estado) en specialties_urls.json,
    por ejemplo:
      [
        { "url": ".../bogota/dermatologia/", "status": "pending" },
        { "url": ".../medellin/cardiologia/", "status": "done" }
      ]
    """
    output_path.write_text(
        json.dumps(entries, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
