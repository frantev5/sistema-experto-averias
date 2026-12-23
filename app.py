"""Interfaz de la consulta guiada. Solo pregunta y muestra: razonar es cosa del motor."""

from pathlib import Path

import streamlit as st

from experto import esquema
from experto.base import cargar
from experto.explicacion import (
    describir_regla, disparos_relevantes, hechos_relevantes, motivo_pregunta, nivel_certeza,
)
from experto.motor import DESCONOCIDO, Motor, Respuesta

CREO_QUE_SI = 0.7
VEREDICTOS = {
    "parar": (st.error, ":material/do_not_disturb_on:", "No sigas circulando"),
    "pronto": (st.warning, ":material/build:", "Llévalo pronto al taller"),
    "revisar": (st.info, ":material/search:", "Revísalo cuando puedas"),
    "normal": (st.success, ":material/check_circle:", "No parece una avería"),
}

st.set_page_config(
    page_title="Diagnóstico de averías", page_icon=":material/car_repair:", layout="wide"
)
st.html(Path(__file__).parent / "estilos.css")


@st.cache_resource
def crear_motor() -> Motor:
    return Motor(cargar())


motor = crear_motor()
base = motor.base
estado = st.session_state
estado.setdefault("respuestas", {})
estado.setdefault("terminar", False)


def responder(variable: str, valor: str, certeza: float) -> None:
    estado.respuestas[variable] = Respuesta(valor, certeza)


def volver() -> None:
    if estado.terminar:
        estado.terminar = False
    else:
        estado.respuestas.popitem()


def terminar() -> None:
    estado.terminar = True


def reiniciar() -> None:
    estado.respuestas = {}
    estado.terminar = False


def porcentaje(fc: float) -> str:
    return f"{fc * 100:.0f}\u00a0%"


def texto_respuesta(variable: str, respuesta: Respuesta) -> str:
    pregunta = base.preguntas[variable]
    if respuesta.valor == DESCONOCIDO:
        return f"{pregunta.hecho}: no lo sé"
    duda = " (creo que sí)" if respuesta.certeza < 1 else ""
    return base.texto_hecho(variable, respuesta.valor) + duda


def opciones_de(pregunta) -> list[tuple[str, str, float]]:
    if pregunta.booleana:
        opciones = [("Sí", "si", 1.0), ("Creo que sí", "si", CREO_QUE_SI), ("No", "no", 1.0)]
    else:
        opciones = [(texto, valor, 1.0) for valor, texto in pregunta.opciones.items()]
    if pregunta.id != "problema":
        opciones.append(("No lo sé", DESCONOCIDO, 0.0))
    return opciones


def mostrar_respuestas() -> None:
    with st.expander(f"Tus respuestas ({len(estado.respuestas)})"):
        for variable, respuesta in estado.respuestas.items():
            st.markdown(f"- {texto_respuesta(variable, respuesta)}")


def mostrar_opciones(pregunta) -> None:
    for texto, valor, certeza in opciones_de(pregunta):
        st.button(
            texto, key=f"opcion-{pregunta.id}-{valor}-{certeza * 100:.0f}", width="stretch",
            on_click=responder, args=(pregunta.id, valor, certeza),
        )


def mostrar_portada() -> None:
    st.html(
        "<div class='portada'><div><h1>¿Qué le pasa a tu coche?</h1>"
        "<p>Elige lo que notas y responde a unas preguntas. "
        "Te diré qué avería puede ser y por qué.</p></div></div>"
    )
    st.subheader("Elige el problema principal")
    with st.container(key="problemas"):
        mostrar_opciones(base.preguntas["problema"])
    st.caption("Válido para turismos de gasolina y diésel. No cubre eléctricos ni híbridos.")


def mostrar_foto() -> None:
    problema = estado.respuestas["problema"].valor
    texto = base.preguntas["problema"].opciones[problema]
    st.html(
        f"<div class='foto' style=\"background-image:url('app/static/{problema}.webp')\">"
        f"<p>{texto}</p></div>"
    )


def mostrar_pregunta(variable: str) -> None:
    pregunta = base.preguntas[variable]
    st.header(pregunta.texto)
    if pregunta.ayuda:
        st.markdown(pregunta.ayuda)
    mostrar_opciones(pregunta)

    with st.expander("¿Por qué me lo preguntas?"):
        st.write("Tu respuesta ayuda a confirmar o descartar:")
        for nombre in motivo_pregunta(motor, estado.respuestas, variable):
            st.markdown(f"- {nombre}")
    mostrar_respuestas()
    with st.container(horizontal=True):
        st.button("Volver", icon=":material/arrow_back:", on_click=volver, type="tertiary")
        if len(estado.respuestas) > 1:
            st.button("Ver diagnóstico ya", on_click=terminar, type="tertiary")


def dibujar(dot: str, clave: str, alt: str) -> None:
    with st.container(key=f"esquema-{clave}"):
        st.graphviz_chart(dot, alt=alt)


def mostrar_porque(resultado, diagnostico: str) -> None:
    problema = texto_respuesta("problema", estado.respuestas["problema"])
    nombre = base.diagnosticos[diagnostico].nombre
    st.markdown("**El camino hasta la conclusión**")
    dibujar(
        esquema.razonamiento(base, resultado, diagnostico), diagnostico,
        f"Esquema de respuestas y reglas que llevan a: {nombre}",
    )
    st.caption(
        f"{problema}. De arriba abajo: tus respuestas, las reglas que activan (con su certeza) y la conclusión. "
        "La línea discontinua resta certeza."
    )
    st.markdown("**Lo que has contado y ha contado para el resultado**")
    for texto, certeza in hechos_relevantes(base, resultado, diagnostico):
        duda = f" (seguridad: {porcentaje(certeza)})" if certeza < 1 else ""
        st.markdown(f"- {texto}{duda}")

    st.markdown("**Razonamiento, paso a paso**")
    for n, d in enumerate(disparos_relevantes(base, resultado, diagnostico), 1):
        conclusion = base.texto_hecho(d.regla.conclusion)
        efecto = "sube" if d.fc_aportado > 0 else "baja"
        fuentes = ", ".join(
            f"[{f['titulo']}]({f['url']})" if f["url"] else f["titulo"]
            for f in (base.fuentes[c] for c in d.regla.fuentes)
        )
        st.markdown(
            f"{n}. {d.regla.explicacion}  \n"
            f"**{conclusion}** {efecto} de {porcentaje(d.fc_antes)} a {porcentaje(d.fc_despues)}.  \n"
            f"Regla {d.regla.id}. Fuente: {fuentes}"
        )


def mostrar_resultado() -> None:
    resultado = motor.inferir(estado.respuestas)
    if not resultado.diagnosticos:
        st.header("No hay datos suficientes para un diagnóstico")
        st.write(
            "Ninguna avería de las que conozco encaja con tus respuestas. "
            "Vuelve atrás si puedes aclarar algún «No lo sé». "
            "Si el problema sigue, consulta con un taller."
        )
    else:
        principal = resultado.diagnosticos[0][1]
        gravedades = [
            base.diagnosticos[d].gravedad
            for d, fc in resultado.diagnosticos if fc >= min(0.5, principal)
        ]
        gravedad = next(g for g in VEREDICTOS if g in gravedades)
        aviso, icono, texto = VEREDICTOS[gravedad]
        aviso(f"**{texto}**", icon=icono)

        for i, (clave, fc) in enumerate(resultado.diagnosticos):
            d = base.diagnosticos[clave]
            if i == 1:
                st.subheader("También podría ser", divider="gray")
            if i == 0:
                st.header(d.nombre)
            else:
                st.markdown(f"#### {d.nombre}")
            st.progress(fc, text=f"Certeza {nivel_certeza(fc)}: {porcentaje(fc)}")
            st.write(d.descripcion)
            st.markdown(f"**Qué hacer:** {d.accion}")
            with st.expander("¿Por qué?"):
                mostrar_porque(resultado, clave)

    st.divider()
    mostrar_respuestas()
    with st.container(horizontal=True):
        st.button("Empezar otra consulta", type="primary", on_click=reiniciar)
        st.button("Volver", icon=":material/arrow_back:", on_click=volver, type="tertiary")
    st.caption(
        "La certeza indica cuánto apoyan las reglas cada avería; no es una probabilidad. "
        "Esta orientación no sustituye la revisión de un mecánico."
    )


def mostrar_funcionamiento() -> None:
    st.header("Cómo llega a una avería")
    dibujar(
        esquema.funcionamiento(), "funcionamiento",
        "Las respuestas y las reglas entran en el motor, que da una avería y su explicación.",
    )
    st.markdown(
        "1. Respondes a una pregunta y el sistema guarda ese dato.\n"
        "2. El motor busca qué reglas se cumplen con lo que sabe y las aplica.\n"
        "3. Mira qué dato le falta a las reglas que aún pueden cumplirse y te lo pregunta.\n"
        "4. Cuando no queda nada útil que preguntar, ordena las averías por certeza y explica el porqué."
    )
    st.header("Mapa de reglas")
    st.write(
        "No es un árbol con un solo camino: un síntoma puede apuntar a varias averías, "
        "y una avería puede tener varios síntomas a favor."
    )
    opciones = base.preguntas["problema"].opciones
    problema = st.selectbox("Problema principal", list(opciones), format_func=opciones.get)
    dibujar(
        esquema.mapa(motor, problema), "mapa",
        f"Mapa de síntomas, deducciones y averías para: {opciones[problema]}",
    )
    st.caption(
        "Fondo gris: síntomas. Borde ámbar: deducciones intermedias. Fondo ámbar: averías. "
        "La línea discontinua resta certeza."
    )


def mostrar_conocimiento() -> None:
    con_fuente = sum(any(base.fuentes[f]["url"] for f in r.fuentes) for r in base.reglas)
    st.write(
        f"El sistema usa {len(base.preguntas)} hechos y {len(base.reglas)} reglas "
        f"para distinguir {len(base.diagnosticos)} averías. "
        f"{con_fuente} reglas tienen una fuente publicada; "
        f"las otras {len(base.reglas) - con_fuente} vienen de la experiencia del equipo, recogida en una entrevista."
    )
    st.dataframe(
        [
            {
                "Regla": r.id,
                "Contenido": describir_regla(base, r),
                "Certeza": r.fc,
                "Nivel": base.niveles[r.id],
                "Fuente": ", ".join(base.fuentes[f]["titulo"] for f in r.fuentes),
            }
            for r in base.reglas
        ],
        hide_index=True,
        height=620,
        row_height=76,
        column_config={"Contenido": st.column_config.TextColumn(width=520)},
    )


consulta, funcionamiento, conocimiento = st.tabs(["Consulta", "Cómo funciona", "Base de conocimiento"])
with consulta:
    if not estado.respuestas:
        mostrar_portada()
    else:
        siguiente = None if estado.terminar else motor.siguiente_pregunta(estado.respuestas)
        izquierda, derecha = st.columns([5, 7], gap="large")
        with izquierda:
            mostrar_foto()
        with derecha:
            if siguiente:
                mostrar_pregunta(siguiente)
            else:
                mostrar_resultado()
with funcionamiento:
    mostrar_funcionamiento()
with conocimiento:
    mostrar_conocimiento()
