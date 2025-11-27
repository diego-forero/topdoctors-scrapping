from __future__ import annotations

from typing import List, Dict, Any
from urllib.parse import urljoin, urlparse
from pathlib import Path
import json
import csv
import re

from bs4 import BeautifulSoup
from playwright.sync_api import sync_playwright

ROOT_DIR = Path(__file__).resolve().parent
DOCTORS_JSON_PATH = ROOT_DIR / "doctors.json"
DOCTORS_CSV_PATH = ROOT_DIR / "doctors.csv"

BASE_DOMAIN = "https://www.topdoctors.com.co"


def _clean_price_to_int(price_text: str) -> int | None:
    """
    Convierte algo como '$330.000' o '$ 330,000' a 330000 (int).
    """
    digits = re.sub(r"[^\d]", "", price_text)
    return int(digits) if digits else None


def _get_city_from_base_url(url: str) -> str:
    """
    Extrae la ciudad base de la URL, por ej:
    https://www.topdoctors.com.co/barranquilla/ortopedia-y-traumatologia-pediatrica/
    -> 'barranquilla'
    """
    path = urlparse(url).path
    parts = [p for p in path.split("/") if p]
    return parts[0] if parts else ""


def _parse_doctors_from_html(html: str, base_url: str) -> List[Dict[str, Any]]:
    soup = BeautifulSoup(html, "html.parser")
    cards = soup.select("article.doctor__container")

    results: List[Dict[str, Any]] = []
    ciudad_base = _get_city_from_base_url(base_url)

    for card in cards:
        # --- Nombre y link perfil ---
        name_a = card.select_one("div.info-profile-detail h2 a")
        if not name_a:
            continue

        nombre = name_a.get_text(strip=True)
        profile_href = name_a.get("href") or ""
        link = urljoin(BASE_DOMAIN, profile_href)

        # --- Especialidad ---
        spec_a = card.select_one("div.info-profile-detail a.specialist-title")
        especialidad = spec_a.get_text(strip=True) if spec_a else ""

        # --- Consultorio (nombre + dirección) ---
        consultorio = ""
        office_selected = card.select_one(
            '[data-testid="booking-office-section"] .selected-item'
        )
        if office_selected:
            name_span = office_selected.select_one("span.has-text-primary")
            addr_span = office_selected.select_one("span.selected-office-address")
            office_name = name_span.get_text(strip=True) if name_span else ""
            office_addr = addr_span.get_text(strip=True) if addr_span else ""
            consultorio = " ".join(
                part for part in [office_name, office_addr] if part
            ).strip()

        # --- Precio ---
        price_span = card.select_one('[data-testid="booking-product-price"]')
        costo = None
        if price_span:
            price_text = price_span.get_text(strip=True)
            costo = _clean_price_to_int(price_text)

        results.append(
            {
                "nombre": nombre,
                "link": link,
                "especialidad": especialidad,
                "url_base": base_url,
                "ciudad_base": ciudad_base,
                "consultorio": consultorio,
                "costo": costo,
            }
        )

    return results


def scrape_doctors_from_specialty_urls(urls: List[str]) -> List[Dict[str, Any]]:
    """
    Recorre cada URL de ciudad+especialidad y devuelve
    una lista de dicts con la info de doctores.
    """
    all_doctors: List[Dict[str, Any]] = []

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page()

        for url in urls:
            print(f"🩺 Procesando especialidad: {url}")
            page.goto(url, wait_until="networkidle", timeout=45000)
            html = page.content()
            doctors = _parse_doctors_from_html(html, base_url=url)
            print(f"   → {len(doctors)} doctores encontrados")
            all_doctors.extend(doctors)

        browser.close()

    return all_doctors


def save_doctors_to_json(doctors: List[Dict[str, Any]], path: Path = DOCTORS_JSON_PATH) -> None:
    path.write_text(
        json.dumps(doctors, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def save_doctors_to_csv(doctors: List[Dict[str, Any]], path: Path = DOCTORS_CSV_PATH) -> None:
    if not doctors:
        path.write_text("", encoding="utf-8")
        return

    fieldnames = [
        "nombre",
        "link",
        "especialidad",
        "url_base",
        "ciudad_base",
        "consultorio",
        "costo",
    ]

    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for row in doctors:
            row_out = row.copy()
            costo = row_out.get("costo")
            row_out["costo"] = "" if costo is None else str(costo)
            writer.writerow(row_out)
