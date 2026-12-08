# conciliador-qa

Suite de pruebas automatizadas para la API [conciliador-pagos](https://github.com/LOlaveRuiz/conciliador-pagos), un servicio de cobros con idempotencia, webhooks firmados y conciliación contra el reporte del procesador.

La suite prueba la API **desde afuera, por HTTP**, como lo haría un equipo de QA: no importa código de la aplicación, solo necesita su URL.

## Qué cubre

| Tipo de prueba | Archivo | Qué verifica |
|---|---|---|
| Smoke | `test_salud.py` | La API está viva y publica su contrato OpenAPI |
| Funcional | `test_cobros.py` | Creación, consulta, filtros y 7 casos de datos inválidos |
| Idempotencia | `test_cobros.py` | Repetir un pedido no cobra dos veces; misma clave con otros datos da 422 |
| Seguridad | `test_webhooks.py` | Sin firma, firma falsa, otro secreto o cuerpo alterado: siempre 401 y sin cambiar el estado |
| Máquina de estados | `test_webhooks.py` | Transiciones válidas e inválidas (un rechazo es definitivo, no se reembolsa lo no pagado) |
| Conciliación | `test_conciliacion.py` | Clasifica `monto_distinto`, `falta_en_procesador` y `falta_en_interno`; CSV inválido o no UTF-8 da 422 |
| Concurrencia | `test_concurrencia.py` | 25 pedidos simultáneos con la misma clave crean **un** cobro; 25 copias del mismo webhook se procesan **una** vez |
| Contrato | `test_contrato.py` | Schemathesis genera cientos de pedidos desde el OpenAPI: nunca 500, solo códigos documentados, respuestas según el esquema |
| Regresión | `test_regresiones.py` | Los errores reales que encontró esta suite (ver abajo) |
| Carga | `load/locustfile.py` | Clientes creando cobros y el procesador avisando pagos, en paralelo |

**56 pruebas.** Corren en unos 6 segundos.

## Errores que encontró la suite

Schemathesis encontró cuatro errores reales en la API, todos ya corregidos y con su prueba de regresión:

1. **`GET /cobros?desde=9223372036854775808` respondía 500.** El número no cabe en un BIGINT de PostgreSQL. Ahora `desde` tiene un máximo y responde 422.
2. **Una referencia con el carácter `\u0000` respondía 500.** PostgreSQL no acepta ese carácter en un texto. Ahora las referencias e IDs de evento se validan con un patrón.
3. **`"monto": true` creaba un cobro de $1.** Pydantic convertía el booleano en número sin avisar, y también aceptaba `"5990"` como texto. Ahora el monto se valida en modo estricto.
4. **Un CSV con un retorno de carro suelto respondía 500 en la conciliación.** Ahora responde 422 con el motivo.

Además, la API no documentaba en su contrato los códigos 200 (pedido repetido), 400, 401, 404, 409 y 413. Ahora los documenta.

## Cómo correrla

Necesitas la API corriendo. Con Docker, desde el repositorio `conciliador-pagos`:

```bash
docker compose up -d --build
```

Luego, en este repositorio:

```bash
python -m venv .venv && source .venv/bin/activate   # en Windows: .venv\Scripts\activate
pip install -r requirements.txt

python scripts/esperar_api.py    # espera a que /salud responda
pytest                           # todas las pruebas, con reporte en reportes/reporte.html
```

Variables de entorno (opcionales):

| Variable | Por defecto | Para qué |
|---|---|---|
| `API_URL` | `http://localhost:8000` | Dónde está la API |
| `WEBHOOK_SECRET` | `secreto-de-desarrollo` | Secreto para firmar los webhooks de prueba |
| `CONTRATO_EJEMPLOS` | `150` | Pedidos que genera Schemathesis por endpoint |

Correr solo una parte:

```bash
pytest -m smoke              # verificación rápida
pytest -m concurrencia       # condiciones de carrera
pytest -m contrato           # Schemathesis
pytest -m "not contrato"     # todo menos Schemathesis
```

Prueba de carga (20 usuarios durante 30 segundos):

```bash
locust -f load/locustfile.py --host http://localhost:8000 --headless -u 20 -r 5 -t 30s --html reportes/carga.html
```

## Integración continua

`.github/workflows/qa.yml` corre en GitHub Actions en cada push, cada pull request y todos los lunes:

1. Descarga esta suite y la API `conciliador-pagos`.
2. Levanta la API y PostgreSQL con `docker compose`.
3. Corre las pruebas funcionales, de concurrencia y de contrato, y luego una prueba de carga corta.
4. Publica los reportes HTML como artefacto descargable, aunque algo falle.

## Decisiones

- **Cada prueba usa referencias únicas** (`QA-<uuid>`), así las pruebas no dependen del orden ni de una base vacía, y pueden correr contra una API compartida.
- **Las pruebas de conciliación revisan solo sus propias referencias**, porque la base puede tener otros cobros pagados.
- **De Schemathesis se excluye un solo chequeo**, `positive_data_acceptance`: exige aceptar todo pedido que cumpla el esquema, pero la API tiene reglas de negocio que un esquema no puede expresar (una clave reutilizada con otros datos, un archivo que no es UTF-8). Esos casos están cubiertos por las pruebas funcionales.

## Stack

Python 3.12 · pytest · httpx · Schemathesis · Hypothesis · Locust · pytest-html · GitHub Actions · Docker Compose
