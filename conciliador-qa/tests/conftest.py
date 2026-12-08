"""Configuración compartida de la suite.

La suite prueba la API desde afuera, por HTTP, igual que lo haría un cliente real.
No importa código de la aplicación: solo necesita la URL y el secreto de los webhooks.
"""

import hashlib
import hmac
import json
import os
import uuid

import httpx
import pytest

BASE_URL = os.getenv("API_URL", "http://localhost:8000")
WEBHOOK_SECRET = os.getenv("WEBHOOK_SECRET", "secreto-de-desarrollo")


@pytest.fixture(scope="session")
def api():
    """Cliente HTTP compartido por toda la sesión de pruebas."""
    with httpx.Client(base_url=BASE_URL, timeout=15) as cliente:
        yield cliente


@pytest.fixture
def ref():
    """Referencia única por test, para que los tests no choquen entre sí."""
    return f"QA-{uuid.uuid4().hex[:12]}"


def nueva_clave() -> str:
    """Idempotency-Key única."""
    return f"key-{uuid.uuid4().hex}"


def firmar(cuerpo: bytes, secreto: str = WEBHOOK_SECRET) -> str:
    """Firma HMAC-SHA256 como la calcula el procesador de pagos."""
    return hmac.new(secreto.encode(), cuerpo, hashlib.sha256).hexdigest()


def crear_cobro(api: httpx.Client, referencia: str, monto: int = 5990, clave: str | None = None):
    return api.post(
        "/cobros",
        json={"referencia": referencia, "monto": monto},
        headers={"Idempotency-Key": clave or nueva_clave()},
    )


def enviar_evento(api: httpx.Client, referencia: str, tipo: str, evento_id: str | None = None,
                  firma: str | None = "calcular"):
    """Envía un webhook firmado. firma=None no manda la cabecera; un texto manda esa firma."""
    cuerpo = json.dumps(
        {"id": evento_id or f"evt_{uuid.uuid4().hex}", "tipo": tipo, "referencia": referencia}
    ).encode()
    cabeceras = {"Content-Type": "application/json"}
    if firma == "calcular":
        cabeceras["X-Firma"] = firmar(cuerpo)
    elif firma is not None:
        cabeceras["X-Firma"] = firma
    return api.post("/webhooks/procesador", content=cuerpo, headers=cabeceras)


def cobro_pagado(api: httpx.Client, referencia: str, monto: int) -> None:
    """Deja un cobro en estado 'pagado' (crear + webhook de aprobación)."""
    assert crear_cobro(api, referencia, monto).status_code == 201
    assert enviar_evento(api, referencia, "pago.aprobado").status_code == 200
