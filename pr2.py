#!/usr/bin/env python3
"""ПР2. Минимизация ДКА: удаление недостижимых состояний и
построение классов эквивалентности уточнением разбиения.

Запуск:
    python pr2.py examples/dfa1.txt             # ДКА из файла (формат как в pr1.py)
    python pr2.py                               # ввод с клавиатуры, в конце — end
    python pr2.py examples/dfa1.txt --check 8   # сверить исходный и минимальный ДКА

В каждой строке перехода справа ровно одно состояние: 'A a -> B'.
Если для пары (состояние, символ) перехода нет, добавляется ловушка TRAP.
"""

import argparse
import itertools
import sys
from collections import deque

from pr1 import AutomatonError, dfa_accepts, mark, parse_automaton, print_table, read_lines

TRAP = "TRAP"


# ---------- Подготовка ДКА ----------

def to_dfa(automaton):
    """Проверяет детерминированность и делает функцию переходов полной."""
    delta = {}
    for (state, symbol), targets in automaton["delta"].items():
        if len(targets) != 1:
            raise AutomatonError(f"переход ({state}, {symbol}) ведёт в {len(targets)} состояний — "
                                 "это не ДКА")
        delta[(state, symbol)] = next(iter(targets))
    states = list(automaton["states"])
    missing = [(q, a) for q in states for a in automaton["alphabet"] if (q, a) not in delta]
    if missing:
        print(f"Функция переходов неполная ({len(missing)} пар) — добавлено состояние {TRAP}")
        states.append(TRAP)
        for symbol in automaton["alphabet"]:
            delta[(TRAP, symbol)] = TRAP
        for pair in missing:
            delta[pair] = TRAP
    return {"states": states, "alphabet": list(automaton["alphabet"]),
            "start": automaton["start"], "final": list(automaton["final"]), "delta": delta}


def reachable_states(dfa):
    """Обход в ширину от начального состояния."""
    seen = {dfa["start"]}
    queue = deque([dfa["start"]])
    while queue:
        state = queue.popleft()
        for symbol in dfa["alphabet"]:
            target = dfa["delta"][(state, symbol)]
            if target not in seen:
                seen.add(target)
                queue.append(target)
    return [state for state in dfa["states"] if state in seen]


def remove_unreachable(dfa):
    """Шаг 1: оставляет только достижимые состояния."""
    keep = reachable_states(dfa)
    removed = [state for state in dfa["states"] if state not in keep]
    print("Шаг 1. Достижимые состояния:", ", ".join(keep))
    print("        Удалены недостижимые:", ", ".join(removed) if removed else "нет")
    return {
        "states": keep,
        "alphabet": dfa["alphabet"],
        "start": dfa["start"],
        "final": [state for state in dfa["final"] if state in keep],
        "delta": {(q, a): t for (q, a), t in dfa["delta"].items() if q in keep},
    }


# ---------- Разбиение на классы эквивалентности ----------

def format_partition(partition):
    """Разбиение в виде {A, B} {C} ..."""
    return "  ".join("{" + ", ".join(group) + "}" for group in partition)


def class_index(partition):
    """Словарь: состояние -> номер его группы в разбиении."""
    return {state: number for number, group in enumerate(partition) for state in group}


def refine(dfa, partition):
    """Один шаг уточнения: состояния группы остаются вместе, только если
    по каждому символу переходят в одну и ту же группу (одинаковая «подпись»)."""
    index = class_index(partition)
    new_partition = []
    signatures = {}
    for group in partition:
        by_signature = {}
        for state in group:
            signature = tuple(index[dfa["delta"][(state, s)]] for s in dfa["alphabet"])
            by_signature.setdefault(signature, []).append(state)
            signatures[state] = signature
        new_partition.extend(by_signature.values())
    return new_partition, signatures


def print_signatures(dfa, partition, signatures):
    """Таблица: для каждого состояния — номера групп, куда ведут переходы."""
    rows = []
    for number, group in enumerate(partition):
        for state in group:
            rows.append([state, f"P{number}"] + [f"P{n}" for n in signatures[state]])
    print_table(["состояние", "группа"] + dfa["alphabet"], rows)


def equivalence_classes(dfa):
    """Шаг 2: начинаем с {неконечные, конечные} и уточняем, пока разбиение меняется."""
    finals = [q for q in dfa["states"] if q in dfa["final"]]
    others = [q for q in dfa["states"] if q not in dfa["final"]]
    partition = [group for group in (others, finals) if group]
    step = 0
    print(f"\nШаг 2. Начальное разбиение П0: {format_partition(partition)}")
    while True:
        step += 1
        new_partition, signatures = refine(dfa, partition)
        print(f"\nУточнение {step}: куда ведут переходы относительно П{step - 1}")
        print_signatures(dfa, partition, signatures)
        if len(new_partition) == len(partition):
            print(f"П{step} = П{step - 1}: разбиение не изменилось — классы найдены.")
            return partition
        partition = new_partition
        print(f"П{step}: {format_partition(partition)}")


def build_minimal(dfa, partition):
    """Строит минимальный ДКА: класс эквивалентности -> одно состояние.
    Имена q0, q1, ... выдаются в порядке обхода от начального класса."""
    index = class_index(partition)
    names = {}
    queue = deque([index[dfa["start"]]])
    names[index[dfa["start"]]] = "q0"
    while queue:
        number = queue.popleft()
        representative = partition[number][0]
        for symbol in dfa["alphabet"]:
            target = index[dfa["delta"][(representative, symbol)]]
            if target not in names:
                names[target] = f"q{len(names)}"
                queue.append(target)
    order = sorted(names, key=lambda n: int(names[n][1:]))
    delta = {}
    for number in order:
        representative = partition[number][0]
        for symbol in dfa["alphabet"]:
            delta[(names[number], symbol)] = names[index[dfa["delta"][(representative, symbol)]]]
    return {
        "states": [names[n] for n in order],
        "alphabet": dfa["alphabet"],
        "start": names[index[dfa["start"]]],
        "final": [names[n] for n in order if partition[n][0] in dfa["final"]],
        "delta": delta,
        "content": {names[n]: "{" + ", ".join(partition[n]) + "}" for n in order},
    }


# ---------- Вывод и проверка ----------

def print_dfa(dfa, title):
    """Таблица переходов ДКА (столбец «состав» — если есть)."""
    has_content = "content" in dfa
    rows = []
    for state in dfa["states"]:
        row = [mark(dfa, state)]
        if has_content:
            row.append(dfa["content"][state])
        rows.append(row + [dfa["delta"][(state, s)] for s in dfa["alphabet"]])
    header = [title] + (["класс"] if has_content else []) + dfa["alphabet"]
    print_table(header, rows)


def check_equivalence(first, second, max_length):
    """Сравнивает два ДКА на всех словах длины <= max_length."""
    total = 0
    for length in range(max_length + 1):
        for word in itertools.product(first["alphabet"], repeat=length):
            total += 1
            if dfa_accepts(first, word) != dfa_accepts(second, word):
                print(f"Расхождение на слове '{''.join(word)}'")
                return False
    print(f"Проверка: исходный и минимальный ДКА совпали на всех {total} словах длины <= {max_length}")
    return True


def main():
    parser = argparse.ArgumentParser(description="Минимизация ДКА (ПР2)")
    parser.add_argument("file", nargs="?", help="файл с описанием ДКА (иначе ввод с клавиатуры)")
    parser.add_argument("--check", type=int, metavar="N", help="сверить автоматы на словах длины <= N")
    args = parser.parse_args()

    try:
        dfa = to_dfa(parse_automaton(read_lines(args.file)))
    except (AutomatonError, OSError) as error:
        print(f"Ошибка во входных данных: {error}")
        sys.exit(1)

    print("Исходный ДКА (→ начальное, * конечное):")
    print_dfa(dfa, "ДКА")
    reachable = remove_unreachable(dfa)
    partition = equivalence_classes(reachable)
    minimal = build_minimal(reachable, partition)
    print("\nМинимальный ДКА:")
    print_dfa(minimal, "мин.")
    print(f"Состояний: было {len(dfa['states'])}, после удаления недостижимых "
          f"{len(reachable['states'])}, в минимальном {len(minimal['states'])}")
    if args.check is not None:
        check_equivalence(dfa, minimal, args.check)


if __name__ == "__main__":
    main()
