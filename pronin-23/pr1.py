#!/usr/bin/env python3
"""Практическая работа №1. Детерминизация НКА (допускаются ε-переходы).
Пронин Е.А., ИКБО-41-25.

Автомат задаётся таблицей переходов:

    alphabet: - d . eps          # столбцы таблицы; eps — пустой переход (необязателен)
    >q0 | q1 | -  | - | q1       # строка: [метки]состояние | ячейки по столбцам
    q1  | -  | q2 | - | -        # '>' — начальное, '*' — конечное (можно '>*q0')
    *q2 | -  | q2 | q3| -        # в ячейке состояния через запятую, '-' — пусто

Запуск:
    python pr1.py examples/nfa_number.txt              # из файла
    python pr1.py                                      # с клавиатуры, пустая строка — конец
    python pr1.py examples/nfa_number.txt -o dfa.txt   # сохранить ДКА для pr2.py
    python pr1.py examples/nfa_number.txt --test 6     # сверить НКА и ДКА на словах длины <= 6
"""

import argparse
import itertools
import sys

EPS_NAMES = ("eps", "ε")


class InputFormatError(Exception):
    """Ошибка в таблице автомата."""


class FiniteAutomaton:
    """Конечный автомат, заданный таблицей: table[состояние][символ] = множество состояний."""

    def __init__(self):
        self.symbols = []          # входной алфавит (без eps)
        self.has_eps = False
        self.order = []            # состояния в порядке строк таблицы
        self.table = {}
        self.start = None
        self.accepting = set()

    # ---------- чтение ----------

    @classmethod
    def from_lines(cls, lines):
        """Разбор текста таблицы. Ошибки сообщаются с номером строки."""
        fa = cls()
        columns = None
        pending = []               # (номер строки, состояние) — проверить ссылки после чтения
        for number, raw in enumerate(lines, start=1):
            text = raw.split("#")[0].strip()
            if not text:
                continue
            if text.lower().startswith("alphabet:"):
                columns = text.split(":", 1)[1].split()
                if not columns:
                    raise InputFormatError(f"строка {number}: пустой алфавит")
                fa.symbols = [c for c in columns if c not in EPS_NAMES]
                fa.has_eps = len(fa.symbols) != len(columns)
                continue
            if columns is None:
                raise InputFormatError(f"строка {number}: сначала нужна строка alphabet:")
            fa._add_row(text, columns, number, pending)
        if columns is None or not fa.order:
            raise InputFormatError("таблица пуста")
        if fa.start is None:
            raise InputFormatError("не отмечено начальное состояние (знак '>')")
        for number, state in pending:
            if state not in fa.table:
                raise InputFormatError(f"строка {number}: состояние '{state}' не описано строкой таблицы")
        return fa

    def _add_row(self, text, columns, number, pending):
        cells = [cell.strip() for cell in text.split("|")]
        if len(cells) != len(columns) + 1:
            raise InputFormatError(f"строка {number}: ожидалось {len(columns) + 1} ячеек, "
                                   f"а их {len(cells)}")
        head = cells[0]
        is_start = is_final = False
        while head[:1] in (">", "*"):
            is_start |= head[0] == ">"
            is_final |= head[0] == "*"
            head = head[1:].strip()
        if not head:
            raise InputFormatError(f"строка {number}: нет имени состояния")
        if head in self.table:
            raise InputFormatError(f"строка {number}: состояние '{head}' описано дважды")
        if is_start:
            if self.start is not None:
                raise InputFormatError(f"строка {number}: второе начальное состояние")
            self.start = head
        if is_final:
            self.accepting.add(head)
        self.order.append(head)
        self.table[head] = {}
        for column, cell in zip(columns, cells[1:]):
            key = "eps" if column in EPS_NAMES else column
            targets = set() if cell in ("-", "") else {t.strip() for t in cell.split(",")}
            targets.discard("")
            self.table[head][key] = targets
            pending.extend((number, t) for t in targets)

    # ---------- работа автомата ----------

    def targets(self, state, symbol):
        return self.table[state].get(symbol, set())

    def closure(self, states):
        """ε-замыкание: все состояния, достижимые из states только по ε (обход стеком)."""
        result = set(states)
        stack = list(states)
        while stack:
            state = stack.pop()
            for nxt in self.targets(state, "eps"):
                if nxt not in result:
                    result.add(nxt)
                    stack.append(nxt)
        return frozenset(result)

    def step(self, states, symbol):
        """Переход множества состояний по символу с последующим ε-замыканием."""
        moved = set()
        for state in states:
            moved |= self.targets(state, symbol)
        return self.closure(moved)

    def accepts(self, word):
        current = self.closure({self.start})
        for symbol in word:
            current = self.step(current, symbol)
        return bool(current & self.accepting)

    def show(self, subset):
        """Множество состояний в виде [q0 q1] в порядке строк таблицы."""
        return "[" + " ".join(s for s in self.order if s in subset) + "]" if subset else "∅"


class DeterministicAutomaton:
    """Результат детерминизации: состояния S0, S1, ... и их состав."""

    def __init__(self, symbols):
        self.symbols = symbols
        self.names = []            # S0, S1, ...
        self.content = {}          # имя -> текст множества НКА
        self.moves = {}            # имя -> {символ: имя}
        self.start = None
        self.accepting = set()

    def run(self, word):
        state = self.start
        for symbol in word:
            state = self.moves[state][symbol]
        return state in self.accepting


# ---------- алгоритм ----------

def determinize(nfa, verbose=True):
    """Построение подмножеств. Список found хранит подмножества в порядке
    обнаружения; указатель cursor идёт по нему, пока есть необработанные."""
    dfa = DeterministicAutomaton(nfa.symbols)
    first = nfa.closure({nfa.start})
    found = [first]
    number = {first: 0}
    if verbose and nfa.has_eps:
        print(f"ε-замыкание начального состояния: {nfa.show(first)}")
    cursor = 0
    while cursor < len(found):
        subset = found[cursor]
        name = f"S{cursor}"
        dfa.names.append(name)
        dfa.content[name] = nfa.show(subset)
        dfa.moves[name] = {}
        if verbose:
            print(f"{name} = {nfa.show(subset)}")
        for symbol in nfa.symbols:
            target = nfa.step(subset, symbol)
            fresh = target not in number
            if fresh:
                number[target] = len(found)
                found.append(target)
            dfa.moves[name][symbol] = f"S{number[target]}"
            if verbose:
                mark = "   (новое)" if fresh else ""
                print(f"    по '{symbol}' -> {nfa.show(target)} = S{number[target]}{mark}")
        cursor += 1
    dfa.start = "S0"
    dfa.accepting = {f"S{i}" for i, subset in enumerate(found) if subset & nfa.accepting}
    return dfa


# ---------- вывод ----------

def print_grid(header, rows):
    """Таблица в стиле Markdown с выравниванием столбцов."""
    widths = [max(len(str(r[i])) for r in [header] + rows) for i in range(len(header))]
    fmt = lambda row: "| " + " | ".join(str(c).ljust(w) for c, w in zip(row, widths)) + " |"
    print(fmt(header))
    print("|" + "|".join("-" * (w + 2) for w in widths) + "|")
    for row in rows:
        print(fmt(row))


def label(name, start, accepting):
    return (">" if name == start else "") + ("*" if name in accepting else "") + name


def print_nfa(nfa):
    columns = nfa.symbols + (["eps"] if nfa.has_eps else [])
    rows = [[label(s, nfa.start, nfa.accepting)] + [nfa.show(nfa.targets(s, c)) for c in columns]
            for s in nfa.order]
    print_grid(["НКА"] + columns, rows)


def print_dfa(dfa):
    rows = [[label(n, dfa.start, dfa.accepting), dfa.content[n]] + [dfa.moves[n][c] for c in dfa.symbols]
            for n in dfa.names]
    print_grid(["ДКА", "состав"] + dfa.symbols, rows)
    print(f"Состояний ДКА: {len(dfa.names)}; начальное S0; конечные: "
          f"{', '.join(n for n in dfa.names if n in dfa.accepting)}")


def save_table(dfa, path):
    """Запись ДКА в формате таблицы (его читает pr2.py)."""
    with open(path, "w", encoding="utf-8") as out:
        out.write("# ДКА, полученный pr1.py; в комментариях — состав состояний\n")
        for name in dfa.names:
            out.write(f"# {name} = {dfa.content[name]}\n")
        out.write("alphabet: " + " ".join(dfa.symbols) + "\n")
        for name in dfa.names:
            cells = [dfa.moves[name][c] for c in dfa.symbols]
            out.write(label(name, dfa.start, dfa.accepting) + " | " + " | ".join(cells) + "\n")


def compare(nfa, dfa, length):
    """Сравнение ответов НКА и ДКА на всех словах длины не больше length."""
    count = 0
    for size in range(length + 1):
        for word in itertools.product(nfa.symbols, repeat=size):
            count += 1
            if nfa.accepts(word) != dfa.run(word):
                print("Ответы различаются на слове", "".join(word) or "ε")
                return
    print(f"Тест: на {count} словах длины до {length} ответы НКА и ДКА совпали")


def read_source(path):
    """Строки из файла или с клавиатуры (до пустой строки)."""
    if path:
        with open(path, encoding="utf-8") as file:
            return file.read().splitlines()
    print("Введите таблицу автомата (первая строка — alphabet: ...), пустая строка — конец:")
    lines = []
    for line in sys.stdin:
        if not line.strip():
            break
        lines.append(line)
    return lines


def main():
    ap = argparse.ArgumentParser(description="ПР1: детерминизация НКА")
    ap.add_argument("file", nargs="?", help="файл с таблицей НКА")
    ap.add_argument("-o", "--output", help="сохранить ДКА в файл")
    ap.add_argument("--test", type=int, metavar="N", help="сверить автоматы на словах длины <= N")
    ap.add_argument("-q", "--quiet", action="store_true", help="без протокола построения")
    args = ap.parse_args()
    try:
        nfa = FiniteAutomaton.from_lines(read_source(args.file))
    except (InputFormatError, OSError) as error:
        print("Ошибка:", error)
        sys.exit(1)
    print("Таблица НКА ('>' — начальное, '*' — конечное):")
    print_nfa(nfa)
    print("\nПротокол построения ДКА:" if not args.quiet else "")
    dfa = determinize(nfa, verbose=not args.quiet)
    print("\nТаблица ДКА:")
    print_dfa(dfa)
    if args.test is not None:
        compare(nfa, dfa, args.test)
    if args.output:
        save_table(dfa, args.output)
        print("ДКА сохранён в", args.output)


if __name__ == "__main__":
    main()
