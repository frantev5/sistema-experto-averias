# Sistema experto de diagnóstico de averías

Consulta guiada que orienta sobre la avería de un turismo de gasolina o diésel y explica cómo ha llegado a la conclusión. Práctica 2 de Ingeniería del Conocimiento (UCAM).

No sustituye la revisión de un mecánico.

## Puesta en marcha

Probado con Python 3.13.

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\python -m streamlit run app.py
```

Pruebas:

```powershell
.\.venv\Scripts\python -m pip install -r requirements-dev.txt
.\.venv\Scripts\python -m pytest
```

## Partes

| Parte | Dónde | Qué hace |
|---|---|---|
| Base de conocimiento | `conocimiento/` | Hechos, conclusiones, reglas y fuentes, en JSON |
| Carga y verificación | `experto/base.py` | Lee el conocimiento y rechaza referencias rotas o ciclos |
| Motor de inferencia | `experto/motor.py` | Aplica las reglas y elige la siguiente pregunta |
| Módulo de explicación | `experto/explicacion.py`, `experto/esquema.py` | Hechos y reglas que han llevado a cada resultado, en texto y en esquema |
| Interfaz | `app.py`, `estilos.css`, `static/` | Consulta guiada en Streamlit |

## Cómo razona

1. Con cada respuesta, el motor aplica las reglas **hacia delante** hasta que no hay cambios.
2. Para decidir la siguiente pregunta mira **hacia atrás**: busca qué dato necesitan las reglas que aún pueden cumplirse.
3. La certeza que aporta una regla es la menor de sus condiciones multiplicada por la de la regla. Si varias reglas apoyan lo mismo, se combinan con la fórmula de MYCIN. Las reglas con certeza negativa restan apoyo.
4. Se muestran las averías con certeza de 0,3 o más. La certeza no es una probabilidad.

## Añadir una regla

En `conocimiento/reglas.json`:

```json
{"id": "G09", "si": {"problema": "ruedas", "zumbido": "si", "zumbido_curva": "no"},
 "entonces": "rodamiento", "fc": -0.3,
 "explicacion": "Si el zumbido no cambia en las curvas, el rodamiento es menos probable.",
 "fuentes": ["equipo"]}
```

No hay que tocar el motor. La base se verifica al arrancar.

## Límites conocidos

- Las reglas con fuente `equipo` salen de una entrevista a un miembro del equipo, no a un mecánico profesional. Está en `conocimiento/entrevista.md`.
- Los factores de certeza son estimaciones, no datos medidos.
- Los casos de prueba comprueban que el sistema es coherente con sus reglas, no su acierto con coches reales.

## Imágenes

Las fotos de `static/` están generadas con IA (GPT Image 2.6, en Higgsfield) y recrean un Aston Martin Vantage de 2018. No son fotos reales ni tienen relación con la marca. Se usaron como referencia estas fotos de Wikimedia Commons:

- [Frontal](https://commons.wikimedia.org/wiki/File:2018_Aston_Martin_Vantage_V8_Auto_2.jpg), [lateral](https://commons.wikimedia.org/wiki/File:2018_Aston_Martin_Vantage_V8_Auto_3.jpg) y [trasera](https://commons.wikimedia.org/wiki/File:2018_Aston_Martin_Vantage_V8_Auto_4.jpg), CC0.
- [Trasera](https://commons.wikimedia.org/wiki/File:2019_Aston_Martin_Vantage_V8_Automatic_4.0_Rear.jpg), [motor](https://commons.wikimedia.org/wiki/File:2018_Aston_Martin_Vantage_prototype_(Hong_Kong)_engine.jpg) e [interior](https://commons.wikimedia.org/wiki/File:2019_Aston_Martin_V8_Vantage_Interior_4.0.jpg), CC BY-SA 4.0.
