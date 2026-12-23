"""Casos de validación. `esperado` es el primer diagnóstico que debe dar el sistema.

Los ha redactado el equipo a partir de las fuentes: falta contrastarlos con un
mecánico y añadir casos reales.
"""

import random

import pytest

from experto.base import cargar
from experto.motor import Motor, Respuesta

BASE = cargar()
MOTOR = Motor(BASE)

CASOS = [
    ("bateria", dict(problema="no_arranca", motor_arranque="no_gira", sonido_arranque="varios_clics", luces_debiles="si", testigo_bateria_previo="no", dias_parado="si")),
    ("bateria", dict(problema="no_arranca", motor_arranque="gira_lento", luces_debiles="si", pinzas="aguanta")),
    ("alternador", dict(problema="no_arranca", motor_arranque="no_gira", sonido_arranque="nada", luces_debiles="si", testigo_bateria_previo="si", dias_parado="no", pinzas="se_para")),
    ("motor_arranque_averiado", dict(problema="no_arranca", motor_arranque="no_gira", sonido_arranque="un_clic", luces_debiles="no")),
    ("motor_arranque_averiado", dict(problema="no_arranca", motor_arranque="no_gira", sonido_arranque="nada", luces_debiles="no", pinzas="nada")),
    ("inmovilizador", dict(problema="no_arranca", motor_arranque="gira_normal", testigo_llave="si", reserva="no")),
    ("sin_combustible", dict(problema="no_arranca", motor_arranque="gira_normal", testigo_llave="no", reserva="si")),
    ("bomba_combustible", dict(problema="no_arranca", motor_arranque="gira_normal", testigo_llave="no", reserva="no", ruido_bomba="no")),
    ("sin_chispa", dict(problema="no_arranca", motor_arranque="gira_normal", testigo_llave="no", reserva="no", ruido_bomba="si", combustible="gasolina")),
    ("inyeccion", dict(problema="no_arranca", motor_arranque="gira_normal", testigo_llave="no", reserva="no", ruido_bomba="si", combustible="diesel")),
    ("fuga_refrigerante", dict(problema="se_calienta", charco="si", baja_refrigerante="si", cuando_calienta="siempre", ventilador="si", calefaccion_fria="no")),
    ("junta_culata", dict(problema="se_calienta", charco="no", color_humo="blanco", baja_refrigerante="si", ventilador="si", aceite_lechoso="si")),
    ("electroventilador", dict(problema="se_calienta", charco="no", color_humo="ninguno", baja_refrigerante="no", cuando_calienta="parado", ventilador="no", calefaccion_fria="no")),
    ("termostato", dict(problema="se_calienta", charco="no", baja_refrigerante="no", cuando_calienta="pronto", ventilador="si", calefaccion_fria="si", chirrido_motor="no")),
    ("bomba_agua", dict(problema="se_calienta", charco="no", baja_refrigerante="no", cuando_calienta="siempre", ventilador="si", calefaccion_fria="si", chirrido_motor="si")),
    ("condensacion", dict(problema="humo", color_humo="blanco", humo_persistente="no", aceite_lechoso="no")),
    ("junta_culata", dict(problema="humo", color_humo="blanco", humo_persistente="si", baja_refrigerante="si")),
    ("desgaste_motor", dict(problema="humo", color_humo="azul", baja_aceite="si")),
    ("filtro_aire", dict(problema="humo", color_humo="negro", filtro_viejo="si")),
    ("inyeccion", dict(problema="humo", color_humo="negro", filtro_viejo="no")),
    ("bujias_bobinas", dict(problema="tirones", combustible="gasolina", testigo_motor="parpadea", tiembla_ralenti="si")),
    ("inyeccion", dict(problema="tirones", combustible="diesel", testigo_motor="apagado", pierde_potencia="si", filtro_viejo="no")),
    ("averia_electronica", dict(problema="testigo", testigo_cual="motor", testigo_motor="fijo")),
    ("bujias_bobinas", dict(problema="testigo", testigo_cual="motor", testigo_motor="parpadea", combustible="gasolina")),
    ("presion_aceite", dict(problema="testigo", testigo_cual="aceite", baja_aceite="no")),
    ("alternador", dict(problema="testigo", testigo_cual="bateria", luces_debiles="si")),
    ("fuga_frenos", dict(problema="frenos", pedal_esponjoso="si", nivel_freno_bajo="si")),
    ("aire_frenos", dict(problema="frenos", pedal_esponjoso="si", nivel_freno_bajo="no")),
    ("pastillas", dict(problema="frenos", pedal_esponjoso="no", roce_metal="no", chirrido_freno="si")),
    ("discos", dict(problema="frenos", pedal_esponjoso="no", roce_metal="no", chirrido_freno="no", vibra_frenar="si")),
    ("equilibrado", dict(problema="ruedas", vibra_velocidad="si", vibra_frenar="no", se_desvia="no")),
    ("alineacion", dict(problema="ruedas", vibra_velocidad="no", se_desvia="si", desgaste_irregular="si")),
    ("homocinetica", dict(problema="ruedas", clac_girar="si")),
    ("rodamiento", dict(problema="ruedas", zumbido="si", zumbido_curva="si", desgaste_irregular="no")),
    ("neumaticos", dict(problema="ruedas", zumbido="si", zumbido_curva="no", desgaste_irregular="si")),
    ("direccion_asistida", dict(problema="ruedas", volante_duro="si")),
]


def responder(hechos, certeza=1.0):
    return {k: Respuesta(v, 1.0 if k == "problema" else certeza) for k, v in hechos.items()}


@pytest.mark.parametrize("esperado,hechos", CASOS, ids=[f"{i + 1:02}-{c[0]}" for i, c in enumerate(CASOS)])
def test_diagnostico_principal(esperado, hechos):
    diagnosticos = MOTOR.inferir(responder(hechos)).diagnosticos
    assert diagnosticos and diagnosticos[0][0] == esperado, diagnosticos


@pytest.mark.parametrize("problema", list(BASE.preguntas["problema"].opciones))
def test_sin_sintomas_no_inventa(problema):
    respuestas = {"problema": Respuesta(problema)}
    while (q := MOTOR.siguiente_pregunta(respuestas)) is not None:
        respuestas[q] = Respuesta("desconocido", 0.0)
    assert MOTOR.inferir(respuestas).diagnosticos == []


def test_menos_seguridad_da_menos_certeza():
    for _, hechos in CASOS:
        seguro = MOTOR.inferir(responder(hechos)).diagnosticos[0]
        dudoso = MOTOR.inferir(responder(hechos, 0.7)).certezas.get(seguro[0], 0)
        assert dudoso < seguro[1]


def test_consultas_aleatorias():
    """Toda consulta termina, es breve y mantiene las certezas dentro de rango."""
    azar = random.Random(7)
    alcanzados = set()
    for _ in range(3000):
        respuestas = {}
        while (q := MOTOR.siguiente_pregunta(respuestas)) is not None:
            opciones = list(BASE.preguntas[q].opciones)
            respuestas[q] = Respuesta(azar.choice(opciones), azar.choice([0.7, 1.0]))
            assert len(respuestas) <= 12
        r = MOTOR.inferir(respuestas)
        assert all(-1 <= fc <= 1 for fc in r.certezas.values())
        alcanzados |= {d for d, _ in r.diagnosticos}
    assert alcanzados == set(BASE.diagnosticos)


def test_las_preguntas_de_cada_caso_se_llegan_a_formular():
    """La consulta guiada pregunta por todos los hechos que usa el caso."""
    for esperado, hechos in CASOS:
        respuestas = {}
        while (q := MOTOR.siguiente_pregunta(respuestas)) is not None:
            respuestas[q] = Respuesta(hechos.get(q, "desconocido"), 1.0 if q in hechos else 0.0)
        assert set(hechos) <= set(respuestas), (esperado, set(hechos) - set(respuestas))
