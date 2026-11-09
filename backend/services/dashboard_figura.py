"""
Dibuja el dashboard del alumno. Devuelve PNG.

Por qué se dibuja en el servidor
--------------------------------
El mismo dibujo lo consumen dos sitios: la pantalla del profesor y el PDF
imprimible. Hacerlo dos veces —una en el navegador y otra en reportlab— es
garantizar que antes o después digan cosas distintas, porque los criterios
cambian y nadie se acuerda de cambiarlos en los dos lados.

El precio es que no es interactivo. Lo que sí es parametrizable es lo único que
el profesor necesita tocar: el mínimo de alumnos para comparar con el grupo, que
viaja en los datos y cambia el dibujo.

Los cinco paneles, de arriba abajo:
  0  indicadores de actividad
  1  en qué falla y si está cambiando
  2  lo que falla frente a lo que practica
  3  tasa de error y longitud de cada redacción
  4  dónde está en su clase    5  en qué se diferencia de ella
"""

from __future__ import annotations

import io
import logging

import matplotlib
matplotlib.use("Agg")   # sin pantalla: esto corre en un servidor

import matplotlib.pyplot as plt          # noqa: E402
from matplotlib.patches import FancyBboxPatch  # noqa: E402

logger = logging.getLogger(__name__)

AZUL, NARANJA, VERDE, GRIS, ROJO = "#2F5C8A", "#C06A26", "#3F7D54", "#6E6E6E", "#B03030"
_FUENTE = {"font.size": 8, "axes.titlesize": 8.4, "axes.labelsize": 6.8,
           "xtick.labelsize": 6.4, "ytick.labelsize": 6.4,
           "axes.spines.top": False, "axes.spines.right": False,
           "axes.edgecolor": "#444444", "axes.linewidth": 0.8,
           "figure.facecolor": "white", "savefig.facecolor": "white"}


def _subtitulo(ax, texto: str) -> None:
    ax.text(0, 1.012, texto, transform=ax.transAxes, fontsize=6.0,
            color=GRIS, va="bottom", linespacing=1.45)


def _sin_datos(ax, titulo: str, motivo: str) -> None:
    """
    Un panel que no se puede dibujar dice por qué, en vez de quedarse vacío.

    Con marco y el texto partido a mano: un hueco en blanco en medio del informe
    se lee como que algo ha fallado, y lo que ha pasado es que no hay datos
    suficientes, que es distinto y hay que decirlo.
    """
    import textwrap

    ax.set_title(titulo, fontsize=8.4, loc="left", pad=10, fontweight="bold")
    ax.add_patch(FancyBboxPatch((0.02, 0.08), 0.96, 0.84,
                                boxstyle="round,pad=0.01,rounding_size=0.02",
                                transform=ax.transAxes, fc="#FAFAFA",
                                ec="#DDDDDD", lw=0.9, ls="--", zorder=0))
    ax.text(0.5, 0.5, "\n".join(textwrap.wrap(motivo, 42)),
            transform=ax.transAxes, fontsize=6.8, color=GRIS,
            ha="center", va="center", linespacing=1.6)
    ax.set_xticks([]); ax.set_yticks([])
    for lado in ("left", "bottom"):
        ax.spines[lado].set_visible(False)


def _panel_indicadores(ax, datos: dict) -> None:
    a = datos["actividad"]
    alumno, nivel = datos["alumno"], datos["alumno"]["nivel"]
    ax.axis("off"); ax.set_xlim(0, 10); ax.set_ylim(0, 10)
    ax.text(0, 11.6, alumno["nombre"], fontsize=11.5, fontweight="bold", va="top")
    tramo = ""
    if a.get("first_use_at") and a.get("last_use_at"):
        tramo = f"  ·  del {a['first_use_at'][:10]} al {a['last_use_at'][:10]}"
    salto = ""
    if nivel.get("primero"):
        salto = f"  ·  nivel estimado  {nivel['primero']} → {nivel['ultimo']}"
    ax.text(0, 8.6, f"{datos['curso']['nombre']}{tramo}{salto}",
            fontsize=7, color=GRIS, va="top")

    celdas = [
        (a.get("n_texts"), "redacciones"),
        (f"{a.get('n_words_written') or 0:,}".replace(",", "."), "palabras"),
        (a.get("n_questions"), "ejercicios"),
        (f"{a['exercise_accuracy_pct']:.0f} %" if a.get("exercise_accuracy_pct") is not None
         else "–", "aciertos"),
        (a.get("n_active_days"), "días activos"),
        (a.get("span_days"), "días de uso"),
    ]
    for i, (valor, etiqueta) in enumerate(celdas):
        x = i * 1.68
        ax.add_patch(FancyBboxPatch((x, 0.2), 1.5, 5.2,
                                    boxstyle="round,pad=0.05,rounding_size=0.12",
                                    fc="#F2F5F8", ec="#D4DCE4", lw=0.9))
        ax.text(x + 0.75, 3.9, "–" if valor is None else str(valor),
                fontsize=12, fontweight="bold", color=AZUL, ha="center")
        ax.text(x + 0.75, 1.3, etiqueta, fontsize=6.3, color=GRIS, ha="center")


def _panel_mejora(ax, mejora: dict) -> None:
    titulo = "1 · Mejora del alumno, por tipo de error"
    if not mejora.get("disponible"):
        return _sin_datos(ax, titulo, mejora.get("motivo") or "sin datos")
    clases = mejora["clases"]
    y = list(range(len(clases)))[::-1]
    h = 0.36
    prim = [c["primeras_tasa"] or 0 for c in clases]
    ult = [c["ultimas_tasa"] or 0 for c in clases]
    ax.barh([v + h / 2 for v in y], prim, h, color=AZUL, alpha=0.85,
            label=f"{mejora['n_primeras']} primeras redacciones")
    ax.barh([v - h / 2 for v in y], ult, h, color=NARANJA, alpha=0.9,
            label=f"{mejora['n_ultimas']} últimas redacciones")
    # Una barra de valor cero no se ve, y «cero errores» es justo lo que el
    # profesor quiere distinguir de «no hay dato». Se marca con un punto.
    tope = max(prim + ult) or 1
    for yy, v, c in zip(y, prim, clases):
        if v == 0:
            ax.plot([tope * 0.004], [yy + h / 2], marker="o", ms=2.8, color=AZUL)
        ax.text(v + tope * 0.03, yy + h / 2, str(c["primeras_n"]), va="center",
                fontsize=5.9, color=AZUL)
    for yy, v, c in zip(y, ult, clases):
        if v == 0:
            ax.plot([tope * 0.004], [yy - h / 2], marker="o", ms=2.8, color=NARANJA)
        ax.text(v + tope * 0.03, yy - h / 2, str(c["ultimas_n"]), va="center",
                fontsize=5.9, color=NARANJA)
    ax.set_yticks(y); ax.set_yticklabels([c["nombre"] for c in clases], fontsize=6.6)
    ax.set_xlabel("errores por 100 palabras")
    # Si alguna redacción se ha quedado fuera por no tener los errores uno a
    # uno, se dice aquí. Callarlo haría pasar por completo un panel que no lo
    # está, y el profesor no tendría forma de saberlo.
    fuera = mejora.get("n_sin_desglose") or 0
    aviso = ("" if not fuera else
             f"\nQuedan fuera {fuera} redacci{'ón' if fuera == 1 else 'ones'} "
             f"sin los errores registrados uno a uno.")
    # El título sube cuando el subtítulo pasa a tres líneas; si no, lo pisa.
    ax.set_title(titulo, fontsize=8.4, loc="left", pad=26 if not aviso else 34,
                 fontweight="bold")
    _subtitulo(ax, "barra más corta = menos errores ahora que al empezar.\n"
                   "La barra es la tasa; la cifra, cuántos errores fueron." + aviso)
    ax.legend(frameon=False, fontsize=6.2, loc="lower right", handlelength=1.1)
    ax.margins(x=0.16, y=0.04)


def _panel_reparto(ax, reparto: dict, con_etiquetas: bool = False) -> None:
    clases = reparto["clases"]
    y = list(range(len(clases)))[::-1]
    h = 0.36
    err = [c["errores_pct"] for c in clases]
    ej = [c["ejercicios_pct"] for c in clases]
    ax.barh([v + h / 2 for v in y], err, h, color="#8A8A8A", alpha=0.85,
            label="reparto de sus errores")
    ax.barh([v - h / 2 for v in y], ej, h, color=VERDE, alpha=0.9,
            label="reparto de sus ejercicios")
    # Una clase sin ningun ejercicio se marca: el hueco debe leerse como
    # «ninguno» y no como «falta el dato».
    for yy, c in zip(y, clases):
        if c["ejercicios"] == 0 and c["errores"] > 0:
            ax.plot([0.25], [yy - h / 2], marker="o", ms=3.2, color=ROJO, zorder=5)
    # Los nombres de clase viven en el panel 1, que esta a la izquierda. Si aquel
    # no se ha podido dibujar, este se queda sin ellos y es ilegible.
    ax.set_yticks(y)
    ax.set_yticklabels([c["nombre"] for c in clases] if con_etiquetas else [],
                       fontsize=6.6)
    ax.set_xlabel("% del total")
    ax.set_title("2 · Reparto de los ejercicios que recibe", fontsize=8.4,
                 loc="left", pad=26, fontweight="bold")
    _subtitulo(ax, "si el sistema acierta, las dos barras de cada fila se parecen.\n"
                   f"{reparto['ejercicios_con_clase']} de sus {reparto['ejercicios_total']}"
                   " ejercicios permiten saber qué practican.")
    ax.legend(frameon=False, fontsize=6.2, loc="lower right", handlelength=1.1)
    ax.margins(x=0.16, y=0.04)


def _panel_evolucion(ax, evolucion: list) -> None:
    titulo = "3 · Contexto: cada columna gris es lo larga que fue esa redacción"
    puntos = [p for p in evolucion if p.get("e100") is not None]
    if len(puntos) < 2:
        return _sin_datos(ax, titulo, "hacen falta al menos dos redacciones")
    x = [p["orden"] for p in puntos]
    e100 = [p["e100"] for p in puntos]
    palabras = [p["palabras"] or 0 for p in puntos]
    ax2 = ax.twinx()
    ax2.bar(x, palabras, 0.5, color=GRIS, alpha=0.20, zorder=0)
    for xx, p in zip(x, palabras):
        ax2.text(xx, p + max(palabras) * 0.05, str(p), ha="center",
                 fontsize=6.0, color=GRIS)
    ax2.set_ylim(0, max(palabras) * 2.15); ax2.set_yticks([])
    ax2.spines["right"].set_visible(False)
    ax.plot(x, e100, "o-", color=AZUL, lw=1.7, ms=5.5, zorder=3)
    for xx, v in zip(x, e100):
        ax.text(xx, v + max(e100) * 0.05, f"{v:.1f}", ha="center",
                fontsize=6.0, color=AZUL, zorder=3)
    ax.set_ylabel("errores por 100 palabras", color=AZUL)
    ax.tick_params(axis="y", labelcolor=AZUL)
    ax.set_xticks(x); ax.set_xlabel("redacción, en el orden en que las escribió")
    ax.set_ylim(0, max(e100) * 1.3)
    ax.set_zorder(ax2.get_zorder() + 1); ax.patch.set_visible(False)
    ax.set_title(titulo, fontsize=8.4, loc="left", pad=26, fontweight="bold")
    _subtitulo(ax, "la línea azul son los errores por 100 palabras; las columnas, "
                   "las palabras escritas.\nHay que mirarlos juntos: si la línea baja "
                   "mientras las columnas encogen, el alumno escribe menos y más fácil.")


def _panel_posicion(ax, grupo: dict) -> None:
    import random as _r

    titulo = "4 · Dónde está dentro de su clase"
    if not grupo.get("disponible"):
        return _sin_datos(ax, titulo, grupo.get("motivo") or "sin grupo con el que comparar")
    valores = grupo["e100_grupo"]
    mio = grupo["e100_alumno"]
    ax.axvspan(grupo["q1"], grupo["q3"], color="#D9E2EC", alpha=0.75, zorder=0)
    rnd = _r.Random(len(valores))       # jitter estable: el mismo dibujo siempre
    otros = [v for v in valores if v != mio] or valores
    ax.scatter(otros, [rnd.uniform(-0.3, 0.3) for _ in otros], s=26,
               color=GRIS, alpha=0.55, lw=0, zorder=2)
    ax.scatter([mio], [0], s=95, color=NARANJA, zorder=4, edgecolor="white", lw=1.1)
    ax.axvline(grupo["mediana"], color=AZUL, lw=1.3, ls="--", zorder=3)
    ax.annotate("este alumno", xy=(mio, 0.07), xytext=(mio, 0.52), fontsize=6.4,
                color=NARANJA, ha="center",
                arrowprops=dict(arrowstyle="->", color=NARANJA, lw=0.9))
    ax.text(grupo["mediana"], -0.60, f"mediana de la clase  {grupo['mediana']:.1f}",
            fontsize=6.2, color=AZUL, ha="center")
    ax.set_ylim(-0.78, 0.80); ax.set_yticks([])
    ax.set_xlabel("errores por 100 palabras en sus últimas redacciones")
    ax.set_title(titulo, fontsize=8.4, loc="left", pad=26, fontweight="bold")
    _subtitulo(ax, "cada punto gris es un compañero, sin nombre.\n"
                   f"{grupo['n_alumnos']} alumnos con tres redacciones o más; "
                   "la franja es la mitad central.")
    ax.spines["left"].set_visible(False)


def _panel_diferencia(ax, grupo: dict) -> None:
    titulo = "5 · En qué se diferencia de sus compañeros"
    filas = [c for c in grupo.get("por_clase", []) if c.get("diferencia") is not None]
    if not grupo.get("disponible") or not filas:
        return _sin_datos(ax, titulo, grupo.get("motivo") or "sin grupo con el que comparar")
    y = list(range(len(filas)))[::-1]
    dif = [c["diferencia"] for c in filas]
    # Por debajo de una decima de error por 100 palabras la diferencia es ruido:
    # se dibuja en gris para no pintar de rojo a un alumno que esta igual que su
    # clase. Y la etiqueta lleva un decimal mas cuando los dos numeros
    # redondearian al mismo, que si no se lee «0,3 vs 0,3» con una barra roja.
    IGUALES = 0.1
    colores = [GRIS if abs(v) < IGUALES else (ROJO if v > 0 else VERDE) for v in dif]
    ax.barh(y, dif, 0.55, color=colores, alpha=0.9)
    ax.axvline(0, color="#333333", lw=1.0)
    tope = max(abs(v) for v in dif) or 1
    for yy, c, color in zip(y, filas, colores):
        v = c["diferencia"]
        dec = 2 if round(c["alumno"], 1) == round(c["mediana_grupo"], 1) else 1
        ax.text(v + (tope * 0.05 if v >= 0 else -tope * 0.05), yy,
                f"{c['alumno']:.{dec}f} vs {c['mediana_grupo']:.{dec}f}", va="center",
                ha="left" if v >= 0 else "right", fontsize=5.9, color=color)
    ax.set_yticks(y); ax.set_yticklabels([c["nombre"] for c in filas], fontsize=6.6)
    ax.set_xlabel("diferencia con la mediana de la clase")
    ax.set_xlim(-tope * 1.9, tope * 1.9)
    ax.set_title(titulo, fontsize=8.4, loc="left", pad=26, fontweight="bold")
    _subtitulo(ax, "a la derecha, más errores que la clase; a la izquierda, menos.\n"
                   "«1,8 vs 2,1» = este alumno frente a la mediana.")
    ax.margins(y=0.08)
    ax.spines["left"].set_visible(False)


def dibujar(datos: dict, dpi: int = 150) -> bytes:
    """Los cinco paneles en una imagen. -> PNG en bytes."""
    with plt.rc_context(_FUENTE):
        fig = plt.figure(figsize=(8.3, 13.2))
        gs = fig.add_gridspec(4, 2, height_ratios=[0.62, 2.1, 1.25, 1.5],
                              hspace=0.58, wspace=0.26,
                              left=0.085, right=0.955, top=0.955, bottom=0.055)
        _panel_indicadores(fig.add_subplot(gs[0, :]), datos)
        _panel_mejora(fig.add_subplot(gs[1, 0]), datos["mejora"])
        _panel_reparto(fig.add_subplot(gs[1, 1]), datos["reparto"],
                       con_etiquetas=not datos["mejora"].get("disponible"))
        _panel_evolucion(fig.add_subplot(gs[2, :]), datos["evolucion"])
        _panel_posicion(fig.add_subplot(gs[3, 0]), datos["grupo"])
        _panel_diferencia(fig.add_subplot(gs[3, 1]), datos["grupo"])
        buf = io.BytesIO()
        fig.savefig(buf, format="png", dpi=dpi, bbox_inches="tight")
        plt.close(fig)
    return buf.getvalue()
