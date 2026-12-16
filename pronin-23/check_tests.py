#!/usr/bin/env python3
"""Прогон tests/*.txt через pr4.py. Вид ожидаемого результата задан началом имени файла:
ok — программа корректна, lex / syn / sem — ошибка соответствующего вида.
Фактический вывод сохраняется в tests/results.log."""

import pathlib
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
EXPECTED = {"ok": "Программа корректна", "lex": "лексическая ошибка",
            "syn": "синтаксическая ошибка", "sem": "семантическая ошибка"}


def main():
    failed = 0
    with open(HERE / "tests" / "results.log", "w", encoding="utf-8") as log:
        for path in sorted((HERE / "tests").glob("*.txt")):
            command = ["pr4.py", f"tests/{path.name}"]
            result = subprocess.run([sys.executable, *command], cwd=HERE, capture_output=True, text=True)
            output = result.stdout + result.stderr
            passed = EXPECTED[path.name[:3].rstrip("0123456789")] in output
            failed += not passed
            log.write(f"$ python {' '.join(command)}\n{output}\n")
            print(f"{'верно  ' if passed else 'НЕВЕРНО'} {path.name:<22} {output.splitlines()[0]}")
    print("Все тесты дали ожидаемый результат" if not failed else f"Не совпало: {failed}")
    sys.exit(bool(failed))


if __name__ == "__main__":
    main()
