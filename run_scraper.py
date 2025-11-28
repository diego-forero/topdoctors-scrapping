import argparse
import json
from datetime import datetime
from pathlib import Path

from specialties_scraper import (
    extract_city_specialty_links,
    save_urls_to_json,
    load_specialty_entries,
    OUTPUT_JSON_PATH,
)
from doctors_scraper import (
    scrape_doctors_from_specialty_urls,
    save_doctors_to_json,
    save_doctors_to_csv,
    DOCTORS_JSON_PATH,
    DOCTORS_CSV_PATH,
)


def main() -> None:
    parser = argparse.ArgumentParser(
        description=(
            "Extrae las URLs ciudad+especialidad desde TopDoctors, "
            "mantiene un archivo de estado specialties_urls.json y "
            "scrapea los doctores por lotes."
        )
    )
    parser.add_argument(
        "--base-url",
        default="https://www.topdoctors.com.co/especialidades-medicas/",
        help="URL base a scrapear (por defecto: %(default)s)",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help=(
            "Máximo de URLs ciudad+especialidad PENDIENTES a procesar "
            "en esta ejecución (lote). Si no se indica, se procesan "
            "todas las que no estén en estado 'done'."
        ),
    )
    parser.add_argument(
        "--doctors-per-url-limit",
        type=int,
        default=None,
        help=(
            "Límite máximo de doctores a scrapear por cada URL de ciudad+especialidad. "
            "Útil para modo pruebas. Si no se indica, se procesan todos."
        ),
    )

    args = parser.parse_args()

    # 1) Scraping de URLs ciudad+especialidad (siempre leemos la web,
    #    pero mantenemos el estado en specialties_urls.json)
    try:
        urls_web, total_found, elapsed = extract_city_specialty_links(
            base_url=args.base_url,
        )
    except Exception as exc:  # noqa: BLE001
        print(f"❌ Error al extraer especialidades: {exc}")
        raise SystemExit(1)

    # Cargamos el estado previo (si existe) y lo normalizamos
    existing_entries = load_specialty_entries()
    existing_by_url = {e["url"]: e for e in existing_entries}

    # Mezclamos las URLs nuevas con las existentes sin perder el estado
    new_urls_count = 0
    for url in urls_web:
        if url not in existing_by_url:
            existing_by_url[url] = {"url": url, "status": "pending"}
            new_urls_count += 1

    entries = list(existing_by_url.values())
    save_urls_to_json(entries)

    print("✅ TopDoctors - extracción de especialidades")
    print(f"🔍 URL base: {args.base_url}")
    print(f"🔢 Total de URLs ciudad+especialidad encontradas en la web: {total_found}")
    print(f"📂 Total de URLs registradas en specialties_urls.json: {len(entries)}")
    print(f"➕ Nuevas URLs añadidas en esta ejecución: {new_urls_count}")
    print(f"⏱️ Tiempo total de extracción de especialidades: {elapsed:.2f} segundos")
    print(f"💾 Archivo JSON de especialidades: {OUTPUT_JSON_PATH.resolve()}\n")

    # 2) Determinar qué URLs procesar en este lote según el estado
    pending_entries = [e for e in entries if e.get("status") != "done"]

    if not pending_entries:
        print("✅ No hay URLs pendientes por procesar (todas están en estado 'done').")
        return

    if args.limit is not None and args.limit > 0:
        entries_to_process = pending_entries[: args.limit]
    else:
        entries_to_process = pending_entries

    urls_a_procesar = [e["url"] for e in entries_to_process]

    print("🩺 Iniciando scraping de doctores por URL de especialidad...")
    print(f"🔢 URLs a procesar en este lote: {len(urls_a_procesar)}")

    # 3) Scraping de doctores para las URLs seleccionadas
    new_doctors = scrape_doctors_from_specialty_urls(
        urls_a_procesar,
        doctors_per_url_limit=args.doctors_per_url_limit,
    )
    print(
        f"👨‍⚕️ Total de registros de doctores extraídos en este lote: "
        f"{len(new_doctors)}"
    )

    # 4) Guardar resultados del lote en carpeta outputs/
    root_dir = Path(__file__).resolve().parent
    outputs_dir = root_dir / "outputs"
    outputs_dir.mkdir(exist_ok=True)

    timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    batch_json_path = outputs_dir / f"doctors_batch_{timestamp}.json"
    batch_csv_path = outputs_dir / f"doctors_batch_{timestamp}.csv"

    save_doctors_to_json(new_doctors, batch_json_path)
    save_doctors_to_csv(new_doctors, batch_csv_path)

    print(f"💾 Archivo JSON del lote: {batch_json_path.resolve()}")
    print(f"💾 Archivo CSV del lote: {batch_csv_path.resolve()}")

    # 5) Actualizar archivo global de doctores (acumulado) con deduplicación por 'link'
    if DOCTORS_JSON_PATH.exists():
        try:
            existing_docs_raw = DOCTORS_JSON_PATH.read_text(encoding="utf-8")
            existing_docs = json.loads(existing_docs_raw)
            if not isinstance(existing_docs, list):
                existing_docs = []
        except Exception:  # noqa: BLE001
            existing_docs = []
    else:
        existing_docs = []

    docs_by_link = {}
    # Primero los existentes
    for doc in existing_docs:
        if not isinstance(doc, dict):
            continue
        link = doc.get("link")
        if not link:
            continue
        docs_by_link[link] = doc

    # Luego los nuevos (sobrescriben si ya existían)
    for doc in new_doctors:
        if not isinstance(doc, dict):
            continue
        link = doc.get("link")
        if not link:
            continue
        docs_by_link[link] = doc

    merged_docs = list(docs_by_link.values())

    # Guardamos el acumulado global
    save_doctors_to_json(merged_docs)  # doctores globales (doctors.json)
    save_doctors_to_csv(merged_docs)   # doctores globales (doctors.csv)

    print(f"📚 Archivo JSON global de doctores actualizado: {DOCTORS_JSON_PATH.resolve()}")
    print(f"📚 Archivo CSV global de doctores actualizado: {DOCTORS_CSV_PATH.resolve()}")

    # 6) Marcar como 'done' las URLs procesadas y guardar el estado actualizado
    urls_procesadas_set = set(urls_a_procesar)
    for entry in entries:
        if entry.get("url") in urls_procesadas_set:
            entry["status"] = "done"

    save_urls_to_json(entries)
    print(f"✅ Estados actualizados en: {OUTPUT_JSON_PATH.resolve()}")


if __name__ == "__main__":
    main()
