# TopDoctors Colombia Scraper

Este proyecto es un pequeño scraper en Python para extraer información de médicos publicados en **TopDoctors Colombia** (`https://www.topdoctors.com.co`).

Obtiene:
- URLs de **ciudad + especialidad** (ej: `/bogota/dermatologia/`)
- Datos básicos de cada médico desde los listados
- Detalles adicionales desde la página individual del doctor (teléfonos, descripción, tags y consultorios detallados)

Usa **Playwright** (para renderizar la página con JS) y **BeautifulSoup** (para parsear el HTML).

---

## Requisitos

- Python 3.9+  
- `pip`  
- Navegadores de Playwright instalados

Instalación:

```bash
python -m venv .venv
# Activar venv (según tu SO)
# Windows PowerShell:
.\.venv\Scripts\Activate.ps1
# macOS / Linux:
source .venv/bin/activate

pip install -r requirements.txt
python -m playwright install
```

---

## Uso básico

Desde la carpeta donde está `run_scraper.py`:

```bash
python run_scraper.py
```

Esto hará:

1. Extraer y/o actualizar las URLs de ciudad+especialidad en `specialties_urls.json`.
2. Scrappear los doctores de las URLs pendientes.
3. Guardar:
   - Un archivo de lote en `outputs/doctors_batch_YYYYMMDD-HHMMSS.(json|csv)`
   - El acumulado global en `doctors.json` y `doctors.csv` (deduplicado por `link`)

---

## Parámetros útiles

El script acepta algunas flags:

- `--base-url`  
  URL base de especialidades (por defecto `https://www.topdoctors.com.co/especialidades-medicas/`).

- `--limit`  
  Máximo de URLs ciudad+especialidad **pendientes** a procesar en esta ejecución.  
  Ejemplo:
  ```bash
  python run_scraper.py --limit 5
  ```

- `--doctors-per-url-limit`  
  Máximo de doctores por cada URL (ideal para pruebas rápidas).  
  Ejemplo:
  ```bash
  python run_scraper.py --doctors-per-url-limit 3
  ```

Puedes combinarlos:

```bash
python run_scraper.py --limit 2 --doctors-per-url-limit 3
```

---

## Estructura principal de archivos

- `run_scraper.py` – Orquestador: maneja flags, estado y corridas por lote.
- `specialties_scraper.py` – Extrae y mantiene las URLs de ciudad+especialidad en `specialties_urls.json`.
- `doctors_scraper.py` – Scrapea doctores, teléfonos, descripción, tags y consultorios detallados.
- `specialties_urls.json` – Archivo de estado de URLs (`pending` / `done`).
- `doctors.json` / `doctors.csv` – Acumulado global de doctores.
- `outputs/` – Lotes por ejecución (`doctors_batch_*.json` y `doctors_batch_*.csv`).

---

## Nota

Este código es solo para uso educativo/experimental.  
Respeta siempre los términos de uso y las políticas del sitio al hacer scraping.
