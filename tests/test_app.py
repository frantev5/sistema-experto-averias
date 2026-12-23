from pathlib import Path

from streamlit.testing.v1 import AppTest

APP = str(Path(__file__).resolve().parent.parent / "app.py")


def pulsar(at, texto):
    boton = next(b for b in at.button if b.label == texto)
    boton.click().run()
    assert not at.exception
    return at


def textos(at):
    return " ".join(e.value for e in [*at.subheader, *at.markdown, *at.error, *at.warning])


def test_consulta_completa_con_explicacion():
    at = AppTest.from_file(APP, default_timeout=20).run()
    for t in ["No arranca", "No gira", "Nada", "Sí", "Sí", "No", "Arranca, pero se para al poco", "No"]:
        pulsar(at, t)
    assert at.header[0].value == "Fallo del alternador"
    assert "No sigas circulando" in textos(at)
    assert "Regla A08" in textos(at)
    pulsar(at, "Empezar otra consulta")
    assert at.subheader[0].value == "Elige el problema principal"


def test_volver_y_terminar_antes():
    at = AppTest.from_file(APP, default_timeout=20).run()
    pulsar(at, "Frena mal o hace ruido al frenar")
    primera = at.header[0].value
    pulsar(at, "Sí")
    pulsar(at, "Ver diagnóstico ya")
    assert at.header[0].value == "Aire o agua en el circuito de frenos"
    pulsar(at, "Volver")
    pulsar(at, "Volver")
    assert at.header[0].value == primera


def test_todo_no_lo_se():
    at = AppTest.from_file(APP, default_timeout=20).run()
    pulsar(at, "Se calienta demasiado")
    while any(b.label == "No lo sé" for b in at.button):
        pulsar(at, "No lo sé")
    assert at.header[0].value == "No hay datos suficientes para un diagnóstico"


def test_cada_problema_tiene_su_foto():
    from experto.base import cargar

    carpeta = Path(APP).parent
    estilos = (carpeta / "estilos.css").read_text(encoding="utf-8")
    for problema in cargar().preguntas["problema"].opciones:
        assert (carpeta / "static" / f"{problema}.webp").exists()
        assert f"{problema}.webp" in estilos


def test_esquemas_del_razonamiento():
    from experto import esquema
    from experto.base import cargar
    from experto.motor import Motor, Respuesta

    motor = Motor(cargar())
    r = motor.inferir({
        "problema": Respuesta("frenos"), "pedal_esponjoso": Respuesta("si"),
        "nivel_freno_bajo": Respuesta("no"),
    })
    dot = esquema.razonamiento(motor.base, r, "aire_frenos")
    assert "Aire o agua" in dot and "F04" in dot and "F06" not in dot
    for problema in motor.base.preguntas["problema"].opciones:
        assert "->" in esquema.mapa(motor, problema)
