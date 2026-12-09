#!/usr/bin/env python3
"""ПР1. Преобразование НКА в ДКА методом построения подмножеств.

Запуск:
    python pr1.py examples/nfa1.txt              # НКА из файла
    python pr1.py                                # НКА с клавиатуры (конец ввода: end)
    python pr1.py examples/nfa1.txt --save d.txt # сохранить ДКА для pr2.py
    python pr1.py examples/nfa1.txt --check 8    # сверить НКА и ДКА на всех словах длины <= 8

Формат описания автомата (одна запись на строку, после # — комментарий):
    states:   p0 p1 p2        # все состояния
    alphabet: a b c           # входные символы
    start:    p0              # одно начальное состояние
    final:    p2              # конечные состояния (через пробел)
    p0 a -> p0 p1             # переход: состояние, символ -> множество состояний
    p1 b -> -                 # "-" — пустое множество (можно не писать вовсе)
"""

import argparse
import itertools
import string
import sys
from collections import deque

EMPTY_SET = "∅"
HEADER_KEYS = ("states", "alphabet", "start", "final")


class AutomatonError(Exception):
    """Ошибка в описании автомата."""


# ---------- Чтение автомата ----------

def parse_header(key, items, automaton, line_no):
    """Заполняет один из разделов states/alphabet/start/final."""
    if key in automaton:
        raise AutomatonError(f"строка {line_no}: раздел '{key}' задан повторно")
    if not items and key != "final":
        raise AutomatonError(f"строка {line_no}: раздел '{key}' пуст")
    if len(set(items)) != len(items):
        raise AutomatonError(f"строка {line_no}: в разделе '{key}' есть повторы")
    if key == "start":
        if len(items) != 1:
            raise AutomatonError(f"строка {line_no}: начальное состояние должно быть одно")
        automaton[key] = items[0]
    else:
        automaton[key] = items


def parse_transition(line, automaton, line_no):
    """Разбирает строку вида 'q a -> r s' и добавляет переходы."""
    if "states" not in automaton or "alphabet" not in automaton:
        raise AutomatonError(f"строка {line_no}: переходы задаются после states и alphabet")
    left, right = line.split("->", 1)
    left_parts = left.split()
    if len(left_parts) != 2:
        raise AutomatonError(f"строка {line_no}: ожидалось 'состояние символ -> ...'")
    source, symbol = left_parts
    targets = right.split()
    if targets == ["-"]:
        targets = []
    if source not in automaton["states"]:
        raise AutomatonError(f"строка {line_no}: неизвестное состояние '{source}'")
    if symbol not in automaton["alphabet"]:
        raise AutomatonError(f"строка {line_no}: символ '{symbol}' не входит в алфавит")
    for target in targets:
        if target not in automaton["states"]:
            raise AutomatonError(f"строка {line_no}: неизвестное состояние '{target}'")
    automaton["delta"].setdefault((source, symbol), set()).update(targets)


def parse_automaton(lines):
    """Строит автомат по строкам текста. Возвращает словарь с ключами
    states, alphabet, start, final, delta; delta[(q, a)] — множество состояний."""
    automaton = {"delta": {}}
    for line_no, raw_line in enumerate(lines, start=1):
        line = raw_line.split("#", 1)[0].strip()
        if not line:
            continue
        if "->" in line:
            parse_transition(line, automaton, line_no)
            continue
        if ":" not in line:
            raise AutomatonError(f"строка {line_no}: непонятная запись '{line}'")
        key, value = line.split(":", 1)
        key = key.strip().lower()
        if key not in HEADER_KEYS:
            raise AutomatonError(f"строка {line_no}: неизвестный раздел '{key}'")
        parse_header(key, value.split(), automaton, line_no)

    for key in HEADER_KEYS:
        if key not in automaton:
            raise AutomatonError(f"не задан раздел '{key}'")
    if automaton["start"] not in automaton["states"]:
        raise AutomatonError(f"начальное состояние '{automaton['start']}' не описано в states")
    for state in automaton["final"]:
        if state not in automaton["states"]:
            raise AutomatonError(f"конечное состояние '{state}' не описано в states")
    return automaton


def read_lines(path):
    """Читает описание из файла или с клавиатуры (до строки 'end')."""
    if path:
        with open(path, encoding="utf-8") as file:
            return file.read().splitlines()
    print("Введите автомат построчно (формат — см. python pr1.py -h), в конце — end:")
    lines = []
    for line in sys.stdin:
        if line.strip().lower() == "end":
            break
        lines.append(line)
    return lines


# ---------- Построение ДКА ----------

def state_name(index):
    """Имя состояния ДКА по порядковому номеру: A, B, ..., Z, A1, B1, ..."""
    letter = string.ascii_uppercase[index % 26]
    return letter if index < 26 else f"{letter}{index // 26}"


def move(nfa, subset, symbol):
    """Множество состояний НКА, куда можно попасть из subset по символу."""
    result = set()
    for state in subset:
        result |= nfa["delta"].get((state, symbol), set())
    return frozenset(result)


def format_subset(nfa, subset):
    """Множество состояний НКА в виде {p0, p1} в порядке их описания."""
    if not subset:
        return EMPTY_SET
    ordered = [state for state in nfa["states"] if state in subset]
    return "{" + ", ".join(ordered) + "}"


def nfa_to_dfa(nfa, verbose=True):
    """Алгоритм построения подмножеств. Обходит только достижимые
    подмножества (очередь в ширину), каждому даёт имя A, B, C, ..."""
    start_subset = frozenset([nfa["start"]])
    names = {start_subset: state_name(0)}     # подмножество -> имя
    queue = deque([start_subset])
    delta = {}
    step = 0
    while queue:
        subset = queue.popleft()
        step += 1
        if verbose:
            print(f"Шаг {step}. Обрабатываем {names[subset]} = {format_subset(nfa, subset)}")
        for symbol in nfa["alphabet"]:
            target = move(nfa, subset, symbol)
            is_new = target not in names
            if is_new:
                names[target] = state_name(len(names))
                queue.append(target)
            delta[(names[subset], symbol)] = names[target]
            if verbose:
                note = "  — новое состояние" if is_new else ""
                print(f"    δ({names[subset]}, {symbol}) = {format_subset(nfa, target)}"
                      f" = {names[target]}{note}")

    nfa_finals = set(nfa["final"])
    return {
        "states": list(names.values()),
        "alphabet": list(nfa["alphabet"]),
        "start": names[start_subset],
        "final": [name for subset, name in names.items() if subset & nfa_finals],
        "delta": delta,
        "content": {name: format_subset(nfa, subset) for subset, name in names.items()},
    }


# ---------- Вывод ----------

def print_table(header, rows):
    """Печатает таблицу с выравниванием по ширине колонок."""
    widths = [max(len(str(row[i])) for row in [header] + rows) for i in range(len(header))]

    def line(cells):
        return "| " + " | ".join(str(c).ljust(w) for c, w in zip(cells, widths)) + " |"

    border = "+" + "+".join("-" * (w + 2) for w in widths) + "+"
    print(border)
    print(line(header))
    print(border)
    for row in rows:
        print(line(row))
    print(border)


def mark(automaton, state):
    """Пометки: → начальное, * конечное."""
    prefix = "→" if state == automaton["start"] else " "
    suffix = "*" if state in automaton["final"] else " "
    return f"{prefix}{state}{suffix}"


def print_nfa(nfa):
    """Таблица переходов НКА."""
    rows = []
    for state in nfa["states"]:
        cells = [format_subset(nfa, nfa["delta"].get((state, s), set())) for s in nfa["alphabet"]]
        rows.append([mark(nfa, state)] + cells)
    print_table(["НКА"] + nfa["alphabet"], rows)


def print_dfa(dfa):
    """Таблица переходов ДКА с составом каждого состояния."""
    rows = []
    for state in dfa["states"]:
        cells = [dfa["delta"][(state, s)] for s in dfa["alphabet"]]
        rows.append([mark(dfa, state), dfa["content"][state]] + cells)
    print_table(["ДКА", "состояния НКА"] + dfa["alphabet"], rows)
    print(f"Начальное: {dfa['start']}; конечные: {', '.join(dfa['final']) or EMPTY_SET}; "
          f"всего состояний: {len(dfa['states'])}")


def save_dfa(dfa, path):
    """Сохраняет ДКА в том же текстовом формате (его читает pr2.py)."""
    with open(path, "w", encoding="utf-8") as file:
        file.write("# ДКА, построенный pr1.py\n")
        for state in dfa["states"]:
            file.write(f"# {state} = {dfa['content'][state]}\n")
        file.write(f"states: {' '.join(dfa['states'])}\n")
        file.write(f"alphabet: {' '.join(dfa['alphabet'])}\n")
        file.write(f"start: {dfa['start']}\n")
        file.write(f"final: {' '.join(dfa['final'])}\n")
        for state in dfa["states"]:
            for symbol in dfa["alphabet"]:
                file.write(f"{state} {symbol} -> {dfa['delta'][(state, symbol)]}\n")


# ---------- Самопроверка ----------

def nfa_accepts(nfa, word):
    """Моделирование НКА: храним множество текущих состояний."""
    current = frozenset([nfa["start"]])
    for symbol in word:
        current = move(nfa, current, symbol)
    return bool(current & set(nfa["final"]))


def dfa_accepts(dfa, word):
    """Моделирование ДКА: одно текущее состояние."""
    state = dfa["start"]
    for symbol in word:
        state = dfa["delta"][(state, symbol)]
    return state in dfa["final"]


def check_equivalence(nfa, dfa, max_length):
    """Сравнивает ответы НКА и ДКА на всех словах длины <= max_length."""
    total = 0
    for length in range(max_length + 1):
        for word in itertools.product(nfa["alphabet"], repeat=length):
            total += 1
            if nfa_accepts(nfa, word) != dfa_accepts(dfa, word):
                print(f"Расхождение на слове '{''.join(word)}'")
                return False
    print(f"Проверка: НКА и ДКА одинаково отвечают на всех {total} словах длины <= {max_length}")
    return True


def main():
    parser = argparse.ArgumentParser(description="Преобразование НКА в ДКА (ПР1)")
    parser.add_argument("file", nargs="?", help="файл с описанием НКА (иначе ввод с клавиатуры)")
    parser.add_argument("--save", help="записать ДКА в файл (формат pr2.py)")
    parser.add_argument("--check", type=int, metavar="N", help="сверить НКА и ДКА на словах длины <= N")
    parser.add_argument("--quiet", action="store_true", help="не печатать шаги алгоритма")
    args = parser.parse_args()

    try:
        nfa = parse_automaton(read_lines(args.file))
    except (AutomatonError, OSError) as error:
        print(f"Ошибка во входных данных: {error}")
        sys.exit(1)

    print("Исходный НКА (→ начальное, * конечное):")
    print_nfa(nfa)
    if not args.quiet:
        print("\nПостроение подмножеств:")
    dfa = nfa_to_dfa(nfa, verbose=not args.quiet)
    print("\nПолученный ДКА:")
    print_dfa(dfa)
    if args.check is not None:
        check_equivalence(nfa, dfa, args.check)
    if args.save:
        save_dfa(dfa, args.save)
        print(f"ДКА записан в {args.save}")


if __name__ == "__main__":
    main()
