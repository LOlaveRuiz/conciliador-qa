"""Pruebas de /webhooks/procesador: firma, eventos repetidos y máquina de estados."""

import json

import pytest

from conftest import crear_cobro, enviar_evento, firmar


class TestFirma:
    def test_sin_firma_da_401(self, api, ref):
        crear_cobro(api, ref)

        assert enviar_evento(api, ref, "pago.aprobado", firma=None).status_code == 401

    def test_firma_incorrecta_da_401(self, api, ref):
        crear_cobro(api, ref)

        assert enviar_evento(api, ref, "pago.aprobado", firma="0" * 64).status_code == 401

    def test_firma_con_otro_secreto_da_401(self, api, ref):
        crear_cobro(api, ref)
        cuerpo = json.dumps({"id": "evt_x", "tipo": "pago.aprobado", "referencia": ref}).encode()

        respuesta = api.post("/webhooks/procesador", content=cuerpo,
                             headers={"X-Firma": firmar(cuerpo, "secreto-falso")})

        assert respuesta.status_code == 401

    def test_cuerpo_alterado_despues_de_firmar_da_401(self, api, ref):
        crear_cobro(api, ref)
        original = json.dumps({"id": "evt_y", "tipo": "pago.aprobado", "referencia": ref}).encode()
        alterado = original.replace(b"aprobado", b"rechazado")

        respuesta = api.post("/webhooks/procesador", content=alterado,
                             headers={"X-Firma": firmar(original)})

        assert respuesta.status_code == 401

    def test_un_rechazo_por_firma_no_cambia_el_estado(self, api, ref):
        crear_cobro(api, ref)
        enviar_evento(api, ref, "pago.aprobado", firma="falsa")

        assert api.get(f"/cobros/{ref}").json()["estado"] == "pendiente"


class TestEventos:
    def test_pago_aprobado_deja_el_cobro_pagado(self, api, ref):
        crear_cobro(api, ref)

        respuesta = enviar_evento(api, ref, "pago.aprobado")

        assert respuesta.status_code == 200
        assert respuesta.json()["procesado"] is True
        assert api.get(f"/cobros/{ref}").json()["estado"] == "pagado"

    def test_un_evento_repetido_se_ignora(self, api, ref):
        crear_cobro(api, ref)
        enviar_evento(api, ref, "pago.aprobado", evento_id=f"evt-{ref}")

        repetido = enviar_evento(api, ref, "pago.aprobado", evento_id=f"evt-{ref}")

        assert repetido.status_code == 200
        assert repetido.json()["duplicado"] is True
        assert repetido.json()["procesado"] is False

    def test_evento_de_cobro_inexistente_da_404(self, api, ref):
        assert enviar_evento(api, ref, "pago.aprobado").status_code == 404

    def test_tipo_de_evento_desconocido_da_422(self, api, ref):
        crear_cobro(api, ref)

        assert enviar_evento(api, ref, "pago.inventado").status_code == 422


class TestMaquinaDeEstados:
    @pytest.mark.parametrize("pasos, estado_final", [
        (["pago.aprobado"], "pagado"),
        (["pago.rechazado"], "rechazado"),
        (["pago.aprobado", "pago.reembolsado"], "reembolsado"),
    ])
    def test_transiciones_validas(self, api, ref, pasos, estado_final):
        crear_cobro(api, ref)
        for tipo in pasos:
            assert enviar_evento(api, ref, tipo).status_code == 200

        assert api.get(f"/cobros/{ref}").json()["estado"] == estado_final

    @pytest.mark.parametrize("previos, invalido", [
        (["pago.rechazado"], "pago.aprobado"),       # un rechazo es definitivo
        (["pago.aprobado", "pago.reembolsado"], "pago.aprobado"),
        ([], "pago.reembolsado"),                     # no se reembolsa lo que no se pagó
        (["pago.aprobado"], "pago.rechazado"),
    ])
    def test_transiciones_invalidas_dan_409_y_no_cambian_el_estado(self, api, ref, previos, invalido):
        crear_cobro(api, ref)
        for tipo in previos:
            enviar_evento(api, ref, tipo)
        estado_antes = api.get(f"/cobros/{ref}").json()["estado"]

        respuesta = enviar_evento(api, ref, invalido)

        assert respuesta.status_code == 409
        assert api.get(f"/cobros/{ref}").json()["estado"] == estado_antes
