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

# sys — для аргументов командной строки и выхода из программы
import sys

# Берём из ПР3 готовый лексический анализатор (scan), номера таблиц и класс ошибки
from pr3 import TI, TL, TN, TW, LexicalError, scan

# Понятные названия типов для печати таблицы идентификаторов
TYPE_NAMES = {"%": "целый", "!": "действительный", "$": "логический"}
# «Числовые» типы: целый и действительный (их можно сравнивать между собой)
NUMERIC = ("%", "!")


def build_operation_table():
    """Таблица двуместных операций TOP: (операция, тип1, тип2) -> тип результата."""
    # Заполняем словарь: ключ — (операция, тип левого, тип правого), значение — тип результата.
    # Если комбинации в таблице нет — операция к таким типам неприменима
    table = {}
    for op in ("+", "-", "*", "/"):                     # арифметика
        table[(op, "%", "%")] = "%"                     # целое с целым -> целое
        for t1, t2 in (("%", "!"), ("!", "%"), ("!", "!")):
            table[(op, t1, t2)] = "!"                   # если есть действительное -> действительное
    for op in ("||", "&&"):                             # логические «или» и «и»
        table[(op, "$", "$")] = "$"                     # только логическое с логическим -> логическое
    for op in ("<", "<=", ">", ">=", "==", "!="):       # сравнения
        for t1 in NUMERIC:
            for t2 in NUMERIC:
                table[(op, t1, t2)] = "$"               # числа сравниваются -> логическое
    for op in ("==", "!="):                             # равенство/неравенство
        table[(op, "$", "$")] = "$"                     # ещё и для двух логических значений
    return table


# Строим таблицу один раз при запуске программы
OPERATIONS = build_operation_table()

# Группы операций по приоритету (чем ниже в списке, тем «сильнее» связывает)
RELATIONS = ("!=", "==", "<", "<=", ">", ">=")      # отношения — самый низкий приоритет
ADDITIONS = ("+", "-", "||")                        # операции группы сложения
MULTIPLICATIONS = ("*", "/", "&&")                  # операции группы умножения
TYPES = ("%", "!", "$")                             # допустимые знаки типов в описании
# Служебные слова, с которых может начинаться оператор (для текста ошибки)
STATEMENT_STARTS = ("begin", "if", "for", "while", "readln", "writeln")


class CompileError(Exception):
    """Ошибка разбора: kind — 'Синтаксическая' или 'Семантическая'."""

    def __init__(self, kind, line, message):
        # Собираем текст: "Синтаксическая ошибка (строка 3): ожидалось: ..."
        super().__init__(f"{kind} ошибка (строка {line}): {message}")


class Parser:
    """Рекурсивный спуск; lex — текущая лексема (LEX), gl() — следующая."""

    def __init__(self, tokens, tables, trace=False):
        self.tokens = tokens       # список лексем от лексического анализатора
        self.tables = tables       # таблицы TW, TL, TN, TI оттуда же
        self.pos = 0               # номер текущей лексемы в списке
        self.lex = tokens[0] if tokens else None   # текущая лексема (None — лексем нет)
        self.trace = trace         # печатать ли стек (режим --trace)
        self.stack = []        # стек для описаний и типов выражений
        # расширенная таблица идентификаторов (таблица 2.1 методички)
        # Для каждого имени из TI: имя, описано ли (сначала нет), тип (сначала неизвестен)
        self.ids = [{"name": name, "declared": False, "type": None} for name in tables[TI]]

    # ---------- работа с лексемами ----------

    def gl(self):
        """Считать следующую лексему."""
        self.pos += 1              # сдвигаемся на одну лексему
        # берём её; если лексемы кончились — None
        self.lex = self.tokens[self.pos] if self.pos < len(self.tokens) else None

    def peek(self):
        """Лексема после текущей (нужна, чтобы отличить описание от присваивания)."""
        nxt = self.pos + 1         # номер следующей лексемы
        # возвращаем её, не сдвигаясь (только «подсматриваем»)
        return self.tokens[nxt] if nxt < len(self.tokens) else None

    def eq(self, text):
        """Текущая лексема — служебное слово или ограничитель text?"""
        # Лексема должна существовать, быть из TW или TL и совпадать по тексту
        return self.lex is not None and self.lex.table in (TW, TL) and self.lex.text == text

    def is_id(self):
        # Текущая лексема — идентификатор (из таблицы TI)?
        return self.lex is not None and self.lex.table == TI

    def is_num(self):
        # Текущая лексема — число (из таблицы TN)?
        return self.lex is not None and self.lex.table == TN

    def line(self):
        # Номер строки для сообщения об ошибке
        if self.lex is not None:
            return self.lex.line                       # строка текущей лексемы
        # лексем больше нет — берём строку последней лексемы (или 1, если их не было вовсе)
        return self.tokens[-1].line if self.tokens else 1

    def syntax_error(self, expected):
        # Что получили вместо ожидаемого: текст лексемы или «конец программы»
        got = f"'{self.lex.text}'" if self.lex is not None else "конец программы"
        # Прерываем разбор синтаксической ошибкой
        raise CompileError("Синтаксическая", self.line(), f"ожидалось: {expected}; получено: {got}")

    def semantic_error(self, message, line=None):
        # Прерываем разбор семантической ошибкой (строку можно передать явно)
        raise CompileError("Семантическая", line or self.line(), message)

    def expect(self, text, expected=None):
        """Проверить, что текущая лексема — text, и перейти к следующей."""
        if not self.eq(text):                          # не то, что нужно —
            self.syntax_error(expected or f"'{text}'") # ошибка (с пояснением, если оно есть)
        self.gl()                                      # то, что нужно — идём дальше

    # ---------- стек (inst / outst) ----------

    def inst(self, item, note=""):
        # inst: положить элемент на вершину стека
        self.stack.append(item)
        # в режиме --trace показать, что положили, и весь стек
        self.show_stack(f"inst({item}) {note}")

    def outst(self):
        # outst: снять элемент с вершины стека
        item = self.stack.pop()
        self.show_stack(f"outst -> {item}")            # в режиме --trace показать стек
        return item                                    # вернуть снятый элемент

    def show_stack(self, action):
        if self.trace:                                 # печатаем только в режиме --trace
            # действие (выровнено по ширине 28) и содержимое стека через пробел
            print(f"    {action:<28} стек: {' '.join(map(str, self.stack))}")

    # ---------- семантические процедуры ----------

    def dec(self, type_sign, line):
        """Достаёт номера идентификаторов до маркера 0 и отмечает их описанными."""
        while True:
            number = self.outst()                      # снимаем номер переменной
            if number == 0:                            # дошли до маркера 0 — список кончился
                break
            self.decid(number, type_sign, line)        # отмечаем эту переменную описанной

    def decid(self, number, type_sign, line):
        entry = self.ids[number - 1]                   # запись о переменной (номера с 1, список с 0)
        if entry["declared"]:                          # уже была описана — это ошибка
            self.semantic_error(f"переменная '{entry['name']}' описана повторно "
                                f"(ожидалось однократное описание)", line)
        entry["declared"] = True                       # теперь переменная описана
        entry["type"] = type_sign                      # и у неё есть тип: %, ! или $

    def checkid(self):
        """Идентификатор должен быть описан; его тип кладётся в стек."""
        entry = self.ids[self.lex.index - 1]           # запись о текущей переменной
        if not entry["declared"]:                      # используется, но не описана — ошибка
            self.semantic_error(f"переменная '{entry['name']}' не описана "
                                f"(ожидалось описание до использования)")
        self.inst(entry["type"], entry["name"])        # кладём её тип в стек
        return entry                                   # возвращаем запись (нужна в assignment)

    def checkop(self, line):
        """Снимает тип2, операцию, тип1 и кладёт тип результата по таблице TOP."""
        # В стеке лежат: ... тип1, операция, тип2 (тип2 — сверху), поэтому снимаем в обратном порядке
        t2, op, t1 = self.outst(), self.outst(), self.outst()
        result = OPERATIONS.get((op, t1, t2))          # ищем тип результата в таблице операций
        if result is None:                             # такой комбинации нет — ошибка типов
            self.semantic_error(f"операция '{op}' неприменима к типам {t1} и {t2}", line)
        self.inst(result, f"= {t1} {op} {t2}")         # вместо трёх элементов кладём один — результат

    def checknot(self, line):
        t = self.outst()                               # тип операнда после '!'
        if t != "$":                                   # «не» применимо только к логическому
            self.semantic_error(f"операция '!' требует логический операнд ($), получен {t}", line)
        self.inst(t, "после !")                        # результат тоже логический — кладём обратно

    def eqtype(self, target, line):
        """Совместимость в присваивании: типы равны или действительное := целое."""
        value = self.outst()                           # тип выражения справа от :=
        variable = self.outst()                        # тип переменной слева от :=
        # Можно, если типы одинаковые или в действительную переменную кладём целое
        if not (variable == value or (variable == "!" and value == "%")):
            self.semantic_error(f"несовместимые типы в присваивании '{target}': "
                                f"слева {variable}, справа {value} (ожидался тип {variable})", line)
        return variable                                # тип переменной (нужен циклу for)

    def eqbool(self, construct, line):
        t = self.outst()                               # тип условия
        if t != "$":                                   # условие в if/while должно быть логическим
            self.semantic_error(f"условие в {construct} должно быть логическим ($), получен {t}", line)

    def eqint(self, what, line):
        t = self.outst()                               # тип границы или шага цикла
        if t != "%":                                   # в for должны быть только целые
            self.semantic_error(f"{what} цикла for должно быть целого типа (%), получен {t}", line)

    # ---------- процедуры грамматики ----------

    def program(self):
        """<программа> ::= "{" {/ (<описание> | <оператор>) ";" /} "}" """
        self.expect("{", "'{' (начало программы)")             # программа начинается с '{'
        self.item()                                            # хотя бы одно описание или оператор
        self.expect(";", "';' после описания или оператора")   # после него ';'
        while not self.eq("}"):                                # пока не дошли до '}'
            if self.lex is None:                               # лексемы кончились, а '}' нет
                self.syntax_error("'}' (конец программы)")
            self.item()                                        # следующее описание/оператор
            self.expect(";", "';' после описания или оператора")
        self.gl()                                              # пропускаем '}'
        if self.lex is not None:                               # после '}' ничего быть не должно
            self.syntax_error("конец текста после '}'")

    def item(self):
        """Описание и присваивание начинаются с идентификатора — смотрим на лексему дальше."""
        following = self.peek()                                # подсматриваем следующую лексему
        # имя, а за ним ',' или ':' — это описание (a, b : %)
        if self.is_id() and following is not None and following.text in (",", ":"):
            self.description()
        else:                                                  # иначе — оператор (в т.ч. a := ...)
            self.operator()

    def description(self):
        """<описание> ::= <идентификатор> {"," <идентификатор>} ":" <тип>"""
        line = self.line()                     # запоминаем строку описания (для ошибок)
        self.id_list()                         # список имён -> их номера в стеке
        self.expect(":", "':' перед типом")    # затем двоеточие
        type_sign = self.data_type()           # затем тип: %, ! или $
        self.dec(type_sign, line)              # отмечаем все имена описанными с этим типом

    def id_list(self):
        """Список идентификаторов; номера в TI кладутся в стек после маркера 0."""
        self.inst(0, "маркер")                 # маркер 0 — «отсюда начинается список»
        if not self.is_id():                   # первым должно быть имя
            self.syntax_error("идентификатор")
        self.inst(self.lex.index, self.lex.text)   # кладём номер имени в стек
        self.gl()                              # переходим к следующей лексеме
        while self.eq(","):                    # пока идут запятые —
            self.gl()                          # пропускаем запятую
            if not self.is_id():               # после запятой обязательно имя
                self.syntax_error("идентификатор после ','")
            self.inst(self.lex.index, self.lex.text)   # кладём номер в стек
            self.gl()

    def data_type(self):
        """<тип> ::= % | ! | $"""
        for sign in TYPES:                     # перебираем три возможных знака типа
            if self.eq(sign):                  # текущая лексема — этот знак?
                self.gl()                      # пропускаем его
                return sign                    # и возвращаем
        # ни один не подошёл — ошибка
        self.syntax_error("тип: % (целый), ! (действительный) или $ (логический)")

    def operator(self):
        """<оператор> ::= <составной> | <присваивания> | <условный> |
        <фиксированного_цикла> | <условного_цикла> | <ввода> | <вывода>"""
        # Вид оператора определяем по первой лексеме
        if self.eq("begin"):
            self.compound()                    # begin ... end
        elif self.is_id():
            self.assignment()                  # имя := выражение
        elif self.eq("if"):
            self.conditional()                 # if (...) ... else ...
        elif self.eq("for"):
            self.for_loop()                    # for ... to ... step ... next
        elif self.eq("while"):
            self.while_loop()                  # while (...) ...
        elif self.eq("readln"):
            self.input_statement()             # readln a, b
        elif self.eq("writeln"):
            self.output_statement()            # writeln выражение, ...
        else:                                  # ничего не подошло — ошибка
            self.syntax_error("оператор (присваивание или " +
                              ", ".join(STATEMENT_STARTS) + ")")

    def compound(self):
        """<составной> ::= begin <оператор> {";" <оператор>} end"""
        self.expect("begin")                   # пропускаем begin
        self.operator()                        # первый оператор
        while self.eq(";"):                    # после ';' идёт ещё оператор
            self.gl()                          # пропускаем ';'
            self.operator()                    # разбираем оператор
        self.expect("end", "';' или 'end'")    # в конце обязательно end

    def assignment(self):
        """<присваивания> ::= <идентификатор> ":=" <выражение>"""
        line = self.line()                     # строка присваивания (для ошибок)
        if not self.is_id():                   # слева должно быть имя
            self.syntax_error("идентификатор")
        target = self.checkid()["name"]        # проверяем, что описано; тип -> в стек
        self.gl()                              # пропускаем имя
        self.expect(":=", "':='")              # затем ':='
        self.expression()                      # выражение справа; его тип -> в стек
        return self.eqtype(target, line)       # сравниваем типы слева и справа

    def conditional(self):
        """<условный> ::= if "(" <выражение> ")" <оператор> [else <оператор>]"""
        self.expect("if")                      # пропускаем if
        self.expect("(", "'(' после if")       # открывающая скобка
        line = self.line()                     # строка условия
        self.expression()                      # условие; его тип -> в стек
        self.eqbool("if", line)                # условие должно быть логическим
        self.expect(")", "')' после условия")  # закрывающая скобка
        self.operator()                        # оператор «тогда»
        if self.eq("else"):                    # есть ветка else?
            self.gl()                          # пропускаем else
            self.operator()                    # оператор «иначе»

    def for_loop(self):
        """<фиксированного_цикла> ::= for <присваивания> to <выражение>
        [step <выражение>] <оператор> next"""
        self.expect("for")                     # пропускаем for
        line = self.line()                     # строка переменной цикла
        if self.assignment() != "%":           # i := начало; переменная должна быть целой
            self.semantic_error("переменная цикла for должна быть целого типа (%)", line)
        self.expect("to", "'to'")              # затем to
        line = self.line()
        self.expression()                      # конечное значение
        self.eqint("значение после to", line)  # оно должно быть целым
        if self.eq("step"):                    # шаг необязателен
            self.gl()                          # пропускаем step
            line = self.line()
            self.expression()                  # величина шага
            self.eqint("значение step", line)  # тоже должна быть целой
        self.operator()                        # тело цикла
        self.expect("next", "'next' (конец цикла for)")   # цикл заканчивается словом next

    def while_loop(self):
        """<условного_цикла> ::= while "(" <выражение> ")" <оператор>"""
        self.expect("while")                   # пропускаем while
        self.expect("(", "'(' после while")    # открывающая скобка
        line = self.line()
        self.expression()                      # условие
        self.eqbool("while", line)             # должно быть логическим
        self.expect(")", "')' после условия")  # закрывающая скобка
        self.operator()                        # тело цикла

    def input_statement(self):
        """<ввода> ::= readln <идентификатор> {"," <идентификатор>}"""
        self.expect("readln")                  # пропускаем readln
        self.input_target()                    # первая переменная
        while self.eq(","):                    # через запятую — ещё переменные
            self.gl()                          # пропускаем запятую
            self.input_target()

    def input_target(self):
        # Одна переменная в readln
        if not self.is_id():                   # должно быть имя
            self.syntax_error("идентификатор в readln")
        self.checkid()                         # проверяем, что переменная описана
        self.outst()                           # тип здесь не нужен — убираем его из стека
        self.gl()                              # переходим к следующей лексеме

    def output_statement(self):
        """<вывода> ::= writeln <выражение> {"," <выражение>}"""
        self.expect("writeln")                 # пропускаем writeln
        self.expression()                      # первое выражение (проверяются типы внутри)
        self.outst()                           # тип результата не нужен — убираем из стека
        while self.eq(","):                    # через запятую — ещё выражения
            self.gl()
            self.expression()
            self.outst()

    # Три следующие процедуры устроены одинаково: разбираем часть «уровнем ниже»,
    # а пока идёт операция своего уровня — кладём её в стек, разбираем
    # следующую часть и проверяем типы с помощью checkop.

    def expression(self):
        """<выражение> ::= <операнд> {<отношение> <операнд>}"""
        self.operand()                         # первый операнд; его тип -> в стек
        # пока текущая лексема — ограничитель-отношение (<, ==, ...)
        while self.lex is not None and self.lex.table == TL and self.lex.text in RELATIONS:
            line = self.line()
            self.inst(self.lex.text)           # кладём знак операции в стек
            self.gl()                          # пропускаем его
            self.operand()                     # второй операнд; его тип -> в стек
            self.checkop(line)                 # проверяем типы и кладём тип результата

    def operand(self):
        """<операнд> ::= <слагаемое> {(+ | - | ||) <слагаемое>}"""
        self.term()                            # первое слагаемое
        # пока идут +, - или ||
        while self.lex is not None and self.lex.table == TL and self.lex.text in ADDITIONS:
            line = self.line()
            self.inst(self.lex.text)           # знак операции -> в стек
            self.gl()
            self.term()                        # следующее слагаемое
            self.checkop(line)                 # проверка типов

    def term(self):
        """<слагаемое> ::= <множитель> {(* | / | &&) <множитель>}"""
        self.factor()                          # первый множитель
        # пока идут *, / или &&
        while self.lex is not None and self.lex.table == TL and self.lex.text in MULTIPLICATIONS:
            line = self.line()
            self.inst(self.lex.text)           # знак операции -> в стек
            self.gl()
            self.factor()                      # следующий множитель
            self.checkop(line)                 # проверка типов

    def factor(self):
        """<множитель> ::= <идентификатор> | <число> | true | false |
        "!" <множитель> | "(" <выражение> ")" """
        if self.is_id():                       # переменная
            self.checkid()                     # описана ли; её тип -> в стек
            self.gl()
        elif self.is_num():                    # число
            entry = self.tables[TN][self.lex.index - 1]   # запись о числе в таблице TN
            self.inst(entry["type"], self.lex.text)       # его тип (% или !) -> в стек
            self.gl()
        elif self.eq("true") or self.eq("false"):         # логическая константа
            self.inst("$", self.lex.text)                 # тип логический -> в стек
            self.gl()
        elif self.eq("!"):                     # отрицание «не»
            line = self.line()
            self.gl()                          # пропускаем '!'
            self.factor()                      # разбираем то, что отрицаем
            self.checknot(line)                # оно должно быть логическим
        elif self.eq("("):                     # выражение в скобках
            self.gl()                          # пропускаем '('
            self.expression()                  # разбираем выражение внутри
            self.expect(")", "')'")            # нужна закрывающая скобка
        else:                                  # ничего не подошло — ошибка
            self.syntax_error("операнд (идентификатор, число, true, false, '!' или '(')")


# ---------- Вывод ----------

def print_identifiers(parser):
    """Таблица идентификаторов после семантического анализа (как табл. 2.1)."""
    print("Таблица идентификаторов:")
    # шапка таблицы: номер, имя, описан (1/0), тип
    print(f"  {'№':>2}  {'имя':<12} {'описан':<7} тип")
    for number, entry in enumerate(parser.ids, start=1):     # по всем переменным
        type_sign = entry["type"] or "-"                     # знак типа или '-', если типа нет
        type_name = TYPE_NAMES.get(entry["type"], "")        # название типа словами
        # int(True) = 1, int(False) = 0 — так печатается колонка «описан»
        print(f"  {number:>2}  {entry['name']:<12} {int(entry['declared']):<7} {type_sign} {type_name}")


def analyze(text, trace=False):
    """Полный анализ текста: лексический, синтаксический, семантический."""
    tokens, tables = scan(text)                # 1) лексический анализ (из ПР3)
    parser = Parser(tokens, tables, trace)     # 2) создаём синтаксический анализатор
    parser.program()                           # 3) разбираем программу целиком
    return tokens, parser                      # если дошли сюда — ошибок нет


def main():
    # Аргументы командной строки без флага --trace (должно остаться только имя файла)
    args = [a for a in sys.argv[1:] if a != "--trace"]
    if len(args) != 1:                         # имя файла должно быть ровно одно
        print("Использование: python pr4.py program.txt [--trace]")
        sys.exit(2)                            # код 2 — неправильный запуск
    with open(args[0], encoding="utf-8") as file:
        text = file.read()                     # читаем программу целиком
    try:
        # запускаем анализ; trace включён, если в командной строке есть --trace
        tokens, parser = analyze(text, trace="--trace" in sys.argv)
    except (LexicalError, CompileError) as error:   # любая ошибка: лексическая,
        print(error)                                # синтаксическая или семантическая
        sys.exit(1)                                 # код 1 — в программе ошибка
    # Ошибок нет — сообщаем об этом и печатаем таблицу идентификаторов
    print(f"Лексический анализ: {len(tokens)} лексем — ошибок нет.")
    print("Синтаксический и семантический анализ: ошибок нет. Программа правильная.")
    print_identifiers(parser)


# Запуск main() только при прямом запуске файла (python pr4.py ...)
if __name__ == "__main__":
    main()
