#!/usr/bin/env python3
"""Прогон всех примеров ПР1-ПР4; фактический вывод пишется в tests/outputs.txt."""

import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))

RUNS = [
    ("ПР1, пример 1", ["pr1.py", "examples/nfa1.txt", "--check", "8"]),
    ("ПР1, пример 2", ["pr1.py", "examples/nfa2.txt", "--check", "10"]),
    ("ПР2, пример 1", ["pr2.py", "examples/dfa1.txt", "--check", "8"]),
    ("ПР2, пример 2", ["pr2.py", "examples/dfa2.txt", "--check", "8"]),
    ("ПР2, пример 3", ["pr2.py", "examples/dfa3.txt", "--check", "8"]),
    ("ПР3, лексемы программы 1", ["pr3.py", "tests/ok1_factorial.txt"]),
]


def run(args):
    result = subprocess.run([sys.executable] + args, cwd=HERE, capture_output=True, text=True)
    return result.stdout + result.stderr


def main():
    tests = sorted(name for name in os.listdir(os.path.join(HERE, "tests")) if name.endswith(".txt")
                   and name != "outputs.txt")
    runs = RUNS + [(f"ПР4, {name}", ["pr4.py", f"tests/{name}"]) for name in tests]
    with open(os.path.join(HERE, "tests", "outputs.txt"), "w", encoding="utf-8") as out:
        for title, args in runs:
            text = run(args)
            block = f"===== {title}: python {' '.join(args)}\n{text}\n"
            out.write(block)
            first = text.strip().splitlines()[-1] if text.strip() else ""
            print(f"{title:<40} {first[:90]}")
    print("\nПолный вывод: tests/outputs.txt")


if __name__ == "__main__":
    main()
