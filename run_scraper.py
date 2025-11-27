import argparse

from specialties_scraper import (
    extract_city_specialty_links,
    save_urls_to_json,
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
            "las guarda en JSON y luego scrapea los doctores de cada URL."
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
            "Límite máximo de URLs de ciudad+especialidad a procesar. "
            "Si no se indica, se procesan todas las encontradas."
        ),
    )

    args = parser.parse_args()

    # 1) Scraping de URLs ciudad+especialidad
    try:
        urls, total_found, elapsed = extract_city_specialty_links(
            base_url=args.base_url,
            limit=args.limit,
        )
    except Exception as exc:  # noqa: BLE001
        print(f"❌ Error al extraer especialidades: {exc}")
        raise SystemExit(1)

    save_urls_to_json(urls)
    print("✅ TopDoctors - extracción de especialidades")
    print(f"🔍 URL base: {args.base_url}")
    print(f"🔢 Total de URLs ciudad+especialidad encontradas: {total_found}")

    if args.limit is not None and args.limit > 0:
        print(
            f"📌 Límite aplicado: {args.limit} "
            f"(procesando {len(urls)} URLs)"
        )
    else:
        print("📌 Sin límite: procesando todas las URLs encontradas")

    print(f"⏱️ Tiempo total de extracción de especialidades: {elapsed:.2f} segundos")
    print(f"💾 Archivo JSON de especialidades: {OUTPUT_JSON_PATH.resolve()}\n")

    # 2) Scraping de doctores para cada URL
    print("🩺 Iniciando scraping de doctores por URL de especialidad...")

    # 👉 Usar solo la primera URL (si existe) para pruebas
    if not urls:
        print("⚠️ No hay URLs de especialidad para procesar.")
        return

    urls_a_procesar = urls[:1]  # lista con solo la primera URL para pruebas


    doctors = scrape_doctors_from_specialty_urls(urls_a_procesar)
    print(f"👨‍⚕️ Total de registros de doctores extraídos: {len(doctors)}")

    save_doctors_to_json(doctors)
    save_doctors_to_csv(doctors)

    print(f"💾 Archivo JSON de doctores: {DOCTORS_JSON_PATH.resolve()}")
    print(f"💾 Archivo CSV de doctores: {DOCTORS_CSV_PATH.resolve()}")


if __name__ == "__main__":
    main()
