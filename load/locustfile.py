"""Prueba de carga: simula clientes creando cobros y el procesador avisando pagos.

Uso:
    locust -f load/locustfile.py --host http://localhost:8000 --headless -u 20 -r 5 -t 30s
"""
import hashlib
import hmac
import json
import os
import uuid

from locust import HttpUser, between, task

SECRETO = os.getenv("WEBHOOK_SECRET", "secreto-de-desarrollo")


class ClienteDeTienda(HttpUser):
    wait_time = between(0.1, 0.5)

    @task(5)
    def crear_y_pagar(self):
        ref = f"LOAD-{uuid.uuid4().hex[:12]}"
        r = self.client.post("/cobros", json={"referencia": ref, "monto": 5990},
                             headers={"Idempotency-Key": f"key-{uuid.uuid4().hex}"}, name="POST /cobros")
        if r.status_code != 201:
            return
        cuerpo = json.dumps({"id": f"evt_{uuid.uuid4().hex}", "tipo": "pago.aprobado",
                             "referencia": ref}).encode()
        firma = hmac.new(SECRETO.encode(), cuerpo, hashlib.sha256).hexdigest()
        self.client.post("/webhooks/procesador", data=cuerpo,
                         headers={"X-Firma": firma, "Content-Type": "application/json"},
                         name="POST /webhooks/procesador")

    @task(2)
    def listar_pagados(self):
        self.client.get("/cobros?estado=pagado&limite=50", name="GET /cobros")

    @task(1)
    def salud(self):
        self.client.get("/salud")
