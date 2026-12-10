#!/usr/bin/env python3
"""Практическая работа №2. Минимизация ДКА.
Пронин Е.А., ИКБО-41-25.

ДКА задаётся такой же таблицей, как в pr1.py, но в каждой ячейке ровно одно
состояние (или '-', тогда переход ведёт в добавляемое состояние DEAD), eps запрещён.

Алгоритм:
  1) удалить недостижимые состояния (обход в глубину от начального);
  2) начать с разбиения {неконечные, конечные} и расщеплять группы:
     если состояния одной группы по некоторому символу уходят в разные
     группы, группа делится по этим «адресам». Каждое расщепление печатается;
  3) когда расщеплять нечего, каждая группа — одно состояние минимального ДКА.

Запуск:
    python pr2.py examples/dfa_ends_ab.txt
    python pr2.py examples/dfa_ends_ab.txt --test 8
    python pr2.py            (ввод таблицы с клавиатуры, пустая строка — конец)
"""

import argparse
import itertools
import sys

from pr1 import FiniteAutomaton, InputFormatError, label, print_grid, read_source

DEAD = "DEAD"


class TableDFA:
    """ДКА: delta[состояние][символ] = состояние."""

    def __init__(self, symbols, states, start, accepting, delta):
        self.symbols = symbols
        self.states = states
        self.start = start
        self.accepting = set(accepting)
        self.delta = delta

    @classmethod
    def from_automaton(cls, fa):
        """Проверка детерминированности; пустые ячейки ведут в DEAD."""
        if fa.has_eps:
            raise InputFormatError("в ДКА не может быть ε-переходов")
        delta, need_dead = {}, False
        for state in fa.order:
            delta[state] = {}
            for symbol in fa.symbols:
                targets = fa.targets(state, symbol)
                if len(targets) > 1:
                    raise InputFormatError(f"из {state} по '{symbol}' несколько переходов — это не ДКА")
                if targets:
                    delta[state][symbol] = next(iter(targets))
                else:
                    delta[state][symbol] = DEAD
                    need_dead = True
        states = list(fa.order)
        if need_dead:
            print(f"Есть пустые ячейки — добавлено состояние {DEAD} (все переходы в себя)")
            states.append(DEAD)
            delta[DEAD] = {symbol: DEAD for symbol in fa.symbols}
        return cls(fa.symbols, states, fa.start, fa.accepting, delta)

    def run(self, word):
        state = self.start
        for symbol in word:
            state = self.delta[state][symbol]
        return state in self.accepting


# ---------- шаг 1: недостижимые состояния ----------

def drop_unreachable(dfa):
    """Обход в глубину (стек) от начального состояния."""
    visited, stack, order = {dfa.start}, [dfa.start], []
    while stack:
        state = stack.pop()
        order.append(state)
        for symbol in reversed(dfa.symbols):
            nxt = dfa.delta[state][symbol]
            if nxt not in visited:
                visited.add(nxt)
                stack.append(nxt)
    print("Шаг 1. Порядок обхода из начального состояния:", " -> ".join(order))
    lost = [s for s in dfa.states if s not in visited]
    print("        Недостижимые (удаляются):", ", ".join(lost) if lost else "нет")
    kept = [s for s in dfa.states if s in visited]
    return TableDFA(dfa.symbols, kept, dfa.start, dfa.accepting & visited,
                    {s: dfa.delta[s] for s in kept})


# ---------- шаг 2: расщепление групп ----------

def show_groups(groups):
    return "  ".join(f"G{i}={{{', '.join(g)}}}" for i, g in enumerate(groups))


def find_split(dfa, groups):
    """Ищет группу и символ, по которому её состояния уходят в разные группы.
    Возвращает (номер группы, символ, {номер группы-адреса: [состояния]}) или None."""
    owner = {state: i for i, group in enumerate(groups) for state in group}
    for i, group in enumerate(groups):
        if len(group) < 2:
            continue
        for symbol in dfa.symbols:
            by_target = {}
            for state in group:
                by_target.setdefault(owner[dfa.delta[state][symbol]], []).append(state)
            if len(by_target) > 1:
                return i, symbol, by_target
    return None


def split_groups(dfa):
    finals = [s for s in dfa.states if s in dfa.accepting]
    others = [s for s in dfa.states if s not in dfa.accepting]
    groups = [g for g in (others, finals) if g]
    print("\nШаг 2. Исходное разбиение (неконечные / конечные):")
    print("   ", show_groups(groups))
    step = 0
    while True:
        found = find_split(dfa, groups)
        if found is None:
            print("Ни одну группу нельзя расщепить — разбиение окончательное.")
            return groups
        step += 1
        index, symbol, by_target = found
        parts = list(by_target.values())
        where = "; ".join(f"{{{', '.join(p)}}} -> G{t}" for t, p in by_target.items())
        print(f"Расщепление {step}: G{index} по символу '{symbol}': {where}")
        groups = groups[:index] + parts + groups[index + 1:]
        print("   ", show_groups(groups))


# ---------- шаг 3: минимальный автомат ----------

def assemble(dfa, groups):
    """Группа -> состояние K0, K1, ...; K0 — группа начального состояния."""
    groups = sorted(groups, key=lambda g: (dfa.start not in g, dfa.states.index(g[0])))
    owner = {state: f"K{i}" for i, group in enumerate(groups) for state in group}
    delta = {f"K{i}": {c: owner[dfa.delta[g[0]][c]] for c in dfa.symbols}
             for i, g in enumerate(groups)}
    accepting = {f"K{i}" for i, g in enumerate(groups) if g[0] in dfa.accepting}
    result = TableDFA(dfa.symbols, [f"K{i}" for i in range(len(groups))], owner[dfa.start],
                      accepting, delta)
    result.content = {f"K{i}": "{" + ", ".join(g) + "}" for i, g in enumerate(groups)}
    return result


def print_table(dfa, title, with_content=False):
    rows = []
    for state in dfa.states:
        row = [label(state, dfa.start, dfa.accepting)]
        if with_content:
            row.append(dfa.content[state])
        rows.append(row + [dfa.delta[state][c] for c in dfa.symbols])
    print_grid([title] + (["группа"] if with_content else []) + dfa.symbols, rows)


def compare(first, second, length):
    count = 0
    for size in range(length + 1):
        for word in itertools.product(first.symbols, repeat=size):
            count += 1
            if first.run(word) != second.run(word):
                print("Автоматы различаются на слове", "".join(word) or "ε")
                return
    print(f"Тест: на {count} словах длины до {length} исходный и минимальный ДКА совпали")


def main():
    ap = argparse.ArgumentParser(description="ПР2: минимизация ДКА")
    ap.add_argument("file", nargs="?", help="файл с таблицей ДКА")
    ap.add_argument("--test", type=int, metavar="N", help="сверить автоматы на словах длины <= N")
    args = ap.parse_args()
    try:
        dfa = TableDFA.from_automaton(FiniteAutomaton.from_lines(read_source(args.file)))
    except (InputFormatError, OSError) as error:
        print("Ошибка:", error)
        sys.exit(1)
    print("Исходный ДКА:")
    print_table(dfa, "ДКА")
    print()
    reachable = drop_unreachable(dfa)
    groups = split_groups(reachable)
    minimal = assemble(reachable, groups)
    print("\nМинимальный ДКА:")
    print_table(minimal, "мин.", with_content=True)
    print(f"Итого состояний: {len(dfa.states)} -> {len(reachable.states)} (без недостижимых) "
          f"-> {len(minimal.states)} (минимальный)")
    if args.test is not None:
        compare(dfa, minimal, args.test)


if __name__ == "__main__":
    main()
