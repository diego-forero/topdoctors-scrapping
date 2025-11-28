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

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/120.0.0.0 Safari/537.36"
)


def _extract_city_from_url(url: str) -> str:
    """
    Intenta extraer el nombre de la ciudad desde la URL base, por ejemplo:
    https://www.topdoctors.com.co/barranquilla/dermatologia/ -> "barranquilla"
    """
    path = urlparse(url).path  # /barranquilla/dermatologia/
    parts = [p for p in path.split("/") if p]
    if not parts:
        return ""
    return parts[0]


def _extract_price_from_text(text: str) -> int | None:
    """
    Convierte un texto tipo "$330.000" en 330000. Si no hay dígitos devuelve None.
    """
    digits = re.sub(r"[^\d]", "", text)
    if not digits:
        return None
    try:
        return int(digits)
    except ValueError:
        return None


def _parse_doctors_from_html(html: str, base_url: str) -> List[Dict[str, Any]]:
    """
    Parsea el HTML de una página de resultados de doctores y devuelve
    una lista de diccionarios con la info básica del card:
      - nombre, link, especialidad, ciudad/url_base
      - consultorio, costo
      - rating, num_opiniones
    """
    soup = BeautifulSoup(html, "html.parser")
    city = _extract_city_from_url(base_url)

    results: List[Dict[str, Any]] = []

    for card in soup.select("article.doctor__container"):
        info_detail = card.select_one("div.info-profile-detail")
        if not info_detail:
            continue

        # Nombre y link al perfil
        name_link = info_detail.select_one("h2 a")
        if not name_link:
            continue

        nombre = name_link.get_text(strip=True)
        perfil_href = name_link.get("href") or ""
        link_completo = urljoin(BASE_DOMAIN, perfil_href)

        # Especialidad (texto azul debajo del nombre)
        spec_el = info_detail.select_one("a.specialist-title")
        especialidad = spec_el.get_text(strip=True) if spec_el else ""

        # Consultorio + dirección (bloque de booking__office)
        consultorio = ""
        office_block = card.select_one("div.booking__office")
        if office_block:
            office_name_el = office_block.select_one(
                ".selected-item span.has-text-primary"
            )
            office_addr_el = office_block.select_one(".selected-office-address")
            name_txt = (
                office_name_el.get_text(" ", strip=True) if office_name_el else ""
            )
            if office_addr_el:
                addr_txt = (
                    office_addr_el.get("title")
                    or office_addr_el.get_text(" ", strip=True)
                )
            else:
                addr_txt = ""
            if name_txt or addr_txt:
                consultorio = " ".join(t for t in [name_txt, addr_txt] if t)

        # Precio
        price_el = card.select_one(
            "span[data-testid='booking-product-price'], "
            "span.selected-product__price"
        )
        costo = None
        if price_el:
            costo = _extract_price_from_text(price_el.get_text(" ", strip=True))

        # ⭐ Rating y número de opiniones
        rating = None
        num_opiniones = None
        rating_block = card.select_one("p.rating-reviewme")
        if rating_block:
            # rating (cuando hay estrellas)
            rating_el = rating_block.select_one("strong.rating-reviewme__value")
            if rating_el:
                rating_txt = rating_el.get_text(strip=True)
                # reemplazar coma por punto por si acaso
                rating_txt = rating_txt.replace(",", ".")
                # nos quedamos solo con números y punto
                rating_txt_clean = re.sub(r"[^0-9.]", "", rating_txt)
                if rating_txt_clean:
                    try:
                        rating = float(rating_txt_clean)
                    except ValueError:
                        rating = None

            # número de opiniones cuando hay link "16 opiniones"
            count_el = rating_block.select_one("a.rating-reviewme__count")
            if count_el:
                digits = re.sub(r"[^\d]", "", count_el.get_text(strip=True))
                if digits:
                    num_opiniones = int(digits)
            else:
                # caso "0 Opiniones de pacientes"
                zero_el = rating_block.select_one("strong.has-text-info")
                if zero_el:
                    digits = re.sub(r"[^\d]", "", zero_el.get_text(strip=True))
                    if digits:
                        num_opiniones = int(digits)

        results.append(
            {
                "nombre": nombre,
                "link": link_completo,
                "especialidad": especialidad,
                "url_base": base_url,
                "ciudad_base": city,
                "consultorio": consultorio,
                "costo": costo,
                "rating": rating,
                "num_opiniones": num_opiniones,
            }
        )

    return results


def _detect_max_pages(html: str) -> int:
    """
    Lee el bloque de paginación y devuelve el número máximo de página.
    Si no hay paginación, devuelve 1.
    """
    soup = BeautifulSoup(html, "html.parser")
    max_page = 1
    for a in soup.select("nav.pagination ul.pagination-list a.pagination-link"):
        text = a.get_text(strip=True)
        if text.isdigit():
            num = int(text)
            if num > max_page:
                max_page = num
    return max_page


def _build_paged_url(base_url: str, page_number: int) -> str:
    """
    Construye la URL de una página concreta:
    base: https://www.topdoctors.com.co/bogota/dermatologia/
    página 2 -> https://www.topdoctors.com.co/bogota/dermatologia/page:2/
    """
    if page_number <= 1:
        return base_url

    # Nada de urljoin aquí, porque "page:" lo interpreta como esquema.
    base = base_url.rstrip("/")
    return f"{base}/page:{page_number}/"


def _extract_phones_from_profile(page, profile_url: str) -> list[str]:
    """
    (Versión anterior, se deja por si quieres reutilizarla)
    Navega al perfil, abre el modal de 'Llamar' y devuelve la lista de teléfonos.
    Actualmente no se usa; toda la lógica está en _extract_profile_data.
    """
    phones: list[str] = []

    try:
        page.goto(profile_url, wait_until="networkidle", timeout=45000)
    except Exception as exc:  # noqa: BLE001
        print(f"      ⚠️ No se pudo cargar el perfil {profile_url}: {exc}")
        return phones

    try:
        page.locator("button:has-text('Llamar')").first.click(timeout=8000)
    except Exception:
        try:
            page.get_by_text("Llamar").first.click(timeout=8000)
        except Exception as exc:  # noqa: BLE001
            print(f"      ⚠️ No se encontró botón 'Llamar' en {profile_url}: {exc}")
            return phones

    try:
        page.wait_for_selector("a.phone-num", timeout=8000)
    except Exception as exc:  # noqa: BLE001
        print(f"      ⚠️ No apareció el modal de teléfono en {profile_url}: {exc}")
        return phones

    for a in page.query_selector_all("a.phone-num"):
        text = (a.inner_text() or "").strip()
        if text and text not in phones:
            phones.append(text)

    return phones


def _extract_profile_data(page, profile_url: str) -> Dict[str, Any]:
    """
    Navega al perfil del doctor y extrae:
      - telefonos: lista de teléfonos del modal 'Llamar'
      - descripcion: bloque itemprop="description"
      - tags_experta_en: chips verdes 'Experta en'
      - consultorios_detalle: array de strings con nombre + dirección
        p.ej: ["Torre Médica El Tesoro - Direccion: Medellín, Cra. 25a #45, Medellín"]
    """
    data: Dict[str, Any] = {
        "telefonos": [],
        "descripcion": "",
        "tags_experta_en": [],
        "consultorios_detalle": [],
    }

    try:
        page.goto(profile_url, wait_until="networkidle", timeout=45000)
    except Exception as exc:  # noqa: BLE001
        print(f"      ⚠️ No se pudo cargar el perfil {profile_url}: {exc}")
        return data

    # --- Descripción, tags y consultorios detallados (con BeautifulSoup) ---
    try:
        html = page.content()
        soup = BeautifulSoup(html, "html.parser")

        # Descripción
        desc_div = soup.select_one(
            'div[itemprop="description"].description-txt'
        ) or soup.select_one('div[itemprop="description"]')
        if desc_div:
            texto = desc_div.get_text(" ", strip=True)
            texto = re.sub(r"\s+", " ", texto)
            data["descripcion"] = texto

        # Tags "Experta en:"
        tags: List[str] = []
        tags_container = soup.select_one(
            "section.provider-specializations span.chip-list"
        )
        if tags_container:
            for a in tags_container.select("div.chip a"):
                tag_text = a.get_text(" ", strip=True)
                if tag_text and tag_text not in tags:
                    tags.append(tag_text)
        data["tags_experta_en"] = tags

        # Consultorios detallados
        consultorios_detalle: List[str] = []
        # Cada consultorio viene dentro de <ul class="office-wrapper"><li class="office">...</li></ul>
        for li in soup.select("ul.office-wrapper li.office"):
            # Nombre del consultorio (ej: "Torre Médica El Tesoro")
            name_el = li.select_one("h3.profile-title-2")
            name_txt = name_el.get_text(" ", strip=True) if name_el else ""

            # Dirección (ej: "Medellín, Cra. 25a #45, Medellín")
            addr_el = li.select_one(
                "div.office-address-profile div.is-ellipsis"
            ) or li.select_one("div.office-address-profile")
            addr_txt = addr_el.get_text(" ", strip=True) if addr_el else ""

            if name_txt or addr_txt:
                # Mismo formato que comentaste en el ejemplo
                combined = " - ".join(
                    [t for t in [name_txt, f"Direccion: {addr_txt}" if addr_txt else ""] if t]
                )
                if combined and combined not in consultorios_detalle:
                    consultorios_detalle.append(combined)

        data["consultorios_detalle"] = consultorios_detalle

    except Exception as exc:  # noqa: BLE001
        print(f"      ⚠️ Error leyendo descripción/tags/consultorios en {profile_url}: {exc}")

    # --- Teléfonos (usando Playwright para el modal 'Llamar') ---
    phones: List[str] = []
    try:
        page.locator("button:has-text('Llamar')").first.click(timeout=8000)
    except Exception:
        try:
            page.get_by_text("Llamar").first.click(timeout=8000)
        except Exception as exc:  # noqa: BLE001
            print(f"      ⚠️ No se encontró botón 'Llamar' en {profile_url}: {exc}")
            data["telefonos"] = phones
            return data

    try:
        page.wait_for_selector("a.phone-num", timeout=8000)
    except Exception as exc:  # noqa: BLE001
        print(f"      ⚠️ No apareció el modal de teléfono en {profile_url}: {exc}")
        data["telefonos"] = phones
        return data

    for a in page.query_selector_all("a.phone-num"):
        text = (a.inner_text() or "").strip()
        if text and text not in phones:
            phones.append(text)

    data["telefonos"] = phones
    return data

def scrape_doctors_from_specialty_urls(
    specialty_urls: List[str],
    doctors_per_url_limit: int | None = None,
) -> List[Dict[str, Any]]:
    """
    Recorre todas las URLs de ciudad+especialidad, incluyendo su paginación,
    y devuelve una lista de doctores con todos los campos:
      - datos básicos de la tarjeta
      - rating, num_opiniones
      - telefonos
      - descripcion
      - tags_experta_en

    doctors_per_url_limit:
      Si se indica, limita cuántos doctores se scrapéan por cada URL base
      (útil para modo pruebas).
    """
    all_doctors: List[Dict[str, Any]] = []

    if not specialty_urls:
        return all_doctors

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(user_agent=USER_AGENT)
        page = context.new_page()

        print("🩺 Iniciando scraping de doctores por URL de especialidad...")

        for base_url in specialty_urls:
            print(f"🩺 Procesando especialidad base: {base_url}")
            doctors_count_for_url = 0

            # Página 1
            try:
                page.goto(base_url, wait_until="networkidle", timeout=45000)
            except Exception as exc:  # noqa: BLE001
                print(f"   ⚠️ No se pudo cargar {base_url}: {exc}")
                continue

            html = page.content()
            max_pages = _detect_max_pages(html)
            doctors_page = _parse_doctors_from_html(html, base_url)
            print(f"   → Página 1: {len(doctors_page)} doctores encontrados")

            for doc in doctors_page:
                if (
                    doctors_per_url_limit is not None
                    and doctors_count_for_url >= doctors_per_url_limit
                ):
                    break

                profile_data = _extract_profile_data(page, doc["link"])
                doc["telefonos"] = profile_data.get("telefonos", [])
                doc["descripcion"] = profile_data.get("descripcion", "")
                doc["tags_experta_en"] = profile_data.get("tags_experta_en", [])
                doc["consultorios_detalle"] = profile_data.get("consultorios_detalle", [])

                all_doctors.append(doc)
                doctors_count_for_url += 1

                phones = doc["telefonos"]
                if phones:
                    print(f"      - {doc['nombre']}: {', '.join(phones)}")
                else:
                    print(f"      - {doc['nombre']}: sin teléfono")

            # Si ya se alcanzó el límite para esta URL, saltar paginación
            if (
                doctors_per_url_limit is not None
                and doctors_count_for_url >= doctors_per_url_limit
            ):
                continue

            # Resto de páginas
            for page_number in range(2, max_pages + 1):
                if (
                    doctors_per_url_limit is not None
                    and doctors_count_for_url >= doctors_per_url_limit
                ):
                    break

                paged_url = _build_paged_url(base_url, page_number)
                print(f"   → Página {page_number}/{max_pages}: {paged_url}")

                try:
                    page.goto(paged_url, wait_until="networkidle", timeout=45000)
                except Exception as exc:  # noqa: BLE001
                    print(f"      ⚠️ No se pudo cargar {paged_url}: {exc}")
                    continue

                html = page.content()
                doctors_page = _parse_doctors_from_html(html, base_url)
                print(f"      {len(doctors_page)} doctores encontrados")

                for doc in doctors_page:
                    if (
                        doctors_per_url_limit is not None
                        and doctors_count_for_url >= doctors_per_url_limit
                    ):
                        break

                    profile_data = _extract_profile_data(page, doc["link"])
                    doc["telefonos"] = profile_data.get("telefonos", [])
                    doc["descripcion"] = profile_data.get("descripcion", "")
                    doc["tags_experta_en"] = profile_data.get("tags_experta_en", [])
                    doc["consultorios_detalle"] = profile_data.get("consultorios_detalle", [])

                    all_doctors.append(doc)
                    doctors_count_for_url += 1

                    phones = doc["telefonos"]
                    if phones:
                        print(f"      - {doc['nombre']}: {', '.join(phones)}")
                    else:
                        print(f"      - {doc['nombre']}: sin teléfono")

        browser.close()

    return all_doctors


def save_doctors_to_json(
    doctors: List[Dict[str, Any]], path: Path = DOCTORS_JSON_PATH
) -> None:
    path.write_text(
        json.dumps(doctors, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def save_doctors_to_csv(
    doctors: List[Dict[str, Any]], path: Path = DOCTORS_CSV_PATH
) -> None:
    """
    Guarda los doctores en CSV.
    - 'telefonos' y 'tags_experta_en' se guardan en una sola celda
      separados por ' | '.
    """
    fieldnames = [
        "nombre",
        "link",
        "especialidad",
        "url_base",
        "ciudad_base",
        "consultorio",
        "costo",
        "rating",
        "num_opiniones",
        "telefonos",
        "descripcion",
        "tags_experta_en",
        "consultorios_detalle",
    ]

    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for row in doctors:
            row_out = row.copy()

            # costo
            costo = row_out.get("costo")
            row_out["costo"] = "" if costo is None else str(costo)

            # rating
            rating = row_out.get("rating")
            row_out["rating"] = "" if rating is None else str(rating)

            # número de opiniones
            num_ops = row_out.get("num_opiniones")
            row_out["num_opiniones"] = "" if num_ops is None else str(num_ops)

            # teléfonos
            tels = row_out.get("telefonos") or []
            if isinstance(tels, list):
                row_out["telefonos"] = " | ".join(tels)
            else:
                row_out["telefonos"] = str(tels)

            # descripción
            row_out["descripcion"] = row_out.get("descripcion", "")

            # tags experta en
            tags = row_out.get("tags_experta_en") or []
            if isinstance(tags, list):
                row_out["tags_experta_en"] = " | ".join(tags)
            else:
                row_out["tags_experta_en"] = str(tags)

            writer.writerow(row_out)

            # consultorios_detalle
            c_detalle = row_out.get("consultorios_detalle") or []
            if isinstance(c_detalle, list):
                row_out["consultorios_detalle"] = " | ".join(c_detalle)
            else:
                row_out["consultorios_detalle"] = str(c_detalle)

            writer.writerow(row_out)