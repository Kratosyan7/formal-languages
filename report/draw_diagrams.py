"""Рисунки для отчёта: графы автоматов ПР1-ПР2 и диаграмма состояний лексера ПР3.
Нужен matplotlib (только для отчёта; сами pr1-pr4 — стандартная библиотека).
Запуск: python report/draw_diagrams.py  -> report/img/*.png
"""

import math
import os

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Arc, Circle, FancyArrowPatch, FancyBboxPatch

OUT = os.path.join(os.path.dirname(__file__), "img")
R = 0.32  # радиус вершины


def draw_node(ax, xy, name, final=False, start=False, box=False, width=1.0):
    x, y = xy
    if box:
        ax.add_patch(FancyBboxPatch((x - width / 2, y - 0.3), width, 0.6,
                                    boxstyle="round,pad=0.05", fc="white", ec="black", lw=1.3))
    else:
        ax.add_patch(Circle(xy, R, fc="white", ec="black", lw=1.3))
        if final:
            ax.add_patch(Circle(xy, R - 0.06, fc="none", ec="black", lw=1.0))
    ax.text(x, y, name, ha="center", va="center", fontsize=11, family="DejaVu Sans")
    if start:
        ax.add_patch(FancyArrowPatch((x - 1.0, y), (x - R, y), arrowstyle="-|>",
                                     mutation_scale=14, lw=1.2, color="black"))


def border_point(center, toward, box_half=None):
    """Точка на границе вершины в направлении toward."""
    (x1, y1), (x2, y2) = center, toward
    d = math.hypot(x2 - x1, y2 - y1) or 1
    if box_half:
        w, h = box_half
        t = min(w / (abs(x2 - x1) or 1e-9), h / (abs(y2 - y1) or 1e-9), 1.0)
        return x1 + (x2 - x1) * t, y1 + (y2 - y1) * t
    return x1 + (x2 - x1) * R / d, y1 + (y2 - y1) * R / d


def draw_edge(ax, p1, p2, label, rad=0.0, shapes=None, a="", b="", fs=9, offset=(0, 0)):
    shapes = shapes or {}
    s = border_point(p1, p2, shapes.get(a))
    e = border_point(p2, p1, shapes.get(b))
    ax.add_patch(FancyArrowPatch(s, e, arrowstyle="-|>", mutation_scale=13, lw=1.0,
                                 color="black", connectionstyle=f"arc3,rad={rad}"))
    dx, dy = e[0] - s[0], e[1] - s[1]
    mx = (s[0] + e[0]) / 2 + 0.5 * rad * dy + offset[0]
    my = (s[1] + e[1]) / 2 - 0.5 * rad * dx + offset[1]
    ax.text(mx, my, label, ha="center", va="center", fontsize=fs,
            bbox=dict(fc="white", ec="none", pad=0.6))


def draw_loop(ax, xy, label, direction="up", fs=9, size=0.5):
    """Петля над (под, слева, справа от) вершиной со стрелкой в конце дуги."""
    x, y = xy
    deg = {"up": 90, "down": 270, "left": 180, "right": 0}[direction]
    ang = math.radians(deg)
    r = size / 2
    d = R + r * 0.55
    cx, cy = x + d * math.cos(ang), y + d * math.sin(ang)
    ax.add_patch(Arc((cx, cy), size, size, theta1=deg - 125, theta2=deg + 125, lw=1.0))
    t = math.radians(deg + 125)
    ex, ey = cx + r * math.cos(t), cy + r * math.sin(t)
    tx, ty = -math.sin(t), math.cos(t)
    ax.add_patch(FancyArrowPatch((ex - 0.05 * tx, ey - 0.05 * ty), (ex, ey), arrowstyle="-|>",
                                 mutation_scale=11, lw=1.0, color="black"))
    lx, ly = x + (d + r + 0.3) * math.cos(ang), y + (d + r + 0.22) * math.sin(ang)
    ax.text(lx, ly, label, ha="center", va="center", fontsize=fs,
            bbox=dict(fc="white", ec="none", pad=0.5))


def automaton_figure(name, nodes, edges, loops, finals, start, size, xlim, ylim):
    fig, ax = plt.subplots(figsize=size)
    for a, b, label, rad in edges:
        draw_edge(ax, nodes[a], nodes[b], label, rad)
    for state, label, direction in loops:
        draw_loop(ax, nodes[state], label, direction)
    for state, xy in nodes.items():
        draw_node(ax, xy, state, final=state in finals, start=state == start)
    ax.set_xlim(*xlim)
    ax.set_ylim(*ylim)
    ax.set_aspect("equal")
    ax.axis("off")
    fig.savefig(os.path.join(OUT, name), dpi=200, bbox_inches="tight")
    plt.close(fig)


def nfa1():
    nodes = {"p0": (0, 0), "p1": (2.2, 1.0), "p2": (4.4, 1.0), "p3": (2.2, -1.0), "p4": (4.4, -1.0)}
    edges = [("p0", "p1", "a", 0), ("p1", "p2", "c", 0), ("p0", "p3", "b", 0), ("p3", "p4", "b", 0)]
    loops = [("p0", "a, b, c", "up"), ("p2", "a, b, c", "up")]
    automaton_figure("nfa1.png", nodes, edges, loops, {"p2", "p4"}, "p0", (6, 3.6), (-1.2, 5.2), (-1.6, 2.2))


def dfa1_min():
    nodes = {"q0": (0, 0), "q1": (2.4, 1.3), "q2": (2.4, -1.3), "q3": (4.8, 1.3), "q4": (4.8, -1.3)}
    edges = [("q0", "q1", "a", 0.15), ("q0", "q2", "b", 0.15), ("q2", "q0", "c", 0.15),
             ("q1", "q2", "b", 0.2), ("q2", "q1", "a", 0.2), ("q1", "q3", "c", 0),
             ("q2", "q4", "b", 0), ("q4", "q1", "a", 0.0), ("q4", "q0", "c", 0.45)]
    loops = [("q0", "c", "down"), ("q1", "a", "up"), ("q3", "a, b, c", "up"), ("q4", "b", "down")]
    automaton_figure("dfa1_min.png", nodes, edges, loops, {"q3", "q4"}, "q0", (6.5, 4.6), (-1.6, 5.8), (-2.9, 2.6))


def nfa2_dfa2():
    nodes = {"A": (0, 0), "B": (2.2, 0), "D": (4.4, 0), "E": (6.6, 0), "C": (3.3, -2.0)}
    edges = [("A", "B", "0", 0), ("B", "D", "1", 0), ("D", "E", "0", 0.3), ("E", "D", "1", 0.3),
             ("A", "C", "1", 0.15), ("D", "C", "1", 0), ("E", "C", "0", -0.15)]
    loops = [("B", "0", "up"), ("C", "0, 1", "down")]
    automaton_figure("dfa2.png", nodes, edges, loops, {"D"}, "A", (7, 3.6), (-1.2, 7.3), (-3.2, 1.2))


def lexer():
    """Диаграмма состояний с действиями лексического анализатора."""
    nodes = {"H": (0, 0), "V": (-6.5, 0), "ID": (-4.5, 3.6), "NM": (4.5, 3.6), "OG": (6.8, 0),
             "M1..M7": (4.5, -3.6), "C1": (-4.5, -3.6), "C2": (-4.5, -7.2), "C3": (-0.3, -7.2),
             "ER": (9.6, -7.2)}
    boxes = {"M1..M7": (0.75, 0.3), "NM": (0.45, 0.3)}
    fig, ax = plt.subplots(figsize=(13, 11))

    def edge(a, b, text, rad=0.0, off=(0, 0)):
        draw_edge(ax, nodes[a], nodes[b], text, rad, boxes, a, b, 9, off)

    edge("H", "ID", "буква\nnill, add, gc", 0.4, (0.2, -0.2))
    edge("ID", "H", "иное:\nlook(TW)≠0 → out(1,k),\nиначе put(TI), out(4,k)", 0.4, (-0.9, 0.2))
    edge("H", "NM", "цифра или «.»\nnill, add, gc", -0.4, (-0.2, -0.2))
    edge("NM", "H", "граница числа:\ntranslate / convert,\nput(TN), out(3,k)", -0.4, (0.9, 0.2))
    edge("NM", "ER", "нет перехода\n(неверное число)", -0.45, (0.4, 0))
    edge("H", "C1", "«/»\nnill, gc", -0.2, (0.3, 0.3))
    edge("C1", "H", "иное\nout(2, «/»)", -0.2, (-0.5, -0.3))
    edge("C1", "C2", "«*»  gc", 0)
    edge("C2", "C3", "«*»  gc", -0.2)
    edge("C3", "C2", "иное  gc", -0.2)
    edge("C3", "H", "«/»  gc", 0.0)
    edge("C3", "ER", "EOF в C2 или C3\n(незакрытый комментарий)", 0)
    edge("C2", "ER", "", 0.25)
    edge("H", "M1..M7", "< > ! = : & |\nnill, add, gc", 0.2, (-0.4, 0.2))
    edge("M1..M7", "H", "пара <= >= != == := && ||:\ngc, out(2,k);\nодин из < > ! : → out(2,k)",
         0.2, (0.9, 0.1))
    edge("M1..M7", "ER", "одиночные = & |", 0.15, (0.2, 0.2))
    edge("H", "OG", "иной символ\nnill, add", 0.12)
    edge("OG", "H", "look(TL)≠0\nout(2,k), gc", 0.12)
    edge("OG", "ER", "look(TL)=0\n(недопустимый\nсимвол)", 0.1, (0.7, 0))
    edge("H", "V", "EOF", 0)
    draw_loop(ax, nodes["H"], "пробел, таб, \\n\ngc", "up", fs=9)
    draw_loop(ax, nodes["ID"], "буква, цифра\nadd, gc", "up", fs=9)
    draw_loop(ax, nodes["C2"], "иное\ngc", "left", fs=9)
    draw_loop(ax, nodes["C3"], "«*»  gc", "down", fs=9)
    ax.text(nodes["NM"][0], nodes["NM"][1] + 0.9, "автомат чисел — отдельная\nтаблица переходов (add, gc)",
            fontsize=9, ha="center")
    for state, xy in nodes.items():
        if state in boxes:
            draw_node(ax, xy, state, box=True, width=boxes[state][0] * 2)
        else:
            draw_node(ax, xy, state, final=state in ("V", "ER"))
    ax.set_xlim(-7.3, 10.5)
    ax.set_ylim(-9.3, 5.0)
    ax.set_aspect("equal")
    ax.axis("off")
    fig.savefig(os.path.join(OUT, "lexer_fsm.png"), dpi=200, bbox_inches="tight")
    plt.close(fig)


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    nfa1()
    dfa1_min()
    nfa2_dfa2()
    lexer()
    print("Рисунки сохранены в", OUT)
