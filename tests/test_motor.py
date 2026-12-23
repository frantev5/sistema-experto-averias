import pytest

from experto.base import (
    BaseConocimiento, Condicion, Diagnostico, ErrorConocimiento, Pregunta, Regla,
    BOOLEANOS, calcular_niveles, cargar, verificar,
)
from experto.explicacion import disparos_relevantes, motivo_pregunta
from experto.motor import Motor, Respuesta, combinar


def crear_base(reglas, preguntas=("a", "b"), intermedios=("m",), diagnosticos=("x",)):
    base = BaseConocimiento(
        preguntas={p: Pregunta(p, p, p, BOOLEANOS, booleana=True) for p in preguntas},
        intermedios={i: i for i in intermedios},
        diagnosticos={d: Diagnostico(d, d, "", "revisar", "") for d in diagnosticos},
        reglas=tuple(
            Regla(i, tuple(Condicion(k, (v,)) for k, v in si.items()), c, fc, "", ())
            for i, si, c, fc in reglas
        ),
        fuentes={},
    )
    verificar(base)
    base.niveles.update(calcular_niveles(base))
    return base


def test_formula_de_los_apuntes():
    """Tema 3.2, diapositiva 21: min(0,80; 1,00) x 0,90 = 0,72."""
    base = crear_base([("R1", {"a": "si", "b": "si"}, "x", 0.9)], intermedios=())
    r = Motor(base).inferir({"a": Respuesta("si", 0.8), "b": Respuesta("si", 1.0)})
    assert r.certezas["x"] == pytest.approx(0.72)


def test_combinacion_de_certezas():
    assert combinar(0.6, 0.5) == pytest.approx(0.8)
    assert combinar(-0.6, -0.5) == pytest.approx(-0.8)
    assert combinar(0.8, -0.5) == pytest.approx(0.6)
    assert combinar(0.3, 0.7) == pytest.approx(combinar(0.7, 0.3))


def test_encadena_y_espera_a_la_certeza_definitiva_del_intermedio():
    base = crear_base([
        ("R1", {"m": "si"}, "x", 0.9),
        ("R2", {"a": "si"}, "m", 0.5),
        ("R3", {"b": "si"}, "m", 0.6),
    ])
    r = Motor(base).inferir({"a": Respuesta("si"), "b": Respuesta("si")})
    assert [d.regla.id for d in r.traza][-1] == "R1"
    assert r.certezas["x"] == pytest.approx(0.8 * 0.9)


def test_no_lo_se_no_activa_reglas_ni_se_vuelve_a_preguntar():
    base = crear_base([("R1", {"a": "si", "b": "si"}, "x", 0.9)], intermedios=())
    motor = Motor(base)
    respuestas = {"a": Respuesta("desconocido", 0.0)}
    assert motor.inferir(respuestas).traza == []
    assert motor.siguiente_pregunta(respuestas) is None


def test_ciclo_de_inferencia_detectado():
    with pytest.raises(ErrorConocimiento, match="Ciclo"):
        crear_base([
            ("R1", {"m": "si", "a": "si"}, "n", 0.5),
            ("R2", {"n": "si", "b": "si"}, "m", 0.5),
            ("R3", {"m": "si"}, "x", 0.5),
        ], intermedios=("m", "n"))


@pytest.mark.parametrize("regla", [
    ("R2", {"inexistente": "si"}, "x", 0.5),
    ("R2", {"a": "quizas"}, "x", 0.5),
    ("R2", {"a": "si"}, "x", 1.5),
    ("R1", {"a": "no"}, "x", 0.5),
    ("R2", {"a": "si", "b": "si"}, "x", 0.5),
])
def test_base_incoherente_rechazada(regla):
    with pytest.raises(ErrorConocimiento):
        crear_base([("R1", {"a": "si", "b": "si"}, "x", 0.5), regla], intermedios=())


def test_explicacion_incluye_la_cadena_completa_y_nada_mas():
    base = cargar()
    r = Motor(base).inferir({
        "problema": Respuesta("no_arranca"), "motor_arranque": Respuesta("no_gira"),
        "sonido_arranque": Respuesta("nada"), "luces_debiles": Respuesta("si"),
        "testigo_bateria_previo": Respuesta("si"), "testigo_llave": Respuesta("si"),
    })
    usadas = {d.regla.id for d in disparos_relevantes(base, r, "alternador")}
    assert usadas == {"A01", "A04", "A08"}


def test_motivo_de_la_pregunta():
    motor = Motor(cargar())
    respuestas = {"problema": Respuesta("frenos")}
    assert "Pérdida de líquido de frenos" in motivo_pregunta(motor, respuestas, "pedal_esponjoso")
    assert "Fallo del alternador" not in motivo_pregunta(motor, respuestas, "pedal_esponjoso")
