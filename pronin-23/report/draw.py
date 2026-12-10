"""Графы автоматов для отчётов Пронина Е.А. (нужен matplotlib).
Использует функции рисования из report/draw_diagrams.py в корне репозитория.
Запуск: python pronin-23/report/draw.py -> pronin-23/report/img/*.png
"""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "report"))

import draw_diagrams as dd  # noqa: E402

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


if __name__ == "__main__":
    os.makedirs(dd.OUT, exist_ok=True)
    nfa_number()
    dfa_second_last()
    dfa_ends_ab_min()
    print("Рисунки сохранены в", dd.OUT)
