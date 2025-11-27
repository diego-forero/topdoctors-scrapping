# TopDoctors Scraping

Pequeño proyecto en Python para extraer información pública de médicos en [topdoctors.com.co](https://www.topdoctors.com.co/).

El flujo completo hace dos cosas:

1. Descarga el listado de **especialidades médicas** de Top Doctors Colombia.
2. Para un subconjunto de esas especialidades, recorre las páginas de resultados y los **perfiles** de cada médico y genera un archivo `doctoralia.csv` con la información principal.

> ⚠️ Usa este código de forma responsable. Respeta los Términos y Condiciones de Top Doctors, limita la frecuencia de consultas y no lo uses para spam.

---

## Requisitos

- Python 3.10+ (recomendado)
- `pip`
- (Opcional pero recomendado) entorno virtual `venv`

Dependencias de Python:

- `requests`
- `beautifulsoup4`