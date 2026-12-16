#!/usr/bin/env python3
"""Практическая работа №3. Лексический анализатор.
Пронин Е.А., ИКБО-41-25, вариант 23, задание 311311.

Сканер — конечный автомат, полностью заданный таблицей DIAGRAM:
    DIAGRAM[состояние][класс символа] = (новое состояние, действия)
Главный цикл только смотрит в таблицу и выполняет записанные в ней действия.

Каждая лексема получает код (n, k): n — таблица, k — номер строки в ней.
    1 — TW служебные слова, 2 — TL ограничители,
    3 — TN числа,           4 — TI идентификаторы

Запуск:
    python pr3.py tests/ok1_squares.txt   # лексемы и таблицы
    python pr3.py --dot                   # диаграмма для Graphviz
    python pr3.py --mermaid               # она же для Mermaid
"""

import sys
from dataclasses import dataclass

TW, TL, TN, TI = 1, 2, 3, 4
NEWLINE = "\\n"        # так в таблицах и на экране обозначен перевод строки

WORDS = ["program", "var", "begin", "end", "int", "float", "bool", "as",
         "if", "then", "else", "for", "to", "do", "while", "read", "write",
         "true", "false",
         "NE", "EQ", "LT", "LE", "GT", "GE",      # отношения
         "plus", "min", "or",                      # группа сложения
         "mult", "div", "and"]                     # группа умножения
SIGNS = [".", ",", ":", ";", "(", ")", "[", "]", "~", NEWLINE]


@dataclass
class Lexeme:
    n: int          # номер таблицы
    k: int          # номер в таблице
    text: str
    line: int


class LexError(Exception):
    def __init__(self, line, message):
        super().__init__(f"Строка {line}: лексическая ошибка: {message}")


# ---------- классы символов ----------

def symbol_class(ch):
    """Класс символа — столбец таблицы DIAGRAM ("" — конец текста)."""
    if ch == "":
        return "eof"
    if ch == "\n":
        return "nl"
    if ch in " \t\r":
        return "space"
    if ch in "01":
        return "0-1"
    if ch in "234567":
        return "2-7"
    if ch in "89":
        return "8-9"
    if ch in "BbDdEeOoHh":
        return ch.upper()
    if ch in "ACFacf":
        return "ACF"
    if "a" <= ch <= "z" or "A" <= ch <= "Z":
        return "letter"
    if ch in "+-":
        return "+-"
    if ch in ".{}":
        return ch
    if ch in SIGNS:
        return "sign"
    return "other"


DIGIT = ["0-1", "2-7", "8-9"]
HEX = DIGIT + ["B", "D", "E", "ACF"]     # 16-ричные цифры
LETTER = ["B", "D", "E", "O", "H", "ACF", "letter"]
# граница: на этих символах число заканчивается
STOP = ["space", "nl", "eof", "sign", "{", "}", "+-", "other"]

# ---------- диаграмма состояний с действиями ----------
# Действия: gc — следующий символ; new — начать лексему; add — символ в буфер;
# word — слово в TW или TI; sign — знак в TL; eol — перевод строки в TL;
# int2, int8, int10, int16, real — число в TN.

DIAGRAM = {}
EDGES = []       # те же переходы списком — для печати диаграммы


def edge(state, classes, target, actions=""):
    for cls in classes:
        DIAGRAM.setdefault(state, {})[cls] = (target, actions.split())
    EDGES.append((state, classes, target, actions))


# H — начало лексемы
edge("H", ["space"], "H", "gc")
edge("H", ["nl"], "H", "eol gc")
edge("H", LETTER, "ID", "new add gc")
edge("H", ["0-1"], "D2", "new add gc")
edge("H", ["2-7"], "D8", "new add gc")
edge("H", ["8-9"], "D10", "new add gc")
edge("H", ["."], "PT", "new add gc")
edge("H", ["{"], "COM", "new gc")
edge("H", ["sign"], "H", "new add sign gc")
edge("H", ["eof"], "V")
# ID — слово, COM — комментарий, PT — точка (конец программы или число .5)
edge("ID", LETTER + DIGIT, "ID", "add gc")
edge("ID", STOP + ["."], "H", "word")
edge("COM", [c for c in LETTER + DIGIT + STOP + ["."]
             if c not in ("}", "eof")], "COM", "gc")
edge("COM", ["}"], "H", "gc")
edge("PT", DIGIT, "FR", "add gc")
edge("PT", LETTER + STOP + ["."], "H", "sign")
# D2, D8, D10 — прочитаны цифры: только 0-1, только 0-7, любые
edge("D2", ["0-1"], "D2", "add gc")
edge("D2", ["2-7"], "D8", "add gc")
edge("D2", ["8-9"], "D10", "add gc")
edge("D2", ["B"], "S2", "add gc")
edge("D8", ["0-1", "2-7"], "D8", "add gc")
edge("D8", ["8-9"], "D10", "add gc")
edge("D8", ["B"], "HX", "add gc")
edge("D10", DIGIT, "D10", "add gc")
edge("D10", ["B"], "HX", "add gc")
for digits in ("D2", "D8", "D10"):
    if digits != "D10":
        edge(digits, ["O"], "S8", "add gc")
    edge(digits, ["D"], "S10", "add gc")
    edge(digits, ["E"], "EH", "add gc")
    edge(digits, ["ACF"], "HX", "add gc")
    edge(digits, ["H"], "S16", "add gc")
    edge(digits, ["."], "PD", "add gc")
    edge(digits, STOP, "H", "int10")
# S2, S8, S10, S16 — прочитан суффикс; B и D бывают и 16-ричными цифрами
edge("S2", HEX, "HX", "add gc")
edge("S2", ["H"], "S16", "add gc")
edge("S2", STOP, "H", "int2")
edge("S8", STOP, "H", "int8")
edge("S10", HEX, "HX", "add gc")
edge("S10", ["H"], "S16", "add gc")
edge("S10", STOP, "H", "int10")
edge("S16", STOP, "H", "int16")
# HX — число может быть только 16-ричным, ждём H
edge("HX", HEX, "HX", "add gc")
edge("HX", ["H"], "S16", "add gc")
# EH — после цифр стоит E: порядок или 16-ричная цифра; EN — E и цифры
edge("EH", DIGIT, "EN", "add gc")
edge("EH", ["+-"], "XS", "add gc")
edge("EH", ["B", "D", "E", "ACF"], "HX", "add gc")
edge("EH", ["H"], "S16", "add gc")
edge("EN", DIGIT, "EN", "add gc")
edge("EN", ["B", "D", "E", "ACF"], "HX", "add gc")
edge("EN", ["H"], "S16", "add gc")
edge("EN", STOP, "H", "real")
# PD — точка после цифр, FR — дробная часть, EX, XS, XP — порядок
edge("PD", DIGIT, "FR", "add gc")
edge("FR", DIGIT, "FR", "add gc")
edge("FR", ["E"], "EX", "add gc")
edge("FR", STOP, "H", "real")
edge("EX", ["+-"], "XS", "add gc")
edge("EX", DIGIT, "XP", "add gc")
edge("XS", DIGIT, "XP", "add gc")
edge("XP", DIGIT, "XP", "add gc")
edge("XP", STOP, "H", "real")

# Чего не хватило числу, если из состояния нет перехода
NUMBER_HINTS = {
    "HX": "16-ричное число заканчивается буквой H, "
          "а в двоичном допустимы только 0 и 1",
    "S8": "после суффикса O число должно закончиться",
    "S16": "после суффикса H число должно закончиться",
    "PD": "после точки нужна цифра",
    "EH": "после E нужен порядок",
    "EX": "после E нужен порядок",
    "XS": "после знака порядка нужна цифра",
}


# ---------- сканер ----------

class Lexer:
    def __init__(self, text):
        self.text = text
        self.pos = 0
        self.line = 1
        self.buffer = ""
        self.first_line = 1       # строка, где началась лексема
        self.words = {w: k for k, w in enumerate(WORDS, 1)}
        self.signs = {s: k for k, s in enumerate(SIGNS, 1)}
        self.numbers = {}         # запись числа -> (номер, тип, значение)
        self.names = {}           # идентификатор -> номер
        self.lexemes = []

    @property
    def ch(self):
        return self.text[self.pos:self.pos + 1]

    def run(self):
        """Работа автомата: от H до V строго по таблице."""
        state = "H"
        while state != "V":
            step = DIAGRAM[state].get(symbol_class(self.ch))
            if step is None:
                self.fail(state)
            state, actions = step
            for action in actions:
                getattr(self, "do_" + action)()
        return self.lexemes

    # --- действия диаграммы ---

    def do_gc(self):
        if self.ch == "\n":
            self.line += 1
        self.pos += 1

    def do_new(self):
        self.buffer = ""
        self.first_line = self.line

    def do_add(self):
        self.buffer += self.ch

    def do_word(self):
        if self.buffer in self.words:
            self.emit(TW, self.words[self.buffer])
        else:
            k = self.names.setdefault(self.buffer, len(self.names) + 1)
            self.emit(TI, k)

    def do_sign(self):
        self.emit(TL, self.signs[self.buffer])

    def do_eol(self):
        """Несколько переводов строки подряд дают одну лексему."""
        if self.lexemes and self.lexemes[-1].text != NEWLINE:
            self.do_new()
            self.buffer = NEWLINE
            self.do_sign()

    def do_int2(self):
        self.number("int", int(self.buffer[:-1], 2))

    def do_int8(self):
        self.number("int", int(self.buffer[:-1], 8))

    def do_int10(self):
        self.number("int", int(self.buffer.rstrip("Dd")))

    def do_int16(self):
        self.number("int", int(self.buffer[:-1], 16))

    def do_real(self):
        self.number("float", float(self.buffer))

    def number(self, kind, value):
        if self.buffer not in self.numbers:
            self.numbers[self.buffer] = (len(self.numbers) + 1, kind, value)
        self.emit(TN, self.numbers[self.buffer][0])

    def emit(self, n, k):
        self.lexemes.append(Lexeme(n, k, self.buffer, self.first_line))

    def fail(self, state):
        """Состояние ER: перехода нет."""
        if state == "H":
            raise LexError(self.line,
                           f"символ '{self.ch}' не входит в алфавит языка")
        if state == "COM":
            raise LexError(self.first_line,
                           "комментарий открыт '{', но не закрыт '}'")
        # дочитать неверное число целиком, чтобы показать его в сообщении
        while self.ch.isalnum() or self.ch == ".":
            self.do_add()
            self.do_gc()
        hint = NUMBER_HINTS.get(state, "лишний символ в числе")
        raise LexError(self.first_line,
                       f"неверное число '{self.buffer}': {hint}")


# ---------- печать ----------

def print_lexemes(lexemes):
    by_line = {}
    for lx in lexemes:
        item = f"{lx.text}({lx.n},{lx.k})"
        by_line.setdefault(lx.line, []).append(item)
    for line, items in by_line.items():
        print(f"{line:>4} | {' '.join(items)}")


def numbered(table):
    return "  ".join(f"{k}-{text}" for text, k in table.items())


def print_tables(lexer):
    print("\nTW (1), служебные слова: " + numbered(lexer.words))
    print("\nTL (2), ограничители: " + numbered(lexer.signs))
    print("\nTN (3), числа:")
    for text, (k, kind, value) in lexer.numbers.items():
        print(f"{k:>4} | {text:<8} | {kind:<5} | {value}")
    print("\nTI (4), идентификаторы: " + numbered(lexer.names))


def edge_label(classes, actions):
    names = " ".join(classes)
    groups = ((LETTER + DIGIT, "буква, цифра"), (LETTER, "буква"),
              (HEX, "16-ричная цифра"), (DIGIT, "цифра"),
              (STOP + ["."], "граница или ."), (STOP, "граница"))
    for group, short in groups:
        if list(classes) == group:
            names = short
    if len(classes) > 11 and "буква" not in names:
        names = "не цифра" if "0-1" not in classes else "не }"
    return f"{names} / {actions.replace(' ', ', ')}" if actions else names


def print_diagram(mermaid):
    """Диаграмма печатается из той же таблицы, по которой работает сканер."""
    if mermaid:
        print("stateDiagram-v2\n    direction LR\n    [*] --> H")
    else:
        print("digraph Lexer {\n    rankdir=LR;\n    node [shape=circle];\n"
              "    V [shape=doublecircle];")
    for state, classes, target, actions in EDGES:
        label = edge_label(classes, actions)
        if mermaid:
            for ch in ":{}":   # служебные знаки Mermaid
                label = label.replace(ch, f"#{ord(ch)};")
            print(f"    {state} --> {target}: {label}")
        else:
            print(f'    {state} -> {target} [label="{label}"];')
    print("    V --> [*]" if mermaid else "}")


def main():
    if len(sys.argv) != 2:
        sys.exit("Запуск: python pr3.py файл | --dot | --mermaid")
    if sys.argv[1] in ("--dot", "--mermaid"):
        print_diagram(sys.argv[1] == "--mermaid")
        return
    with open(sys.argv[1], encoding="utf-8") as file:
        lexer = Lexer(file.read())
    try:
        lexer.run()
    except LexError as error:
        print(error)
        sys.exit(1)
    print(f"Найдено лексем: {len(lexer.lexemes)}\n")
    print_lexemes(lexer.lexemes)
    print_tables(lexer)


if __name__ == "__main__":
    main()
