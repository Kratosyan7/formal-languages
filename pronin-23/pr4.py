#!/usr/bin/env python3
"""Практическая работа №4. Синтаксический анализатор.
Пронин Е.А., ИКБО-41-25, вариант 23, задание 311311.

Класс Parser разбирает лексемы из pr3.py рекурсивным спуском:
один метод на правило РБНФ. Класс Semantics хранит типы переменных
и стек типов и проверяет контекстные условия:
    1) имя описано один раз;
    2) имя описано до использования;
    3) типы операндов подходят операции, а значение — переменной;
    4) условие if и while имеет тип bool;
    5) параметр и граница цикла for имеют тип int.
Синтаксическая ошибка останавливает разбор, семантические накапливаются.

Запуск:
    python pr4.py tests/ok1_squares.txt
    python pr4.py tests/ok1_squares.txt --stack   # показать стек типов
"""

import sys

from pr3 import NEWLINE, TI, TN, Lexeme, LexError, Lexer

RELATION = ("NE", "EQ", "LT", "LE", "GT", "GE")
ADDITION = ("plus", "min", "or")
MULTIPLICATION = ("mult", "div", "and")
TYPES = ("int", "float", "bool")

# TOP[операция][(тип слева, тип справа)] = тип результата
ARITHMETIC = {("int", "int"): "int", ("int", "float"): "float",
              ("float", "int"): "float", ("float", "float"): "float"}
COMPARISON = {pair: "bool" for pair in ARITHMETIC}
LOGIC = {("bool", "bool"): "bool"}
TOP = {
    "plus": ARITHMETIC, "min": ARITHMETIC,
    "mult": ARITHMETIC, "div": ARITHMETIC,
    "or": LOGIC, "and": LOGIC,
    "LT": COMPARISON, "LE": COMPARISON, "GT": COMPARISON, "GE": COMPARISON,
    "EQ": {**COMPARISON, **LOGIC}, "NE": {**COMPARISON, **LOGIC},
}
UNKNOWN = "?"      # тип после ошибки: повторно о нём не сообщаем


class SyntaxFail(Exception):
    """Синтаксическая ошибка: дальше разбирать нельзя."""


# ---------- семантика ----------

class Semantics:
    def __init__(self, show_stack):
        self.types = {}          # имя -> тип
        self.stack = []          # стек типов
        self.errors = []
        self.show_stack = show_stack

    def error(self, line, message):
        self.errors.append(
            f"Строка {line}: семантическая ошибка: {message}")

    def push(self, kind, why):
        self.stack.append(kind)
        if self.show_stack:
            print(f"  {why:<24} | {' '.join(self.stack)}")

    def declare(self, names, kind):
        for lx in names:
            if lx.text in self.types:
                self.error(lx.line, f"'{lx.text}' уже описана "
                                    f"с типом {self.types[lx.text]}")
            else:
                self.types[lx.text] = kind

    def type_of(self, lx):
        if lx.text not in self.types:
            self.error(lx.line, f"'{lx.text}' используется без описания "
                                f"в разделе var")
            self.types[lx.text] = UNKNOWN
        return self.types[lx.text]

    def binary(self, op):
        """Два верхних типа заменяются типом результата из TOP."""
        right, left = self.stack.pop(), self.stack.pop()
        result = UNKNOWN
        if UNKNOWN not in (left, right):
            result = TOP[op.text].get((left, right), UNKNOWN)
            if result == UNKNOWN:
                self.error(op.line, f"операция {op.text} не определена "
                                    f"для типов {left} и {right}")
        self.push(result, f"{left} {op.text} {right}")

    def negation(self, op):
        kind = self.stack.pop()
        if kind not in ("bool", UNKNOWN):
            self.error(op.line, f"после ~ ожидается bool, а получен {kind}")
            kind = UNKNOWN
        self.push(kind, "~")

    def assign(self, target):
        """Значение снимается со стека; допустимо int -> float."""
        value, wanted = self.stack.pop(), self.type_of(target)
        widening = (wanted, value) == ("float", "int")
        if UNKNOWN in (value, wanted) or value == wanted or widening:
            return
        self.error(target.line, f"'{target.text}' имеет тип {wanted}, "
                                f"а присваивается {value}")

    def require(self, wanted, what, line):
        kind = self.stack.pop()
        if kind not in (wanted, UNKNOWN):
            self.error(line, f"{what}: ожидается {wanted}, а получен {kind}")


# ---------- синтаксис ----------

class Parser:
    def __init__(self, lexer, semantics):
        last = lexer.lexemes[-1].line if lexer.lexemes else 1
        self.lexemes = lexer.lexemes + [Lexeme(0, 0, "конец файла", last)]
        self.numbers = lexer.numbers
        self.sem = semantics
        self.pos = -1
        self.before = None       # предыдущая лексема — для сообщений
        self.cur = None          # текущая лексема
        self.new_line = False    # стоял ли перед ней перевод строки
        self.operators = {"[": self.compound, "if": self.condition,
                          "for": self.for_loop, "while": self.while_loop,
                          "read": self.read, "write": self.write}
        self.take()

    def take(self):
        """Вернуть текущую лексему и перейти к следующей. Переводы строк
        пропускаются, но запоминаются: они нужны составному оператору."""
        taken = self.before = self.cur
        self.pos += 1
        self.new_line = False
        while self.lexemes[self.pos].text == NEWLINE:
            self.new_line = True
            self.pos += 1
        self.cur = self.lexemes[self.pos]
        return taken

    def at(self, *texts):
        return self.cur.text in texts

    def fail(self, wanted):
        after = f"после '{self.before.text}' " if self.before else ""
        raise SyntaxFail(f"Строка {self.cur.line}: синтаксическая ошибка: "
                         f"{after}ожидается {wanted}, "
                         f"а встретилось '{self.cur.text}'")

    def need(self, text, wanted=None):
        if not self.at(text):
            self.fail(wanted or f"'{text}'")
        return self.take()

    def need_name(self):
        if self.cur.n != TI:
            self.fail("идентификатор")
        return self.take()

    def name_list(self):
        names = [self.need_name()]
        while self.at(","):
            self.take()
            names.append(self.need_name())
        return names

    # <программа> ::= program var <описание>
    #                 begin <оператор> {; <оператор>} end.
    def program(self):
        self.need("program")
        self.need("var")
        self.description()
        self.need("begin", "описание переменных или 'begin'")
        self.operator()
        while self.at(";"):
            self.take()
            self.operator()
        self.need("end", "';' или 'end'")
        self.need(".", "'.' в конце программы")
        if self.cur.n != 0:
            self.fail("конец файла")

    # <описание> ::= {<идентификатор> {, <идентификатор>} : <тип> ;}
    def description(self):
        while self.cur.n == TI:
            names = self.name_list()
            self.need(":", "',' или ':'")
            if not self.at(*TYPES):
                self.fail("тип int, float или bool")
            self.sem.declare(names, self.take().text)
            self.need(";")

    # <оператор> ::= <составной> | <присваивания> | <условный> |
    #                <циклы> | <ввода> | <вывода>
    def operator(self):
        if self.cur.n == TI:
            self.assignment()
        elif self.cur.text in self.operators:
            self.operators[self.cur.text]()
        else:
            self.fail("оператор")

    # <составной> ::= [ <оператор> {(: | перевод строки) <оператор>} ]
    def compound(self):
        self.take()
        self.operator()
        while self.at(":") or (self.new_line and not self.at("]")):
            if self.at(":"):
                self.take()
            self.operator()
        self.need("]", "':', новая строка или ']'")

    # <присваивания> ::= <идентификатор> as <выражение>
    def assignment(self):
        target = self.need_name()
        self.sem.type_of(target)
        self.need("as")
        self.expression()
        self.sem.assign(target)
        return target

    # <условный> ::= if <выражение> then <оператор> [else <оператор>]
    def condition(self):
        word = self.take()
        self.expression()
        self.sem.require("bool", "условие if", word.line)
        self.need("then")
        self.operator()
        if self.at("else"):
            self.take()
            self.operator()

    # <фиксированного_цикла> ::=
    #     for <присваивания> to <выражение> do <оператор>
    def for_loop(self):
        word = self.take()
        counter = self.assignment()
        self.sem.push(self.sem.type_of(counter), counter.text)
        self.sem.require("int", f"параметр цикла '{counter.text}'",
                         word.line)
        self.need("to")
        self.expression()
        self.sem.require("int", "граница цикла for", word.line)
        self.need("do")
        self.operator()

    # <условного_цикла> ::= while <выражение> do <оператор>
    def while_loop(self):
        word = self.take()
        self.expression()
        self.sem.require("bool", "условие while", word.line)
        self.need("do")
        self.operator()

    # <ввода> ::= read ( <идентификатор> {, <идентификатор>} )
    def read(self):
        self.take()
        self.need("(")
        for name in self.name_list():
            self.sem.type_of(name)
        self.need(")", "',' или ')'")

    # <вывода> ::= write ( <выражение> {, <выражение>} )
    def write(self):
        self.take()
        self.need("(")
        self.expression()
        self.sem.stack.pop()
        while self.at(","):
            self.take()
            self.expression()
            self.sem.stack.pop()
        self.need(")", "',' или ')'")

    # <выражение> ::= <операнд> {<отношение> <операнд>}
    # <операнд> и <слагаемое> устроены так же
    def expression(self):
        self.chain(RELATION, self.operand)

    def operand(self):
        self.chain(ADDITION, self.term)

    def term(self):
        self.chain(MULTIPLICATION, self.factor)

    def chain(self, operations, part):
        part()
        while self.at(*operations):
            op = self.take()
            part()
            self.sem.binary(op)

    # <множитель> ::= <идентификатор> | <число> | true | false |
    #                 ~ <множитель> | ( <выражение> )
    def factor(self):
        if self.cur.n == TI:
            name = self.take()
            self.sem.push(self.sem.type_of(name), name.text)
        elif self.cur.n == TN:
            number = self.take()
            self.sem.push(self.numbers[number.text][1], number.text)
        elif self.at("true", "false"):
            self.sem.push("bool", self.take().text)
        elif self.at("~"):
            op = self.take()
            self.factor()
            self.sem.negation(op)
        elif self.at("("):
            self.take()
            self.expression()
            self.need(")")
        else:
            self.fail("идентификатор, число, true, false, '~' или '('")


def main():
    args = [a for a in sys.argv[1:] if a != "--stack"]
    if len(args) != 1:
        sys.exit("Запуск: python pr4.py файл [--stack]")
    with open(args[0], encoding="utf-8") as file:
        lexer = Lexer(file.read())
    semantics = Semantics("--stack" in sys.argv)
    errors = []
    try:
        lexer.run()
        Parser(lexer, semantics).program()
    except (LexError, SyntaxFail) as error:
        errors = [str(error)]
    errors = semantics.errors + errors
    if errors:
        print("\n".join(errors))
        print(f"Программа содержит ошибки: {len(errors)}")
        sys.exit(1)
    print("Программа корректна. Таблица идентификаторов:")
    for name, k in lexer.names.items():
        print(f"{k:>4} | {name:<8} | {semantics.types[name]}")


if __name__ == "__main__":
    main()
