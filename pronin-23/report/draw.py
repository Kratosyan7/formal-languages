"""Графы автоматов для отчётов Пронина Е.А. (нужен matplotlib).
Использует функции рисования из report/draw_diagrams.py в корне репозитория.
Запуск: python pronin-23/report/draw.py -> pronin-23/report/img/*.png
"""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "report"))

import draw_diagrams as dd  # noqa: E402
from draw_diagrams import FancyArrowPatch, FancyBboxPatch, plt  # noqa: E402

dd.OUT = os.path.join(HERE, "img")


def nfa_number():
    nodes = {"q0": (0, 0), "q1": (2.4, 0), "q2": (4.8, 0), "q3": (7.2, 0), "q4": (9.6, 0)}
    edges = [("q0", "q1", "–, ε", 0), ("q1", "q2", "d", 0), ("q2", "q3", ".", 0),
             ("q3", "q4", "d", 0)]
    loops = [("q2", "d", "up"), ("q4", "d", "up")]
    dd.automaton_figure("nfa_number.png", nodes, edges, loops, {"q2", "q4"}, "q0",
                        (9, 2.4), (-1.2, 10.4), (-0.8, 1.6))


def dfa_second_last():
    nodes = {"S0": (0, 0), "S1": (2.6, 1.3), "S2": (2.6, -1.3), "S3": (5.2, 0)}
    edges = [("S0", "S1", "1", 0.15), ("S1", "S2", "0", 0.15), ("S2", "S0", "0", 0.15),
             ("S2", "S1", "1", 0.15), ("S1", "S3", "1", 0.15), ("S3", "S2", "0", 0.15)]
    loops = [("S0", "0", "down"), ("S3", "1", "right")]
    dd.automaton_figure("dfa_second_last.png", nodes, edges, loops, {"S2", "S3"}, "S0",
                        (6.5, 4.2), (-1.4, 6.6), (-2.2, 2.2))


def dfa_ends_ab_min():
    nodes = {"K0": (0, 0), "K1": (2.6, 0), "K2": (5.2, 0)}
    edges = [("K0", "K1", "a", 0.2), ("K1", "K2", "b", 0.2), ("K2", "K1", "a", 0.2),
             ("K2", "K0", "b", -0.45)]
    loops = [("K0", "b", "up"), ("K1", "a", "up")]
    dd.automaton_figure("dfa_ends_ab_min.png", nodes, edges, loops, {"K2"}, "K0",
                        (6.5, 3.6), (-1.4, 6.0), (-2.2, 1.6))


def save(fig, ax, name, xlim, ylim):
    ax.set_xlim(*xlim)
    ax.set_ylim(*ylim)
    ax.set_aspect("equal")
    ax.axis("off")
    fig.savefig(os.path.join(dd.OUT, name), dpi=200, bbox_inches="tight")
    plt.close(fig)


def scanner():
    """Сканер ПР3: всё, кроме состояний числа (они на отдельном рисунке)."""
    nodes = {"H": (0, 0), "ID": (-4.2, 1.9), "COM": (-4.2, -1.9), "PT": (0, -3.2),
             "ЧИСЛО": (5.2, 0), "V": (3.4, 2.4), "ER": (5.2, -4.2)}
    boxes = {"ЧИСЛО": (0.75, 0.35)}
    fig, ax = plt.subplots(figsize=(11, 7))

    def edge(a, b, text, rad=0.0, off=(0, 0)):
        dd.draw_edge(ax, nodes[a], nodes[b], text, rad, boxes, a, b, 9, off)

    edge("H", "ID", "буква\nnew, add, gc", 0.22, (-0.85, 0.3))
    edge("ID", "H", "граница или «.»\nword", 0.22, (-0.3, -0.25))
    edge("H", "COM", "{\nnew, gc", 0.22, (-0.1, 0.15))
    edge("COM", "H", "}\ngc", 0.22, (0.1, -0.15))
    edge("H", "PT", "«.»\nnew, add, gc", 0.25, (-0.35, 0))
    edge("PT", "H", "не цифра\nsign", 0.25, (0.3, 0))
    edge("H", "ЧИСЛО", "цифра\nnew, add, gc", -0.2, (0.2, 0.1))
    edge("ЧИСЛО", "H", "граница\nint2 | int8 | int10 | int16 | real", -0.2, (0.2, -0.1))
    edge("PT", "ЧИСЛО", "цифра (сразу в FR)\nadd, gc", 0.2)
    edge("H", "V", "конец текста", 0)
    edge("COM", "ER", "конец текста", 0.35)
    edge("ЧИСЛО", "ER", "нет перехода")
    dd.draw_loop(ax, nodes["H"], "", "up", size=0.6)
    ax.text(0.05, 1.95, "пробел: gc\nперевод строки: eol, gc\nзнак , : ; ( ) [ ] ~  new, add, sign, gc",
            fontsize=9, ha="center", va="center")
    ax.text(0, 3.0, "Любой другой символ в H ведёт в ER", fontsize=9, ha="center", style="italic")
    dd.draw_loop(ax, nodes["ID"], "буква, цифра: add, gc", "up")
    dd.draw_loop(ax, nodes["COM"], "не }: gc", "left")
    for state, xy in nodes.items():
        if state in boxes:
            dd.draw_node(ax, xy, state, box=True, width=1.4)
        else:
            dd.draw_node(ax, xy, state, final=state in ("V", "ER"), start=False)
    save(fig, ax, "scanner.png", (-6.2, 6.6), (-5.4, 3.4))


def numbers():
    """Состояния числа. Общие переходы из D2, D8, D10 выходят из рамки."""
    nodes = {"D2": (0, 0), "D8": (2.2, 0), "D10": (4.4, 0),
             "S2": (0, 3.2), "S8": (2.2, 3.2), "S10": (4.4, 3.2), "HX": (7.6, 3.2), "S16": (10.4, 3.2),
             "EH": (7.6, 0), "EN": (10.4, 0),
             "PD": (0, -3.4), "FR": (2.5, -3.4), "EX": (5.0, -3.4), "XS": (7.6, -3.4), "XP": (10.4, -3.4)}
    fig, ax = plt.subplots(figsize=(13, 9))
    ax.add_patch(FancyBboxPatch((-1.35, -1.8), 7.0, 2.45, boxstyle="round,pad=0.05",
                                fc="#f4f4f4", ec="black", lw=1.0, ls="--"))

    def edge(a, b, text, rad=0.0, off=(0, 0)):
        dd.draw_edge(ax, nodes[a], nodes[b], text, rad, fs=9, offset=off)

    def from_frame(start, b, text):
        end = dd.border_point(nodes[b], start)
        ax.add_patch(FancyArrowPatch(start, end, arrowstyle="-|>", mutation_scale=13, lw=1.0, color="black"))
        ax.text((start[0] + end[0]) / 2, (start[1] + end[1]) / 2, text, ha="center", va="center",
                fontsize=9, bbox=dict(fc="white", ec="none", pad=0.6))

    edge("D2", "D8", "2–7")
    edge("D8", "D10", "8–9")
    edge("D2", "D10", "8–9", 0.7)
    edge("D2", "S2", "B", 0, (0, 0.3))
    edge("D2", "S8", "O", 0, (0, 0.3))
    edge("D8", "S8", "O", 0, (0, 0.3))
    from_frame((4.4, 0.7), "S10", "D")
    from_frame((5.7, 0.7), "HX", "A, C, F;\nB из D8, D10")
    from_frame((5.75, 0.0), "EH", "E")
    from_frame((0, -1.87), "PD", "«.»")
    edge("S10", "HX", "0–9, A–F")
    edge("S2", "HX", "0–9, A–F", -0.3)
    edge("HX", "S16", "H")
    edge("EH", "HX", "A–F")
    edge("EN", "HX", "A–F", 0, (0.2, -0.2))
    edge("EH", "EN", "0–9")
    edge("EH", "XS", "+, –")
    edge("PD", "FR", "0–9")
    edge("FR", "EX", "E")
    edge("EX", "XS", "+, –")
    edge("EX", "XP", "0–9", 0.3)
    edge("XS", "XP", "0–9")
    dd.draw_loop(ax, nodes["D2"], "0–1", "left")
    for state, label, side in (("HX", "0–9, A–F", "up"), ("EN", "0–9", "right"), ("FR", "0–9", "up"),
                               ("XP", "0–9", "right")):
        dd.draw_loop(ax, nodes[state], label, side)
    dd.draw_loop(ax, nodes["D8"], "0–7", "down", size=0.3)
    dd.draw_loop(ax, nodes["D10"], "0–9", "right", size=0.3)
    ax.text(12.0, 3.2, "в S16 по H также\nиз D2, D8, D10,\nS2, S10, EH, EN", fontsize=9, va="center", ha="center")
    ax.text(5.5, -1.6, "на границе: int10", fontsize=8, ha="right", style="italic")
    results = {"D2": "", "D8": "", "D10": "", "S2": "int2", "S8": "int8", "S10": "int10",
               "S16": "int16", "EN": "real", "FR": "real", "XP": "real"}
    for state, xy in nodes.items():
        dd.draw_node(ax, xy, state, final=state in results)
        if state in results:
            shift = 0.47 if state in ("S2", "S8", "S10") else -0.47
            ax.text(xy[0], xy[1] + shift, results[state], fontsize=8, ha="center", va="center", style="italic")
    save(fig, ax, "numbers.png", (-1.6, 13.2), (-4.9, 5.0))


if __name__ == "__main__":
    os.makedirs(dd.OUT, exist_ok=True)
    nfa_number()
    dfa_second_last()
    dfa_ends_ab_min()
    scanner()
    numbers()
    print("Рисунки сохранены в", dd.OUT)
