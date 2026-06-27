# Bot Localizados Venezuela — WhatsApp

Bot que consulta el registro público de **Localizados Venezuela** y, dado un
nombre o apellido, devuelve las coincidencias (**nombre, apellido, edad y lugar**)
por WhatsApp. Los mensajes se reciben/envían con la **WhatsApp Cloud API de Meta**.

## ¿Cómo funciona?

```
Usuario WhatsApp ──▶ Webhook (FastAPI) ──▶ bot.handle_message ──▶ API + Excel
                                              │
                          interpret ─▶ search ─▶ respond ─▶ texto de respuesta
                              └────────────▶ onboarding (si no hay nombre)
```

- **interpret**: extrae el nombre/apellido del mensaje. Usa un LLM si configuras
  `ANTHROPIC_API_KEY`; si no, un extractor heurístico (sin costo) que limpia
  saludos y signos.
- **search**: consulta **dos fuentes** y las combina:
  1. El API en línea `https://localizadosvenezuela.com/api/v1/localizados`
     (paginado hasta `LOCALIZADOS_MAX_RESULTS`).
  2. El **Excel local** consolidado (`data/pacientes.xlsx`, hoja maestra con
     ~4.200 pacientes de todos los hospitales; ver «Actualizar el registro»).

  Luego **deduplica**: si una persona aparece en ambas fuentes se entrega una
  sola vez. Se considera duplicado la misma *cédula*, o el mismo *nombre*
  (sin importar el orden de las palabras) en el mismo *lugar*. Al fusionar se
  completan los campos vacíos con los de la otra fuente. Si el API se cae, el
  bot sigue respondiendo solo con el Excel (y viceversa).
- **respond**: formatea las fichas (nombre, apellido, edad, lugar) para WhatsApp.

## Estructura

```
app/
  config.py             # configuración por variables de entorno
  normalize.py          # normalización compartida (acentos, edad, cédula,
                        #   nombre/apellido, lugar) — punto único de verdad
  models.py             # modelos (Localizado, Meta) + split nombre/apellido
  localizados_client.py # cliente HTTP con paginación
  local_source.py       # fuente local: lee el Excel consolidado
  dedup.py              # deduplicación de resultados combinados
  formatting.py         # render de resultados para WhatsApp
  bot.py                # orquestación: interpret → search → respond
  whatsapp.py           # envío y parseo vía Meta Cloud API
  data_update.py        # actualiza el Excel desde el consolidado.md
  main.py               # app FastAPI con el webhook
run_cli.py              # prueba por consola, sin WhatsApp
run_update.py           # actualiza el registro desde el consolidado.md
tests/                  # pruebas unitarias (sin red)
```

> **Normalización centralizada:** toda la limpieza y estandarización (plegado de
> acentos, placeholders, edad, cédula → `V-XXXXXXXX`, separación nombre/apellido
> y canonicalización de hospital) vive en `app/normalize.py` y se aplica por
> igual al **ingresar** datos (`data_update`) y al **leer/mostrar** (`models`,
> `local_source`, `dedup`). El modelo `Localizado` estandariza edad y cédula sin
> importar la fuente (API o Excel).

## Puesta en marcha

```bash
python -m venv .venv
# Windows PowerShell:
.venv\Scripts\Activate.ps1
# Linux/Mac:
# source .venv/bin/activate

pip install -r requirements.txt
cp .env.example .env   # y completa los valores
```

### Probar sin WhatsApp (recomendado primero)

```bash
python run_cli.py "González"
python run_cli.py            # modo interactivo
```

### Correr las pruebas

```bash
pip install pytest
pytest
```

### Levantar el servidor del webhook

```bash
uvicorn app.main:app --reload --port 8000
```

## Actualizar el registro desde el consolidado.md

El Excel consolidado (`data/pacientes.xlsx`) se alimenta del documento
**`consolidado.md`** del repositorio
[`ecrespo/OCR-data_Terremoto_Venezuela_24062026`](https://github.com/ecrespo/OCR-data_Terremoto_Venezuela_24062026),
tabla **«Listado consolidado»**, que ya viene deduplicado y con los nombres de
hospital unificados (una fila por persona).

En cada corrida se normaliza:

- Mandatorios **nombre y apellido** (se descartan filas que no permitan ambos).
- Se separan `NOMBRE`/`APELLIDO` (best-effort, convención `Apellido Nombre`),
  conservando el nombre original en `APELLIDOS Y NOMBRES`.
- Se limpian y estandarizan **edad** y **cédula** (placeholders → vacío;
  cédula → formato `V-XXXXXXXX`).
- El **Hospital / Área** se conserva tal como lo trae la fuente.
- `Procedencia / Zona` → `DIRECCIÓN`; `Servicio / Lista` + `Nota` → `OBSERVACIONES`.

Si la descarga falla, el archivo existente **no se toca** (la corrida aborta) y
se conserva un respaldo rotativo del resultado anterior en
`data/pacientes.prev.xlsx`.

```bash
python run_update.py             # descarga, normaliza y escribe
python run_update.py --dry-run   # solo reporta los conteos, sin escribir
```

### Programar la actualización periódica

- **Windows (Programador de tareas):**
  ```powershell
  schtasks /Create /TN "ActualizarPacientes" /SC HOURLY /MO 6 ^
    /TR "cmd /c cd /d C:\ruta\al\proyecto && .venv\Scripts\python.exe run_update.py >> data\update.log 2>&1"
  ```
  (ejemplo: cada 6 horas; ajusta `/SC` y `/MO` a la frecuencia deseada.)

- **Linux/Mac (cron):** `crontab -e` y añade, p. ej. cada 6 horas:
  ```cron
  0 */6 * * * cd /ruta/al/proyecto && .venv/bin/python run_update.py >> data/update.log 2>&1
  ```

## Configurar WhatsApp Cloud API (Meta)

1. Crea una app en <https://developers.facebook.com/> y agrega el producto
   **WhatsApp**. Obtén el **token** y el **Phone Number ID**.
2. Copia esos valores en `.env` (`WHATSAPP_TOKEN`, `WHATSAPP_PHONE_NUMBER_ID`).
3. Define un `WHATSAPP_VERIFY_TOKEN` (lo inventas tú).
4. Expón tu servidor a internet (por ejemplo con `ngrok http 8000`).
5. En el panel de Meta, configura el webhook:
   - **Callback URL**: `https://TU-DOMINIO/webhook`
   - **Verify token**: el mismo `WHATSAPP_VERIFY_TOKEN`
   - Suscríbete al campo **messages**.

Meta llamará a `GET /webhook` para verificar y luego enviará los mensajes a
`POST /webhook`. El bot responde en segundo plano (200 inmediato).

## Variables de entorno

| Variable | Descripción | Default |
|---|---|---|
| `LOCALIZADOS_BASE_URL` | Endpoint del API | URL pública |
| `LOCALIZADOS_PAGE_SIZE` | Resultados por página | `20` |
| `LOCALIZADOS_MAX_RESULTS` | Tope de resultados recopilados | `40` |
| `ENABLE_LOCAL_SOURCE` | Usar también el Excel local | `True` |
| `LOCAL_DATA_PATH` | Ruta al Excel consolidado | `data/pacientes.xlsx` |
| `WHATSAPP_MAX_ITEMS` | Máx. fichas por mensaje | `10` |
| `WHATSAPP_TOKEN` | Token de Meta | — |
| `WHATSAPP_PHONE_NUMBER_ID` | Phone Number ID | — |
| `WHATSAPP_API_VERSION` | Versión Graph API | `v21.0` |
| `WHATSAPP_VERIFY_TOKEN` | Token de verificación del webhook | — |
| `ANTHROPIC_API_KEY` | (Opcional) habilita interpretación con LLM | — |
| `LLM_MODEL` | Modelo del LLM | `claude-haiku-4-5-20251001` |

> Sin `WHATSAPP_TOKEN`/`WHATSAPP_PHONE_NUMBER_ID`, el envío real se omite y la
> respuesta se escribe en el log: útil para desarrollo.

## Nota sobre los datos

El nombre completo viene en formatos mixtos según la fuente (planillas de
hospital en MAYÚSCULAS como `APELLIDO NOMBRE`, otras como `Nombre Apellido`).
La separación nombre/apellido es **best-effort** y se apoya en el término
buscado para identificar el apellido. La ficha siempre muestra el
`nombreCompleto` original como dato autoritativo.
