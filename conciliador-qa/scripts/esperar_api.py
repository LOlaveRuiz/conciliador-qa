"""Espera a que la API responda en /salud antes de correr las pruebas (útil en CI)."""
import os
import sys
import time

import httpx

url = os.getenv("API_URL", "http://localhost:8000") + "/salud"
limite = time.time() + int(os.getenv("ESPERA_MAX", "90"))
while time.time() < limite:
    try:
        if httpx.get(url, timeout=3).status_code == 200:
            print(f"API lista en {url}")
            sys.exit(0)
    except httpx.HTTPError:
        pass
    time.sleep(2)
print(f"La API no respondió en {url}", file=sys.stderr)
sys.exit(1)
