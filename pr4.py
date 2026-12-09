#!/usr/bin/env python3
"""ПР4. Синтаксический анализатор методом рекурсивного спуска
с семантическими проверками (вариант 14, задание 221122).

На вход — поток лексем из лексического анализатора pr3.py.
Одна процедура на каждый нетерминал грамматики.
Семантика:
  1) переменная описана ровно один раз;
  2) используются только описанные переменные;
  3) совместимость типов в выражениях и присваивании (стек типов,
     таблица двуместных операций), условие if/while — логического типа;
  4) переменная и границы цикла for — целого типа.

Запуск:  python pr4.py program.txt [--trace]
  --trace  — печатать содержимое стека типов при разборе выражений
"""

import sys

from pr3 import TI, TL, TN, TW, LexicalError, scan

TYPE_NAMES = {"%": "целый", "!": "действительный", "$": "логический"}
NUMERIC = ("%", "!")


def build_operation_table():
    """Таблица двуместных операций TOP: (операция, тип1, тип2) -> тип результата."""
    table = {}
    for op in ("+", "-", "*", "/"):
        table[(op, "%", "%")] = "%"
        for t1, t2 in (("%", "!"), ("!", "%"), ("!", "!")):
            table[(op, t1, t2)] = "!"
    for op in ("||", "&&"):
        table[(op, "$", "$")] = "$"
    for op in ("<", "<=", ">", ">=", "==", "!="):
        for t1 in NUMERIC:
            for t2 in NUMERIC:
                table[(op, t1, t2)] = "$"
    for op in ("==", "!="):
        table[(op, "$", "$")] = "$"
    return table


OPERATIONS = build_operation_table()

RELATIONS = ("!=", "==", "<", "<=", ">", ">=")
ADDITIONS = ("+", "-", "||")
MULTIPLICATIONS = ("*", "/", "&&")
TYPES = ("%", "!", "$")
STATEMENT_STARTS = ("begin", "if", "for", "while", "readln", "writeln")


class CompileError(Exception):
    """Ошибка разбора: kind — 'Синтаксическая' или 'Семантическая'."""

    def __init__(self, kind, line, message):
        super().__init__(f"{kind} ошибка (строка {line}): {message}")


class Parser:
    """Рекурсивный спуск; lex — текущая лексема (LEX), gl() — следующая."""

    def __init__(self, tokens, tables, trace=False):
        self.tokens = tokens
        self.tables = tables
        self.pos = 0
        self.lex = tokens[0] if tokens else None
        self.trace = trace
        self.stack = []        # стек для описаний и типов выражений
        # расширенная таблица идентификаторов (таблица 2.1 методички)
        self.ids = [{"name": name, "declared": False, "type": None} for name in tables[TI]]

    # ---------- работа с лексемами ----------

    def gl(self):
        """Считать следующую лексему."""
        self.pos += 1
        self.lex = self.tokens[self.pos] if self.pos < len(self.tokens) else None

    def peek(self):
        """Лексема после текущей (нужна, чтобы отличить описание от присваивания)."""
        nxt = self.pos + 1
        return self.tokens[nxt] if nxt < len(self.tokens) else None

    def eq(self, text):
        """Текущая лексема — служебное слово или ограничитель text?"""
        return self.lex is not None and self.lex.table in (TW, TL) and self.lex.text == text

    def is_id(self):
        return self.lex is not None and self.lex.table == TI

    def is_num(self):
        return self.lex is not None and self.lex.table == TN

    def line(self):
        if self.lex is not None:
            return self.lex.line
        return self.tokens[-1].line if self.tokens else 1

    def syntax_error(self, expected):
        got = f"'{self.lex.text}'" if self.lex is not None else "конец программы"
        raise CompileError("Синтаксическая", self.line(), f"ожидалось: {expected}; получено: {got}")

    def semantic_error(self, message, line=None):
        raise CompileError("Семантическая", line or self.line(), message)

    def expect(self, text, expected=None):
        """Проверить, что текущая лексема — text, и перейти к следующей."""
        if not self.eq(text):
            self.syntax_error(expected or f"'{text}'")
        self.gl()

    # ---------- стек (inst / outst) ----------

    def inst(self, item, note=""):
        self.stack.append(item)
        self.show_stack(f"inst({item}) {note}")

    def outst(self):
        item = self.stack.pop()
        self.show_stack(f"outst -> {item}")
        return item

    def show_stack(self, action):
        if self.trace:
            print(f"    {action:<28} стек: {' '.join(map(str, self.stack))}")

    # ---------- семантические процедуры ----------

    def dec(self, type_sign, line):
        """Достаёт номера идентификаторов до маркера 0 и отмечает их описанными."""
        while True:
            number = self.outst()
            if number == 0:
                break
            self.decid(number, type_sign, line)

    def decid(self, number, type_sign, line):
        entry = self.ids[number - 1]
        if entry["declared"]:
            self.semantic_error(f"переменная '{entry['name']}' описана повторно "
                                f"(ожидалось однократное описание)", line)
        entry["declared"] = True
        entry["type"] = type_sign

    def checkid(self):
        """Идентификатор должен быть описан; его тип кладётся в стек."""
        entry = self.ids[self.lex.index - 1]
        if not entry["declared"]:
            self.semantic_error(f"переменная '{entry['name']}' не описана "
                                f"(ожидалось описание до использования)")
        self.inst(entry["type"], entry["name"])
        return entry

    def checkop(self, line):
        """Снимает тип2, операцию, тип1 и кладёт тип результата по таблице TOP."""
        t2, op, t1 = self.outst(), self.outst(), self.outst()
        result = OPERATIONS.get((op, t1, t2))
        if result is None:
            self.semantic_error(f"операция '{op}' неприменима к типам {t1} и {t2}", line)
        self.inst(result, f"= {t1} {op} {t2}")

    def checknot(self, line):
        t = self.outst()
        if t != "$":
            self.semantic_error(f"операция '!' требует логический операнд ($), получен {t}", line)
        self.inst(t, "после !")

    def eqtype(self, target, line):
        """Совместимость в присваивании: типы равны или действительное := целое."""
        value = self.outst()
        variable = self.outst()
        if not (variable == value or (variable == "!" and value == "%")):
            self.semantic_error(f"несовместимые типы в присваивании '{target}': "
                                f"слева {variable}, справа {value} (ожидался тип {variable})", line)
        return variable

    def eqbool(self, construct, line):
        t = self.outst()
        if t != "$":
            self.semantic_error(f"условие в {construct} должно быть логическим ($), получен {t}", line)

    def eqint(self, what, line):
        t = self.outst()
        if t != "%":
            self.semantic_error(f"{what} цикла for должно быть целого типа (%), получен {t}", line)

    # ---------- процедуры грамматики ----------

    def program(self):
        """<программа> ::= "{" {/ (<описание> | <оператор>) ";" /} "}" """
        self.expect("{", "'{' (начало программы)")
        self.item()
        self.expect(";", "';' после описания или оператора")
        while not self.eq("}"):
            if self.lex is None:
                self.syntax_error("'}' (конец программы)")
            self.item()
            self.expect(";", "';' после описания или оператора")
        self.gl()
        if self.lex is not None:
            self.syntax_error("конец текста после '}'")

    def item(self):
        """Описание и присваивание начинаются с идентификатора — смотрим на лексему дальше."""
        following = self.peek()
        if self.is_id() and following is not None and following.text in (",", ":"):
            self.description()
        else:
            self.operator()

    def description(self):
        """<описание> ::= <идентификатор> {"," <идентификатор>} ":" <тип>"""
        line = self.line()
        self.id_list()
        self.expect(":", "':' перед типом")
        type_sign = self.data_type()
        self.dec(type_sign, line)

    def id_list(self):
        """Список идентификаторов; номера в TI кладутся в стек после маркера 0."""
        self.inst(0, "маркер")
        if not self.is_id():
            self.syntax_error("идентификатор")
        self.inst(self.lex.index, self.lex.text)
        self.gl()
        while self.eq(","):
            self.gl()
            if not self.is_id():
                self.syntax_error("идентификатор после ','")
            self.inst(self.lex.index, self.lex.text)
            self.gl()

    def data_type(self):
        """<тип> ::= % | ! | $"""
        for sign in TYPES:
            if self.eq(sign):
                self.gl()
                return sign
        self.syntax_error("тип: % (целый), ! (действительный) или $ (логический)")

    def operator(self):
        """<оператор> ::= <составной> | <присваивания> | <условный> |
        <фиксированного_цикла> | <условного_цикла> | <ввода> | <вывода>"""
        if self.eq("begin"):
            self.compound()
        elif self.is_id():
            self.assignment()
        elif self.eq("if"):
            self.conditional()
        elif self.eq("for"):
            self.for_loop()
        elif self.eq("while"):
            self.while_loop()
        elif self.eq("readln"):
            self.input_statement()
        elif self.eq("writeln"):
            self.output_statement()
        else:
            self.syntax_error("оператор (присваивание или " +
                              ", ".join(STATEMENT_STARTS) + ")")

    def compound(self):
        """<составной> ::= begin <оператор> {";" <оператор>} end"""
        self.expect("begin")
        self.operator()
        while self.eq(";"):
            self.gl()
            self.operator()
        self.expect("end", "';' или 'end'")

    def assignment(self):
        """<присваивания> ::= <идентификатор> ":=" <выражение>"""
        line = self.line()
        if not self.is_id():
            self.syntax_error("идентификатор")
        target = self.checkid()["name"]
        self.gl()
        self.expect(":=", "':='")
        self.expression()
        return self.eqtype(target, line)

    def conditional(self):
        """<условный> ::= if "(" <выражение> ")" <оператор> [else <оператор>]"""
        self.expect("if")
        self.expect("(", "'(' после if")
        line = self.line()
        self.expression()
        self.eqbool("if", line)
        self.expect(")", "')' после условия")
        self.operator()
        if self.eq("else"):
            self.gl()
            self.operator()

    def for_loop(self):
        """<фиксированного_цикла> ::= for <присваивания> to <выражение>
        [step <выражение>] <оператор> next"""
        self.expect("for")
        line = self.line()
        if self.assignment() != "%":
            self.semantic_error("переменная цикла for должна быть целого типа (%)", line)
        self.expect("to", "'to'")
        line = self.line()
        self.expression()
        self.eqint("значение после to", line)
        if self.eq("step"):
            self.gl()
            line = self.line()
            self.expression()
            self.eqint("значение step", line)
        self.operator()
        self.expect("next", "'next' (конец цикла for)")

    def while_loop(self):
        """<условного_цикла> ::= while "(" <выражение> ")" <оператор>"""
        self.expect("while")
        self.expect("(", "'(' после while")
        line = self.line()
        self.expression()
        self.eqbool("while", line)
        self.expect(")", "')' после условия")
        self.operator()

    def input_statement(self):
        """<ввода> ::= readln <идентификатор> {"," <идентификатор>}"""
        self.expect("readln")
        self.input_target()
        while self.eq(","):
            self.gl()
            self.input_target()

    def input_target(self):
        if not self.is_id():
            self.syntax_error("идентификатор в readln")
        self.checkid()
        self.outst()
        self.gl()

    def output_statement(self):
        """<вывода> ::= writeln <выражение> {"," <выражение>}"""
        self.expect("writeln")
        self.expression()
        self.outst()
        while self.eq(","):
            self.gl()
            self.expression()
            self.outst()

    def expression(self):
        """<выражение> ::= <операнд> {<отношение> <операнд>}"""
        self.operand()
        while self.lex is not None and self.lex.table == TL and self.lex.text in RELATIONS:
            line = self.line()
            self.inst(self.lex.text)
            self.gl()
            self.operand()
            self.checkop(line)

    def operand(self):
        """<операнд> ::= <слагаемое> {(+ | - | ||) <слагаемое>}"""
        self.term()
        while self.lex is not None and self.lex.table == TL and self.lex.text in ADDITIONS:
            line = self.line()
            self.inst(self.lex.text)
            self.gl()
            self.term()
            self.checkop(line)

    def term(self):
        """<слагаемое> ::= <множитель> {(* | / | &&) <множитель>}"""
        self.factor()
        while self.lex is not None and self.lex.table == TL and self.lex.text in MULTIPLICATIONS:
            line = self.line()
            self.inst(self.lex.text)
            self.gl()
            self.factor()
            self.checkop(line)

    def factor(self):
        """<множитель> ::= <идентификатор> | <число> | true | false |
        "!" <множитель> | "(" <выражение> ")" """
        if self.is_id():
            self.checkid()
            self.gl()
        elif self.is_num():
            entry = self.tables[TN][self.lex.index - 1]
            self.inst(entry["type"], self.lex.text)
            self.gl()
        elif self.eq("true") or self.eq("false"):
            self.inst("$", self.lex.text)
            self.gl()
        elif self.eq("!"):
            line = self.line()
            self.gl()
            self.factor()
            self.checknot(line)
        elif self.eq("("):
            self.gl()
            self.expression()
            self.expect(")", "')'")
        else:
            self.syntax_error("операнд (идентификатор, число, true, false, '!' или '(')")


# ---------- Вывод ----------

def print_identifiers(parser):
    """Таблица идентификаторов после семантического анализа (как табл. 2.1)."""
    print("Таблица идентификаторов:")
    print(f"  {'№':>2}  {'имя':<12} {'описан':<7} тип")
    for number, entry in enumerate(parser.ids, start=1):
        type_sign = entry["type"] or "-"
        type_name = TYPE_NAMES.get(entry["type"], "")
        print(f"  {number:>2}  {entry['name']:<12} {int(entry['declared']):<7} {type_sign} {type_name}")


def analyze(text, trace=False):
    """Полный анализ текста: лексический, синтаксический, семантический."""
    tokens, tables = scan(text)
    parser = Parser(tokens, tables, trace)
    parser.program()
    return tokens, parser


def main():
    args = [a for a in sys.argv[1:] if a != "--trace"]
    if len(args) != 1:
        print("Использование: python pr4.py program.txt [--trace]")
        sys.exit(2)
    with open(args[0], encoding="utf-8") as file:
        text = file.read()
    try:
        tokens, parser = analyze(text, trace="--trace" in sys.argv)
    except (LexicalError, CompileError) as error:
        print(error)
        sys.exit(1)
    print(f"Лексический анализ: {len(tokens)} лексем — ошибок нет.")
    print("Синтаксический и семантический анализ: ошибок нет. Программа правильная.")
    print_identifiers(parser)


if __name__ == "__main__":
    main()
