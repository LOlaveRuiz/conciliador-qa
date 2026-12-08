"""Pruebas de contrato y robustez con Schemathesis.

Schemathesis lee el contrato OpenAPI de la API y genera pedidos con datos válidos,
en el borde y basura. Verifica que la API nunca responda 500, que solo use códigos de
estado documentados y que sus respuestas cumplan el esquema que ella misma publica.

Se excluye un solo chequeo, positive_data_acceptance: exige aceptar todo pedido que
cumpla el esquema, pero la API tiene reglas de negocio que el esquema no puede expresar
(una Idempotency-Key reutilizada con otros datos, un archivo que no es UTF-8). Esos casos
deben dar 422 y ya están cubiertos por las pruebas funcionales.
"""

import os

import pytest
import schemathesis
from hypothesis import HealthCheck, settings
from schemathesis.checks import positive_data_acceptance

from conftest import BASE_URL

schema = schemathesis.openapi.from_url(f"{BASE_URL}/openapi.json")


@pytest.mark.contrato
@schema.parametrize()
@settings(max_examples=int(os.getenv("CONTRATO_EJEMPLOS", "150")), deadline=None, suppress_health_check=list(HealthCheck))
def test_la_api_cumple_su_contrato(case):
    case.call_and_validate(excluded_checks=[positive_data_acceptance])
