#!/usr/bin/env python3
"""ПР3. Лексический анализатор модельного языка (вариант 14, задание 221122).

Сканер — конечный автомат по диаграмме состояний с действиями:
переменная state хранит текущее состояние, на каждом шаге читается
один символ и выполняется переход. Регулярные выражения и split не используются.

Лексема кодируется парой (n, k): n — номер таблицы, k — номер в таблице (с 1).
    1 — TW (служебные слова), 2 — TL (ограничители), 3 — TN (числа), 4 — TI (идентификаторы).

Запуск:  python pr3.py program.txt
"""

import sys
from collections import namedtuple

TW, TL, TN, TI = 1, 2, 3, 4
TABLE_NAMES = {TW: "TW", TL: "TL", TN: "TN", TI: "TI"}

# Таблица служебных слов
KEYWORDS = ["begin", "end", "if", "else", "for", "to", "step", "next",
            "while", "readln", "writeln", "true", "false"]

# Таблица ограничителей: скобки программы, разделители, операции, типы
DELIMITERS = ["{", "}", ";", ",", ":", ":=", "(", ")",
              "+", "-", "||", "*", "/", "&&", "!",
              "!=", "==", "<", "<=", ">", ">=", "%", "$"]

EOF = "\0"  # признак конца текста

Token = namedtuple("Token", "table index text line")


class LexicalError(Exception):
    """Лексическая ошибка с номером строки."""

    def __init__(self, line, message):
        super().__init__(f"Лексическая ошибка (строка {line}): {message}")
        self.line = line


# ---------- Классы символов (без регулярных выражений) ----------

def is_letter(ch):
    return "a" <= ch <= "z" or "A" <= ch <= "Z"


def is_digit(ch):
    return "0" <= ch <= "9"


def is_space(ch):
    return ch in (" ", "\t", "\n", "\r")


def number_class(ch):
    """Класс символа для автомата распознавания чисел."""
    if ch in ("0", "1"):
        return "01"
    if "2" <= ch <= "7":
        return "27"
    if ch in ("8", "9"):
        return "89"
    upper = ch.upper()
    if upper in ("B", "O", "D", "E", "H"):
        return upper
    if upper in ("A", "C", "F"):
        return "X"            # остальные шестнадцатеричные буквы
    if is_letter(ch):
        return "L"            # прочие буквы — в числе недопустимы
    if ch == ".":
        return "."
    if ch in ("+", "-"):
        return "S"            # знак порядка или граница числа
    return "END"              # любой другой символ — граница числа


# ---------- Автомат распознавания чисел ----------
# NUMBER_FSM[состояние][класс символа] -> следующее состояние.
# Пара ("finish", вид) — число закончилось, символ не поглощается.
# Отсутствие перехода — состояние ER (неверное число).
DIGITS = ("01", "27", "89")
HEX_LETTERS = ("B", "D", "E", "X")   # буквы, которые могут быть цифрами 16-ричного числа
BORDER = ("S", "END")                # символы, на которых число заканчивается


def row(*pairs):
    """Строка таблицы переходов из пар (классы символов, действие)."""
    result = {}
    for classes, action in pairs:
        for symbol_class in classes:
            result[symbol_class] = action
    return result


def finish(kind):
    return ("finish", kind)


NUMBER_FSM = {
    # только 0 и 1 — пока возможно любое число
    "N2": row((("01",), "N2"), (("27",), "N8"), (("89",), "N10"), (("B",), "NB"),
              (("O",), "NO"), (("D",), "ND"), (("E",), "NE"), (("H",), "NH"),
              (("X",), "N16"), ((".",), "P1"), (BORDER, finish("dec"))),
    # цифры 0..7 — уже не двоичное
    "N8": row((("01", "27"), "N8"), (("89",), "N10"), (("B", "X"), "N16"), (("O",), "NO"),
              (("D",), "ND"), (("E",), "NE"), (("H",), "NH"), ((".",), "P1"),
              (BORDER, finish("dec"))),
    # встретились 8 или 9 — не восьмеричное
    "N10": row((DIGITS, "N10"), (("B", "X"), "N16"), (("D",), "ND"), (("E",), "NE"),
               (("H",), "NH"), ((".",), "P1"), (BORDER, finish("dec"))),
    # ...B — двоичное, если дальше граница
    "NB": row((DIGITS + HEX_LETTERS, "N16"), (("H",), "NH"), (BORDER, finish("bin"))),
    # ...O — восьмеричное
    "NO": row((BORDER, finish("oct"))),
    # ...D — десятичное с суффиксом, если дальше граница
    "ND": row((DIGITS + HEX_LETTERS, "N16"), (("H",), "NH"), (BORDER, finish("decD"))),
    # шестнадцатеричные цифры — обязательно ждём H
    "N16": row((DIGITS + HEX_LETTERS, "N16"), (("H",), "NH")),
    # ...H — шестнадцатеричное
    "NH": row((BORDER, finish("hex"))),
    # цифры и E — порядок действительного или шестнадцатеричное
    "NE": row((DIGITS, "NED"), (HEX_LETTERS, "N16"), (("H",), "NH"), (("S",), "NES")),
    "NES": row((DIGITS, "NESD")),
    # цифры E цифры — действительное, но ещё может стать шестнадцатеричным
    "NED": row((DIGITS, "NED"), (HEX_LETTERS, "N16"), (("H",), "NH"), (BORDER, finish("real"))),
    "NESD": row((DIGITS, "NESD"), (BORDER, finish("real"))),
    # точка и дробная часть
    "P1": row((DIGITS, "P2")),
    "P2": row((DIGITS, "P2"), (("E",), "PE"), (BORDER, finish("real"))),
    "PE": row((DIGITS, "PED"), (("S",), "PES")),
    "PES": row((DIGITS, "PED")),
    "PED": row((DIGITS, "PED"), (BORDER, finish("real"))),
}


def number_value(text, kind):
    """Перевод числа в десятичную систему (translate / convert из методички)."""
    if kind == "bin":
        return int(text[:-1], 2), "%"
    if kind == "oct":
        return int(text[:-1], 8), "%"
    if kind == "hex":
        return int(text[:-1], 16), "%"
    if kind == "decD":
        return int(text[:-1]), "%"
    if kind == "dec":
        return int(text), "%"
    return float(text), "!"


# ---------- Таблицы лексем ----------

def new_tables():
    """TW и TL постоянные, TI и TN заполняются при анализе."""
    return {TW: list(KEYWORDS), TL: list(DELIMITERS), TI: [], TN: []}


def look(tables, table, text):
    """Номер лексемы в таблице (с 1) или 0, если её нет."""
    items = tables[table]
    for number, item in enumerate(items, start=1):
        if item == text:
            return number
    return 0


def put_identifier(tables, name):
    """Добавляет идентификатор в TI (если его там нет), возвращает номер."""
    number = look(tables, TI, name)
    if number == 0:
        tables[TI].append(name)
        number = len(tables[TI])
    return number


def put_number(tables, text, kind):
    """Добавляет число в TN. Одинаковые значения одного типа (10, 1010B, 0AH)
    хранятся одной записью."""
    value, num_type = number_value(text, kind)
    for number, entry in enumerate(tables[TN], start=1):
        if entry["value"] == value and entry["type"] == num_type:
            return number
    tables[TN].append({"text": text, "value": value, "type": num_type})
    return len(tables[TN])


# ---------- Сканер ----------

class Scanner:
    """Состояние автомата и действия диаграммы: gc, add, nill, out."""

    def __init__(self, text):
        self.text = text
        self.pos = 0
        self.line = 1
        self.ch = text[0] if text else EOF   # CH — текущий символ
        self.buffer = ""                      # S — буфер лексемы
        self.start_line = 1                   # строка начала лексемы / комментария
        self.tables = new_tables()
        self.tokens = []

    def gc(self):
        """Считать следующий символ в CH."""
        if self.ch == "\n":
            self.line += 1
        self.pos += 1
        self.ch = self.text[self.pos] if self.pos < len(self.text) else EOF

    def nill(self):
        self.buffer = ""
        self.start_line = self.line

    def add(self):
        self.buffer += self.ch

    def out(self, table, index, text):
        """Записать лексему (n, k) в выходную последовательность."""
        self.tokens.append(Token(table, index, text, self.start_line))

    def out_delimiter(self, text):
        self.out(TL, look(self.tables, TL, text), text)

    def error(self, message, line=None):
        raise LexicalError(line or self.line, message)


def state_h(sc):
    """H — начальное состояние: пропуск пробелов, выбор вида лексемы."""
    ch = sc.ch
    if is_space(ch):
        sc.gc()
        return "H"
    if ch == EOF:
        return "V"
    sc.nill()
    if is_letter(ch):
        sc.add(); sc.gc()
        return "ID"
    if ch in ("0", "1"):
        sc.add(); sc.gc()
        return "N2"
    if "2" <= ch <= "7":
        sc.add(); sc.gc()
        return "N8"
    if ch in ("8", "9"):
        sc.add(); sc.gc()
        return "N10"
    if ch == ".":
        sc.add(); sc.gc()
        return "P1"
    if ch == "/":
        sc.gc()
        return "C1"
    two_char_starts = {"<": "M1", ">": "M2", "!": "M3", "=": "M4", ":": "M5", "&": "M6", "|": "M7"}
    if ch in two_char_starts:
        sc.add(); sc.gc()
        return two_char_starts[ch]
    return "OG"


def state_id(sc):
    """ID — накопление идентификатора, затем поиск в TW, иначе запись в TI."""
    if is_letter(sc.ch) or is_digit(sc.ch):
        sc.add(); sc.gc()
        return "ID"
    number = look(sc.tables, TW, sc.buffer)
    if number:
        sc.out(TW, number, sc.buffer)
    else:
        sc.out(TI, put_identifier(sc.tables, sc.buffer), sc.buffer)
    return "H"


def state_number(sc, state):
    """NM — один шаг автомата распознавания чисел по таблице NUMBER_FSM."""
    action = NUMBER_FSM[state].get(number_class(sc.ch))
    if isinstance(action, tuple):                 # число закончилось
        kind = action[1]
        sc.out(TN, put_number(sc.tables, sc.buffer, kind), sc.buffer)
        return "H"
    if action is None:                            # ER: дочитываем «хвост» для сообщения
        while is_letter(sc.ch) or is_digit(sc.ch) or sc.ch == ".":
            sc.add(); sc.gc()
        hint = " (шестнадцатеричное число должно оканчиваться на H)" if state == "N16" else ""
        sc.error(f"неверное число '{sc.buffer}'{hint}", sc.start_line)
    sc.add(); sc.gc()
    return action


def state_c1(sc):
    """C1 — прочитан '/': начало комментария или операция деления."""
    if sc.ch == "*":
        sc.gc()
        return "C2"
    sc.out_delimiter("/")
    return "H"


def state_c2(sc):
    """C2 — внутри комментария /* ... */."""
    if sc.ch == EOF:
        sc.error("незакрытый комментарий /* ... */", sc.start_line)
    if sc.ch == "*":
        sc.gc()
        return "C3"
    sc.gc()
    return "C2"


def state_c3(sc):
    """C3 — внутри комментария после '*': ждём '/'."""
    if sc.ch == EOF:
        sc.error("незакрытый комментарий /* ... */", sc.start_line)
    if sc.ch == "/":
        sc.gc()
        return "H"
    if sc.ch == "*":
        sc.gc()
        return "C3"
    sc.gc()
    return "C2"


# Двухсимвольные ограничители: первый символ -> (второй символ, можно ли без второго)
TWO_CHAR = {
    "M1": ("<", "=", True), "M2": (">", "=", True), "M3": ("!", "=", True),
    "M4": ("=", "=", False), "M5": (":", "=", True), "M6": ("&", "&", False),
    "M7": ("|", "|", False),
}


def state_two_char(sc, state):
    """M1..M7 — ограничители из одного или двух символов (<=, :=, &&, ...)."""
    first, second, single_ok = TWO_CHAR[state]
    if sc.ch == second:
        sc.gc()
        sc.out_delimiter(first + second)
        return "H"
    if single_ok:
        sc.out_delimiter(first)
        return "H"
    if first == "=":
        sc.error("одиночный символ '=' (ожидалось '==' или ':=')")
    sc.error(f"одиночный символ '{first}' (ожидалось '{first}{second}')")


def state_og(sc):
    """OG — односимвольный ограничитель: ищем в TL, иначе ошибка."""
    number = look(sc.tables, TL, sc.ch)
    if number == 0:
        sc.error(f"недопустимый символ '{sc.ch}'")
    sc.out(TL, number, sc.ch)
    sc.gc()
    return "H"


def scan(text):
    """Главный цикл автомата: пока не V (выход) — переход по текущему символу.
    Возвращает (список лексем, таблицы). При ошибке — LexicalError (состояние ER)."""
    sc = Scanner(text)
    state = "H"
    while state != "V":
        if state == "H":
            state = state_h(sc)
        elif state == "ID":
            state = state_id(sc)
        elif state in NUMBER_FSM:
            state = state_number(sc, state)
        elif state == "C1":
            state = state_c1(sc)
        elif state == "C2":
            state = state_c2(sc)
        elif state == "C3":
            state = state_c3(sc)
        elif state in TWO_CHAR:
            state = state_two_char(sc, state)
        elif state == "OG":
            state = state_og(sc)
    return sc.tokens, sc.tables


# ---------- Вывод ----------

def format_number(entry):
    value = entry["value"]
    return f"{value:g}" if isinstance(value, float) else str(value)


def print_tables(tables):
    """Печать всех четырёх таблиц лексем."""
    print("Таблица служебных слов TW (1):")
    print("  " + "  ".join(f"{i}) {w}" for i, w in enumerate(tables[TW], 1)))
    print("Таблица ограничителей TL (2):")
    print("  " + "  ".join(f"{i}) {d}" for i, d in enumerate(tables[TL], 1)))
    print("Таблица чисел TN (3):")
    for i, entry in enumerate(tables[TN], 1):
        print(f"  {i}) {entry['text']:<10} значение {format_number(entry):<10} тип {entry['type']}")
    print("Таблица идентификаторов TI (4):")
    for i, name in enumerate(tables[TI], 1):
        print(f"  {i}) {name}")


def print_tokens(tokens):
    """Последовательность лексем (n, k), сгруппированная по строкам программы."""
    current_line = None
    parts = []
    for token in tokens:
        if token.line != current_line:
            if parts:
                print(f"  {current_line:>3}: " + " ".join(parts))
            current_line, parts = token.line, []
        parts.append(f"({token.table},{token.index})")
    if parts:
        print(f"  {current_line:>3}: " + " ".join(parts))


def main():
    if len(sys.argv) != 2:
        print("Использование: python pr3.py program.txt")
        sys.exit(2)
    with open(sys.argv[1], encoding="utf-8") as file:
        text = file.read()
    try:
        tokens, tables = scan(text)
    except LexicalError as error:
        print(error)
        sys.exit(1)
    print(f"Лексический анализ завершён: {len(tokens)} лексем.\n")
    print("Лексемы (строка: пары (n,k)):")
    print_tokens(tokens)
    print()
    print_tables(tables)


if __name__ == "__main__":
    main()
