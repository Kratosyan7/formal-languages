"""Сборка отчёта по ПР1-ПР4 в .docx по «Правилам оформления работ».

Титульный лист берётся из шаблона кафедры, остальное добавляется программно.
Вывод программ в разделе «Результаты» получается реальным запуском pr1-pr4.

Запуск (нужен python-docx):
    python report/build_report.py --template "../Титульный лист.docx"
Получаются три файла: Отчет_ПР1, Отчет_ПР2, Отчет_ПР3-4.
"""

import argparse
import io
import os
import subprocess
import sys
import zipfile

from docx import Document
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Mm, Pt

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

import pr3  # noqa: E402  (таблицы лексем и автомат чисел берём прямо из лексера)
import pr4  # noqa: E402

STUDENT = "Мирзоян А."
FONT = "Times New Roman"
MONO = "Courier New"


# ---------- шаблон ----------

def load_template(path):
    """Открывает шаблон титульного листа, убирая битую ссылку на hdphoto (Target=NULL)."""
    src = zipfile.ZipFile(path)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as out:
        for info in src.infolist():
            data = src.read(info.filename)
            if info.filename == "word/_rels/document.xml.rels":
                start = data.find(b'<Relationship Id="rId8"')
                if start >= 0 and b'Target="NULL"' in data[start:data.find(b"/>", start)]:
                    data = data[:start] + data[data.find(b"/>", start) + 2:]
            if info.filename == "word/document.xml":
                marker = b'<a:ext uri="{BEBA8EAE-BF5A-486C-A8C5-ECC9F3942E4B}">'
                start = data.find(marker)
                if start >= 0:
                    end = data.find(b"</a:ext>", start) + len(b"</a:ext>")
                    data = data[:start] + data[end:]
            out.writestr(info, data)
    return Document(io.BytesIO(buf.getvalue()))


def fill_title(doc):
    """Подставляет ФИО студента в таблицу титульного листа."""
    for table in doc.tables:
        for row in table.rows:
            for cell in row.cells:
                for paragraph in cell.paragraphs:
                    for run in paragraph.runs:
                        if "Казачков" in run.text:
                            run.text = run.text.replace("Казачков Е.Ю.", STUDENT)
    section = doc.sections[0]
    section.left_margin, section.right_margin = Mm(30), Mm(10)
    section.top_margin, section.bottom_margin = Mm(20), Mm(20)


# ---------- стили ----------

def set_run_font(run, name=FONT, size=14, bold=None, italic=None):
    run.font.name = name
    run.font.size = Pt(size)
    run._element.rPr.rFonts.set(qn("w:eastAsia"), name)
    run._element.rPr.rFonts.set(qn("w:cs"), name)
    if bold is not None:
        run.bold = bold
    if italic is not None:
        run.italic = italic


def paragraph_format(p, align=WD_ALIGN_PARAGRAPH.JUSTIFY, indent=1.25, before=0, after=0,
                     spacing=1.5, keep_next=False):
    f = p.paragraph_format
    f.alignment = align
    f.first_line_indent = Cm(indent) if indent else Cm(0)
    f.left_indent = Cm(0)
    f.space_before = Pt(before)
    f.space_after = Pt(after)
    f.line_spacing = spacing
    f.widow_control = True
    f.keep_with_next = keep_next


def setup_heading_styles(doc):
    params = {1: (18, 0, 12, True), 2: (16, 24, 12, False), 3: (14, 24, 12, False)}
    for level, (size, before, after, page_break) in params.items():
        try:
            style = doc.styles[f"Heading {level}"]
        except KeyError:
            style = doc.styles.add_style(f"Heading {level}", WD_STYLE_TYPE.PARAGRAPH)
            style.base_style = doc.styles["Normal"]
            ppr = style.element.get_or_add_pPr()
            outline = OxmlElement("w:outlineLvl")
            outline.set(qn("w:val"), str(level - 1))
            ppr.append(outline)
        style.font.name = FONT
        style.font.size = Pt(size)
        style.font.bold = True
        style.font.italic = False
        style.font.color.rgb = None
        rpr = style.element.get_or_add_rPr()
        fonts = rpr.find(qn("w:rFonts"))
        if fonts is None:
            fonts = OxmlElement("w:rFonts")
            rpr.append(fonts)
        for attr in ("w:ascii", "w:hAnsi", "w:eastAsia", "w:cs"):
            fonts.set(qn(attr), FONT)
        for attr in ("w:asciiTheme", "w:hAnsiTheme", "w:eastAsiaTheme", "w:cstheme"):
            if fonts.get(qn(attr)) is not None:
                del fonts.attrib[qn(attr)]
        style.font.all_caps = level == 1
        f = style.paragraph_format
        f.alignment = WD_ALIGN_PARAGRAPH.LEFT
        f.first_line_indent = Cm(1.25)
        f.left_indent = Cm(0)
        f.space_before = Pt(before)
        f.space_after = Pt(after)
        f.line_spacing = 1.5
        f.keep_with_next = True
        f.keep_together = True
        f.page_break_before = page_break


def set_borders(table):
    """Одинарные рамки у всех ячеек (стиль Table Grid в шаблоне может отсутствовать)."""
    tbl_pr = table._tbl.tblPr
    borders = OxmlElement("w:tblBorders")
    for side in ("top", "left", "bottom", "right", "insideH", "insideV"):
        el = OxmlElement(f"w:{side}")
        el.set(qn("w:val"), "single")
        el.set(qn("w:sz"), "4")
        el.set(qn("w:space"), "0")
        el.set(qn("w:color"), "000000")
        borders.append(el)
    tbl_pr.append(borders)


def set_widths(table, widths):
    """Ширины столбцов в сетке таблицы (tblGrid) и в каждой ячейке — их читают и Word, и LibreOffice."""
    table.autofit = False
    twips = [int(w / 2.54 * 1440) for w in widths]
    for col, value in zip(table._tbl.tblGrid.findall(qn("w:gridCol")), twips):
        col.set(qn("w:w"), str(value))
    for row in table.rows:
        for cell, w in zip(row.cells, widths):
            cell.width = Cm(w)


# ---------- построители текста ----------

class Report:
    def __init__(self, doc):
        self.doc = doc
        self.counters = {}
        self.section = 0
        self._need_space = False

    def number(self, kind):
        key = (kind, self.section)
        self.counters[key] = self.counters.get(key, 0) + 1
        return f"{self.section}.{self.counters[key]}"

    def h1(self, text):
        self.section += 1
        self.doc.add_paragraph(text, style="Heading 1")

    def h2(self, text):
        self.doc.add_paragraph(text, style="Heading 2")

    def h3(self, text):
        self.doc.add_paragraph(text, style="Heading 3")

    def p(self, text, indent=1.25, align=WD_ALIGN_PARAGRAPH.JUSTIFY, before=0, bold_prefix=None):
        par = self.doc.add_paragraph()
        paragraph_format(par, align=align, indent=indent, before=max(before, 6 if self._need_space else 0))
        self._need_space = False
        if bold_prefix:
            set_run_font(par.add_run(bold_prefix), bold=True)
        set_run_font(par.add_run(text))
        return par

    def bullets(self, items):
        """Маркированный список: маркер «–» на 1,25 см, текст с 2,25 см."""
        for item in items:
            par = self.doc.add_paragraph()
            paragraph_format(par, before=6 if self._need_space else 0)
            self._need_space = False
            f = par.paragraph_format
            f.left_indent = Cm(2.25)
            f.first_line_indent = Cm(-1.0)
            f.tab_stops.add_tab_stop(Cm(2.25))
            set_run_font(par.add_run("–\t" + item))

    def numbered(self, items):
        for number, item in enumerate(items, start=1):
            par = self.doc.add_paragraph()
            paragraph_format(par, before=6 if self._need_space else 0)
            self._need_space = False
            f = par.paragraph_format
            f.left_indent = Cm(2.25)
            f.first_line_indent = Cm(-1.0)
            f.tab_stops.add_tab_stop(Cm(2.25))
            set_run_font(par.add_run(f"{number}.\t" + item))

    def caption_table(self, text):
        num = self.number("table")
        par = self.doc.add_paragraph()
        paragraph_format(par, indent=0, before=6, spacing=1.0, keep_next=True)
        set_run_font(par.add_run(f"Таблица {num} — {text}"), size=12, italic=True)
        return num

    def table(self, caption, header, rows, widths=None, mono_cols=(), font_size=12):
        num = self.caption_table(caption)
        table = self.doc.add_table(rows=1, cols=len(header))
        set_borders(table)
        table.alignment = WD_TABLE_ALIGNMENT.CENTER
        for i, text in enumerate(header):
            self._cell(table.rows[0].cells[i], text, bold=True, center=True, size=font_size)
        for row in rows:
            cells = table.add_row().cells
            for i, text in enumerate(row):
                self._cell(cells[i], str(text), center=i > 0, size=font_size,
                           mono=i in mono_cols)
        if widths:
            set_widths(table, widths)
        self._repeat_header(table)
        self._after_block()
        return num

    def _cell(self, cell, text, bold=False, center=False, size=12, mono=False):
        cell.text = ""
        lines = text.split("\n")
        par = cell.paragraphs[0]
        for index, line in enumerate(lines):
            if index:
                par = cell.add_paragraph()
            paragraph_format(par, align=WD_ALIGN_PARAGRAPH.CENTER if center else WD_ALIGN_PARAGRAPH.LEFT,
                             indent=0, spacing=1.0)
            set_run_font(par.add_run(line), name=MONO if mono else FONT, size=size - (1 if mono else 0),
                         bold=bold)

    @staticmethod
    def _repeat_header(table):
        tr_pr = table.rows[0]._tr.get_or_add_trPr()
        el = OxmlElement("w:tblHeader")
        el.set(qn("w:val"), "true")
        tr_pr.append(el)

    def _after_block(self):
        """Строка после таблицы или листинга получает интервал перед 6 пт."""
        self._need_space = True

    def listing(self, caption, text, size=10):
        """Листинг в рамке: подпись курсивом 12 пт, текст Courier New 10 пт."""
        num = self.number("listing")
        par = self.doc.add_paragraph()
        paragraph_format(par, align=WD_ALIGN_PARAGRAPH.LEFT, indent=0, before=6, spacing=1.0,
                         keep_next=True)
        set_run_font(par.add_run(f"Листинг {num} — {caption}"), size=12, italic=True)
        table = self.doc.add_table(rows=1, cols=1)
        set_borders(table)
        set_widths(table, [17.0])
        cell = table.rows[0].cells[0]
        cell.text = ""
        lines = text.rstrip("\n").split("\n")
        first = cell.paragraphs[0]
        for index, line in enumerate(lines):
            par = first if index == 0 else cell.add_paragraph()
            paragraph_format(par, align=WD_ALIGN_PARAGRAPH.LEFT, indent=0, spacing=1.0)
            run = par.add_run(line.replace("\t", "    ") or " ")
            set_run_font(run, name=MONO, size=size)
        self._after_block()
        return num

    def figure(self, path, caption, width_cm=16):
        num = self.number("figure")
        par = self.doc.add_paragraph()
        paragraph_format(par, align=WD_ALIGN_PARAGRAPH.CENTER, indent=0, before=6, spacing=1.0,
                         keep_next=True)
        par.add_run().add_picture(path, width=Cm(width_cm))
        cap = self.doc.add_paragraph()
        paragraph_format(cap, align=WD_ALIGN_PARAGRAPH.CENTER, indent=0, after=6, spacing=1.0)
        set_run_font(cap.add_run(f"Рисунок {num} — {caption}"), size=12, bold=True)
        return num

    def peek(self, kind):
        """Номер, который получит следующий объект (для ссылок в тексте до него)."""
        return f"{self.section}.{self.counters.get((kind, self.section), 0) + 1}"


# ---------- запуск программ ----------

def run(*args):
    result = subprocess.run([sys.executable, *args], cwd=ROOT, capture_output=True, text=True)
    return (result.stdout + result.stderr).rstrip("\n")


def source(name):
    with open(os.path.join(ROOT, name), encoding="utf-8") as file:
        return file.read()


def img(name):
    return os.path.join(HERE, "img", name)


# ---------- ПР1 ----------

def work1(r):
    r.h1("Практическая работа №1. Преобразование НКА в ДКА")
    r.h2("Цель работы")
    r.p("Освоить алгоритм построения подмножеств, который по недетерминированному конечному "
        "автомату строит эквивалентный ему детерминированный, и реализовать этот алгоритм "
        "на языке Python.")
    r.h2("Задание")
    r.p("Написать на Python программу, которая читает описание недетерминированного конечного "
        "автомата (НКА): множество состояний, входной алфавит, функцию переходов, начальное и "
        "конечные состояния, — и строит детерминированный конечный автомат (ДКА), распознающий тот "
        "же язык. Ввод — из текстового файла или с клавиатуры, вывод — таблица переходов ДКА с "
        "понятными именами состояний. Подготовить не менее двух собственных примеров НКА (один "
        "с 4–5 состояниями) и проверить результат вручную.")
    r.h2("Краткие теоретические сведения")
    r.p("Конечный автомат задаётся пятёркой (Q, Σ, δ, q0, F), где Q — конечное множество состояний, "
        "Σ — входной алфавит, δ — функция переходов, q0 — начальное состояние, F — множество "
        "конечных состояний. У ДКА функция переходов однозначна: δ: Q × Σ → Q. У НКА по паре "
        "«состояние, символ» можно перейти в любое состояние из некоторого множества, в том числе "
        "пустого: δ: Q × Σ → 2^Q. НКА принимает слово, если хотя бы один путь по этому слову "
        "заканчивается в конечном состоянии.")
    r.p("По теореме Рабина — Скотта для любого НКА существует эквивалентный ДКА. Его строят методом "
        "подмножеств: состояние ДКА — это множество S состояний НКА, в которых автомат может "
        "находиться после прочтения префикса. Переход ДКА определяется как объединение переходов "
        "НКА: δ'(S, a) = ∪ δ(q, a) по всем q из S. Начальное состояние ДКА — {q0}, конечными "
        "считаются множества, содержащие хотя бы одно конечное состояние НКА.")
    r.p("Подмножеств у n состояний 2^n, но большинство из них обычно недостижимо. Поэтому новые "
        "состояния порождаются только по мере обхода из {q0}, а пустое множество, если оно "
        "встретилось, становится обычным состоянием-ловушкой: из него все переходы ведут в него же.")

    r.h2("Ход работы")
    r.h3("Формат входных данных")
    t_format = r.peek("table")
    r.p(f"Автомат описывается текстом по одной записи в строке (Таблица {t_format}). Всё, что "
        "стоит после символа #, считается комментарием. При ошибке в описании программа "
        "сообщает номер строки: неизвестное состояние, символ вне алфавита, повтор раздела и т. п. "
        "Без аргумента программа читает описание с клавиатуры до строки end.")
    r.table("Формат описания автомата", ["Запись", "Смысл"], [
        ["states: p0 p1 p2", "все состояния через пробел"],
        ["alphabet: a b c", "входной алфавит"],
        ["start: p0", "единственное начальное состояние"],
        ["final: p2 p4", "конечные состояния"],
        ["p0 a -> p0 p1", "переход: из p0 по a в множество {p0, p1}"],
        ["p1 b -> -", "переход в пустое множество (строку можно не писать)"],
    ], widths=[6, 10], mono_cols=(0,))
    r.p("Тот же формат читает программа ПР2, поэтому построенный ДКА можно сохранить ключом --save "
        "и сразу минимизировать.", before=6)

    r.h3("Алгоритм")
    r.numbered([
        "Прочитать и проверить описание НКА. Переходы хранятся в словаре delta: ключ — пара "
        "(состояние, символ), значение — множество состояний.",
        "Создать начальное состояние ДКА {q0} (тип frozenset, чтобы множество могло быть ключом "
        "словаря), дать ему имя A и поставить в очередь.",
        "Взять из очереди очередное множество S. Для каждого символа a вычислить "
        "T = move(S, a) — объединение delta[(q, a)] по q из S.",
        "Если T встречается впервые, дать ему следующее имя (B, C, …) и поставить в очередь. "
        "Записать переход ДКА (имя S, a) → имя T.",
        "Повторять шаги 3–4, пока очередь не опустеет. Очередь в ширину гарантирует, что "
        "строятся только достижимые подмножества.",
        "Объявить конечными все множества, пересекающиеся с F, и вывести таблицу переходов: "
        "имя состояния, его состав в терминах НКА и переходы.",
    ])
    r.p("Для проверки добавлен ключ --check N: программа моделирует НКА (множество текущих "
        "состояний) и ДКА (одно состояние) на всех словах длины не больше N и сравнивает ответы.")

    r.h3("Пример 1: НКА с пятью состояниями")
    fig = r.peek("figure")
    r.p("Язык — слова над алфавитом {a, b, c}, которые содержат подслово «ac» или заканчиваются "
        f"на «bb». Граф НКА приведён на Рисунке {fig}: из p0 автомат «угадывает», где начнётся "
        "подслово ac (ветка p1, p2) или окончание bb (ветка p3, p4).")
    r.figure(img("nfa1.png"), "Граф НКА примера 1 (двойной круг — конечное состояние)", 12)
    r.table("Таблица переходов НКА примера 1", ["Состояние", "a", "b", "c"], [
        ["→ p0", "{p0, p1}", "{p0, p3}", "{p0}"],
        ["p1", "∅", "∅", "{p2}"],
        ["p2 *", "{p2}", "{p2}", "{p2}"],
        ["p3", "∅", "{p4}", "∅"],
        ["p4 *", "∅", "∅", "∅"],
    ], widths=[3.5, 4, 4, 4])
    t_check = r.peek("table")
    r.p(f"Ручное построение ДКА показано в Таблице {t_check}: каждый переход — объединение "
        "строк таблицы НКА для состояний, входящих в подмножество.", before=6)
    nfa = {"states": ["p0", "p1", "p2", "p3", "p4"], "alphabet": ["a", "b", "c"],
           "delta": {("p0", "a"): {"p0", "p1"}, ("p0", "b"): {"p0", "p3"}, ("p0", "c"): {"p0"},
                     ("p1", "c"): {"p2"}, ("p2", "a"): {"p2"}, ("p2", "b"): {"p2"},
                     ("p2", "c"): {"p2"}, ("p3", "b"): {"p4"}}}
    names = {"p0": "A", ("p0", "p1"): "B", ("p0", "p3"): "C", ("p0", "p2"): "D",
             ("p0", "p3", "p4"): "E", ("p0", "p1", "p2"): "F", ("p0", "p2", "p3"): "G",
             ("p0", "p2", "p3", "p4"): "H"}
    rows = []
    for key, name in names.items():
        subset = (key,) if isinstance(key, str) else key
        cells = [f"{name} = {{{', '.join(subset)}}}"]
        for symbol in nfa["alphabet"]:
            parts = []
            union = set()
            for q in subset:
                target = nfa["delta"].get((q, symbol), set())
                union |= target
                parts.append("{" + ", ".join(sorted(target)) + "}" if target else "∅")
            ordered = tuple(q for q in nfa["states"] if q in union)
            target_name = names[ordered[0]] if len(ordered) == 1 else names[ordered]
            cells.append(" ∪ ".join(parts) + f"\n= {target_name}")
        rows.append(cells)
    r.table("Ручное вычисление переходов ДКА примера 1", ["Состояние ДКА", "a", "b", "c"], rows,
            widths=[4.2, 4.2, 4.2, 4.2], font_size=11)
    r.p("Конечными получились D, E, F, G, H — в них есть p2 или p4. Проверка на словах: «cac» — "
        "A → A → B → D, принято (есть ac); «abb» — A → B → C → E, принято (окончание bb); "
        "«bba» — A → C → E → B, отвергнуто, что верно: ac нет, а слово кончается на a. "
        "Ручной результат совпал с выводом программы (Листинг "
        f"{r.peek('listing')}), а ключ --check подтвердил совпадение ответов НКА и ДКА на всех "
        "9841 словах длины не больше 8.", before=6)
    r.listing("Вывод программы для примера 1 (python pr1.py examples/nfa1.txt --check 8)",
              run("pr1.py", "examples/nfa1.txt", "--check", "8"))

    r.h3("Пример 2: НКА с пустыми переходами")
    r.p("Язык — слова над {0, 1} вида «непустой блок нулей, единица, затем любое число пар 01», "
        "то есть 0⁺1(01)*. Пример выбран так, чтобы при детерминизации появилось пустое "
        "множество: из s0 по символу 1 переходов нет.")
    r.table("Таблица переходов НКА примера 2", ["Состояние", "0", "1"], [
        ["→ s0", "{s0, s1}", "∅"], ["s1", "∅", "{s2}"], ["s2 *", "{s1}", "∅"],
    ], widths=[4, 5, 5])
    r.p("Ручное построение: A = {s0}; A по 0 — {s0, s1} = B, по 1 — ∅ = C (ловушка). "
        "B по 0 — {s0, s1} ∪ ∅ = B, по 1 — ∅ ∪ {s2} = {s2} = D. C по любому символу — C. "
        "D по 0 — {s1} = E, по 1 — ∅ = C. E по 0 — C, по 1 — {s2} = D. Конечное состояние одно — D. "
        f"Граф ДКА приведён на Рисунке {r.peek('figure')}.", before=6)
    r.figure(img("dfa2.png"), "Граф ДКА, полученного из НКА примера 2 (C — ловушка ∅)", 13)
    r.listing("Вывод программы для примера 2 (python pr1.py examples/nfa2.txt --check 10)",
              run("pr1.py", "examples/nfa2.txt", "--check", "10"))

    r.h3("Листинг программы")
    r.listing("Программа pr1.py", source("pr1.py"))
    r.h2("Результаты")
    r.p("Программа построила ДКА с 8 состояниями для примера 1 и с 5 состояниями (включая "
        "ловушку) для примера 2. Оба результата совпали с ручным расчётом, а перебор слов "
        "(9841 и 2047 слов) не нашёл ни одного расхождения между НКА и ДКА. Неверное описание, "
        "например символ вне алфавита, отклоняется с указанием строки.")
    r.h2("Вывод")
    r.p("Реализован алгоритм построения подмножеств с обходом только достижимых состояний. "
        "Из 2^5 = 32 возможных подмножеств в примере 1 понадобилось лишь 8. Пустое множество "
        "обрабатывается как обычное состояние-ловушка, поэтому ДКА всегда получается полным. "
        "Полученный ДКА сохраняется в формате, который читает программа минимизации из ПР2.")


# ---------- ПР2 ----------

def work2(r):
    r.h1("Практическая работа №2. Минимизация ДКА")
    r.h2("Цель работы")
    r.p("Изучить алгоритм минимизации детерминированного конечного автомата и реализовать на "
        "Python программу, строящую минимальный ДКА, эквивалентный исходному.")
    r.h2("Задание")
    r.p("Программа читает множество состояний, алфавит, переходы, начальное и конечные состояния "
        "ДКА, удаляет недостижимые состояния, затем разбивает оставшиеся на классы эквивалентности, "
        "начиная с разбиения {конечные, неконечные}, и показывает промежуточные разбиения по "
        "шагам. Нужно не менее двух собственных примеров, в одном из них должны быть и "
        "эквивалентные, и недостижимые состояния.")
    r.h2("Краткие теоретические сведения")
    r.p("Состояние недостижимо, если в него нельзя попасть из начального ни по какому слову. "
        "Такие состояния не влияют на язык и удаляются обходом графа переходов в ширину.")
    r.p("Состояния p и q эквивалентны, если для любого слова w автомат, начав из p и из q, "
        "либо в обоих случаях заканчивает в конечном состоянии, либо в обоих — нет. Эквивалентные "
        "состояния можно склеить. По теореме Майхилла — Нероуда минимальный ДКА для языка "
        "единствен с точностью до переименования состояний.")
    r.p("Классы эквивалентности находят последовательным уточнением разбиения. П0 = {F, Q \\ F}: "
        "конечные и неконечные состояния различаются пустым словом. Два состояния остаются в одной "
        "группе П(k+1), если они были в одной группе Пk и по каждому символу переходят в одну и ту "
        "же группу Пk. Набор номеров групп, куда ведут переходы, назовём подписью состояния. "
        "Когда очередное уточнение не меняет разбиение, группы и есть классы эквивалентности. "
        "Шагов не больше числа состояний.")
    r.h2("Ход работы")
    r.h3("Алгоритм")
    r.numbered([
        "Прочитать ДКА в формате ПР1 и проверить, что каждый переход ведёт ровно в одно "
        "состояние. Если для какой-то пары (состояние, символ) перехода нет, добавить ловушку TRAP.",
        "Обходом в ширину из начального состояния найти достижимые состояния и удалить остальные.",
        "Построить П0 из неконечных и конечных состояний (пустые группы не включаются).",
        "Для каждого состояния вычислить подпись относительно текущего разбиения и разделить "
        "каждую группу на подгруппы с одинаковой подписью. Таблица подписей печатается на каждом шаге.",
        "Если число групп не изменилось, остановиться, иначе повторить шаг 4.",
        "Каждый класс сделать одним состоянием q0, q1, … (имена выдаются обходом от класса "
        "начального состояния). Переходы класса берутся у любого его представителя, класс "
        "конечный, если в нём есть конечные состояния.",
    ])

    r.h3("Пример 1: эквивалентные и недостижимые состояния")
    r.p("Взят ДКА, построенный в ПР1 для примера 1, и к нему добавлены состояния I и J, в которые "
        "нельзя попасть из A (I по b ведёт в A, но не наоборот).")
    r.table("Исходный ДКА примера 1", ["Состояние", "a", "b", "c"], [
        ["→ A", "B", "C", "A"], ["B", "B", "C", "D"], ["C", "B", "E", "A"], ["D *", "F", "G", "D"],
        ["E *", "B", "E", "A"], ["F *", "F", "G", "D"], ["G *", "F", "H", "D"], ["H *", "F", "H", "D"],
        ["I", "J", "A", "I"], ["J *", "J", "J", "D"],
    ], widths=[3.5, 3.5, 3.5, 3.5])
    r.p("Ручной расчёт. Шаг 1: из A достижимы B, C (по a, b), из B — D, из C — E, из D — F, G, "
        "из G — H; I и J не достижимы и удаляются. Шаг 2: П0 = {A, B, C} {D, E, F, G, H}. "
        "Подписи относительно П0 (группа неконечных — P0, конечных — P1): A — (P0, P0, P0), "
        "B — (P0, P0, P1), C — (P0, P1, P0), значит, A, B и C попадают в разные группы. Среди "
        "конечных D, F, G, H имеют подпись (P1, P1, P1), а E — (P0, P1, P0), так как E по a "
        "уходит в B. Получаем П1 = {A} {B} {C} {D, F, G, H} {E}. На следующем шаге D, F, G, H "
        "по всем символам остаются в своей группе, разбиение не меняется. Итог: 5 состояний, "
        "класс {D, F, G, H} — «подслово ac уже встретилось, принимается любой хвост».", before=6)
    r.figure(img("dfa1_min.png"), "Минимальный ДКА примера 1 (q3 = {D, F, G, H})", 13)
    r.listing("Вывод программы для примера 1 (python pr2.py examples/dfa1.txt --check 8)",
              run("pr2.py", "examples/dfa1.txt", "--check", "8"))

    r.h3("Пример 2: счётчик по модулю 6")
    r.p("ДКА считает буквы x по модулю 6 (состояния c0 … c5, буква y ничего не меняет) и "
        "принимает слова, в которых число x делится на 3. Для такого языка хватает счёта по "
        "модулю 3. Ручной расчёт: П0 = {c1, c2, c4, c5} {c0, c3}; по x из c2 и c5 автомат "
        "попадает в конечную группу, а из c1 и c4 — нет, поэтому П1 = {c1, c4} {c2, c5} {c0, c3}. "
        "На следующем шаге разбиение не меняется: остаток 0, 1, 2 — три состояния.")
    r.listing("Вывод программы для примера 2 (python pr2.py examples/dfa2.txt --check 8)",
              run("pr2.py", "examples/dfa2.txt", "--check", "8"))
    r.h3("Пример 3: ДКА, который уже минимален")
    r.p("ДКА из ПР1 (пример 2). За два уточнения каждая группа распадается на отдельные "
        "состояния, значит, эквивалентных состояний нет, и автомат минимален. Это видно и "
        "вручную: B и E различаются символом 0 (B остаётся в B, E уходит в ловушку C), "
        "A и C — символом 0 (A идёт в B, откуда достижимо конечное D, C остаётся ловушкой).")
    r.listing("Вывод программы для примера 3 (python pr2.py examples/dfa3.txt --check 8)",
              run("pr2.py", "examples/dfa3.txt", "--check", "8"))
    r.h3("Листинг программы")
    r.listing("Программа pr2.py (функции чтения и печати импортируются из pr1.py)", source("pr2.py"))
    r.h2("Результаты")
    r.p("Пример 1: 10 состояний → 8 после удаления недостижимых → 5 в минимальном ДКА. "
        "Пример 2: 6 → 3. Пример 3: 5 → 5. Промежуточные разбиения, выведенные программой, "
        "совпали с ручным расчётом. Перебор всех слов длины не больше 8 подтвердил, что "
        "минимальные автоматы эквивалентны исходным.")
    r.h2("Вывод")
    r.p("Реализована минимизация ДКА в два этапа: обход в ширину отбрасывает недостижимые "
        "состояния, а уточнение разбиения по подписям склеивает эквивалентные. Таблица подписей "
        "на каждом шаге делает работу алгоритма прозрачной и упрощает ручную проверку. "
        "Программы ПР1 и ПР2 используют общий формат, поэтому их можно запускать цепочкой: "
        "НКА → ДКА → минимальный ДКА.")


# ---------- ПР3 ----------

def work3(r):
    r.h1("Практическая работа №3. Лексический анализатор")
    r.h2("Цель работы")
    r.p("Построить диаграмму состояний с действиями для лексем модельного языка своего варианта "
        "и реализовать по ней лексический анализатор в виде конечного автомата.")
    r.h2("Задание")
    r.p("Реализовать лексический анализатор на базе конечного автомата для входного языка "
        "варианта 14 (номер задания 221122). Сформировать таблицы служебных слов (TW), "
        "ограничителей (TL), идентификаторов (TI) и чисел (TN), закодировать каждую лексему "
        "парой (n, k). Сканер должен явно работать как конечный автомат — переменная текущего "
        "состояния и переходы по очередному символу, без регулярных выражений и без split. "
        "Лексические ошибки выводятся с номером строки.")
    r.h2("Краткие теоретические сведения")
    r.p("Лексический анализатор группирует символы исходного текста в лексемы — минимальные "
        "смысловые единицы: служебные слова, ограничители, числа и идентификаторы. Пробелы и "
        "комментарии при этом отбрасываются. Лексемы описываются регулярными грамматиками, "
        "поэтому распознаются конечным автоматом.")
    r.p("Каждая лексема заменяется парой (n, k), где n — номер таблицы, k — номер лексемы в ней. "
        "Таблицы TW и TL постоянные, TI и TN заполняются во время анализа: процедура put "
        "добавляет лексему, если её ещё нет.")
    r.p("Автомат удобно задавать диаграммой состояний с действиями. Каждая дуга помечена "
        "символами, по которым выполняется переход, и действиями: gc — прочитать следующий "
        "символ, nill — очистить буфер, add — добавить символ в буфер, look — найти лексему в "
        "таблице, put — записать в таблицу, out — выдать пару (n, k). Начальное состояние H, "
        "V — успешный выход, ER — ошибка.")
    r.h2("Ход работы")
    r.h3("Описание входного языка (вариант 14, задание 221122)")
    r.table("Выбор конструкций по цифрам номера задания", ["Цифра", "Таблица методички", "Конструкция"], [
        ["2", "5.1–5.4 операции", "отношения != == < <= > >=; сложение + - ||;\nумножение * / &&; унарная !"],
        ["2", "5.5 структура программы", "{ {/ (описание | оператор) ; /} }"],
        ["1", "5.6 описание переменных", "идентификатор {, идентификатор} : тип"],
        ["1", "5.7 типы данных", "% — целый, ! — действительный, $ — логический"],
        ["2", "5.8–5.14 операторы", "begin … end; := ; if (…) … else …;\nfor … to … step … next; while (…) …;\nreadln …; writeln …"],
        ["2", "5.15 комментарии", "/* … */"],
    ], widths=[1.8, 5.2, 9.5])
    r.p("Полное описание языка в РБНФ приведено в Листинге "
        f"{r.peek('listing')}. Числа записываются по общим правилам методички: двоичные (суффикс "
        "B), восьмеричные (O), десятичные (необязательный D), шестнадцатеричные (начинаются с "
        "цифры, суффикс H) и действительные (с точкой и/или порядком E).", before=6)
    grammar = source("README.md")
    start = grammar.index("<программа>")
    grammar = grammar[start:grammar.index("```", start)]
    r.listing("Входной язык варианта 221122 в РБНФ", grammar)
    r.p("При совмещении таблиц приняты два толкования. Точка с запятой в описании (таблица 5.6) "
        "совпадает с разделителем из структуры программы (таблица 5.5), поэтому описание "
        "записывается так: a, b : %;. Знак ! обозначает и тип «действительный», и логическое "
        "отрицание: для лексического анализатора это одна лексема, а синтаксический различает её "
        "по месту в программе.", before=6)

    r.h3("Таблицы лексем")
    tables = pr3.new_tables()
    r.table("Таблица служебных слов TW (n = 1)", ["k", "Слово", "k", "Слово"],
            [[i + 1, w, i + 8, tables[pr3.TW][i + 7] if i + 7 < len(tables[pr3.TW]) else ""]
             for i, w in enumerate(tables[pr3.TW][:7])], widths=[1.5, 5, 1.5, 5])
    tl = tables[pr3.TL]
    half = (len(tl) + 1) // 2
    r.table("Таблица ограничителей TL (n = 2)", ["k", "Лексема", "k", "Лексема"],
            [[i + 1, tl[i], i + 1 + half if i + half < len(tl) else "",
              tl[i + half] if i + half < len(tl) else ""] for i in range(half)],
            widths=[1.5, 5, 1.5, 5], mono_cols=(1, 3))
    r.p("Таблица идентификаторов TI (n = 4) хранит имена в порядке первого появления. Таблица "
        "чисел TN (n = 3) хранит запись числа, его значение в десятичной системе и тип (% или !). "
        "Одинаковые значения одного типа, например 10, 1010B и 0AH, хранятся одной записью: перевод "
        "в десятичную систему (translate) выполняется до поиска в таблице.", before=6)

    r.h3("Диаграмма состояний с действиями")
    r.p("Состояния автомата: H — начало лексемы, ID — идентификатор или служебное слово, NM — "
        "блок состояний автомата чисел, C1–C3 — распознавание комментария, M1–M7 — ограничители "
        "из одного или двух символов, OG — прочие ограничители, V — выход, ER — ошибка. "
        f"Переходы основного автомата с действиями сведены в Таблицу {r.peek('table')}.")
    r.table("Переходы основного автомата", ["Состояние", "Символ", "Действия", "Следующее"], [
        ["H", "пробел, таб, перевод строки", "gc", "H"],
        ["H", "конец текста", "—", "V"],
        ["H", "буква", "nill, add, gc", "ID"],
        ["H", "0, 1 / 2..7 / 8, 9 / «.»", "nill, add, gc", "N2 / N8 / N10 / P1"],
        ["H", "«/»", "nill, gc", "C1"],
        ["H", "< > ! = : & |", "nill, add, gc", "M1 … M7"],
        ["H", "иной символ", "nill", "OG"],
        ["ID", "буква, цифра", "add, gc", "ID"],
        ["ID", "иной", "look(TW) ≠ 0: out(1, k);\nиначе put(TI), out(4, k)", "H"],
        ["C1", "«*»", "gc", "C2"],
        ["C1", "иной", "out(2, «/»)", "H"],
        ["C2", "«*» / конец текста / иной", "gc / — / gc", "C3 / ER / C2"],
        ["C3", "«/» / «*» / конец текста / иной", "gc / gc / — / gc", "H / C3 / ER / C2"],
        ["M1 … M7", "второй символ пары\n(<= >= != == := && ||)", "gc, out(2, k)", "H"],
        ["M1, M2, M3, M5", "иной", "out(2, k) для < > ! :", "H"],
        ["M4, M6, M7", "иной", "одиночные = & | недопустимы", "ER"],
        ["OG", "символ из TL", "out(2, k), gc", "H"],
        ["OG", "символа нет в TL", "—", "ER"],
    ], widths=[2.8, 5.2, 5.2, 3.3], font_size=11)

    r.p(f"Та же информация в виде диаграммы — на Рисунке {r.peek('figure')}. Текст диаграммы "
        "для Mermaid и Graphviz лежит в файлах docs/lexer_fsm.mmd и docs/lexer_fsm.dot.")
    r.figure(img("lexer_fsm.png"), "Диаграмма состояний с действиями лексического анализатора", 16.5)
    r.p("Автомат распознавания чисел задан таблицей NUMBER_FSM прямо в коде (Таблица "
        f"{r.peek('table')}). Его сложность в том, что буквы B, D и E — одновременно суффиксы "
        "(двоичное, десятичное, порядок) и шестнадцатеричные цифры, поэтому окончательный вид "
        "числа становится ясен только на его границе. Например, 12E3 — действительное 12000, "
        "а 12E3H — шестнадцатеричное. Классы символов: 01, 27 (цифры 2..7), 89, буквы B, O, D, "
        "E, H, X (A, C, F), L (прочие буквы), «.», S (+ или -), END (прочие символы — граница). "
        "Знак «fin(вид)» означает, что число закончено: выполняются translate или convert, "
        "put(TN) и out(3, k), а символ остаётся для состояния H. Пустая клетка — переход в ER "
        "(неверное число). Во всех непустых переходах выполняются add, gc.", before=6)
    classes = ["01", "27", "89", "B", "O", "D", "E", "H", "X", ".", "S", "END"]
    rows = []
    for state, row in pr3.NUMBER_FSM.items():
        cells = [state]
        for cls in classes:
            action = row.get(cls)
            if action is None:
                cells.append("")
            elif isinstance(action, tuple):
                cells.append(f"fin\n{action[1]}")
            else:
                cells.append(action)
        rows.append(cells)
    r.table("Переходы автомата чисел (NM); буква L везде ведёт в ER",
            ["Сост."] + classes, rows, widths=[1.5] + [1.25] * 12, font_size=9)
    r.p("Конечные виды: dec — десятичное без суффикса, decD — с суффиксом D, bin, oct, hex, "
        "real. Тип: у целых %, у действительных !.", before=6)

    r.h3("Реализация")
    r.bullets([
        "класс Scanner хранит текущий символ CH, буфер S, номер строки и реализует действия "
        "gc, nill, add, out;",
        "каждое состояние диаграммы — отдельная функция state_h, state_id, state_c1 и т. д., "
        "которая по текущему символу выполняет действия и возвращает следующее состояние;",
        "функция scan — главный цикл автомата: while state != \"V\" выбирает обработчик по "
        "значению переменной state;",
        "классы символов определяются сравнениями (\"a\" <= ch <= \"z\"), без регулярных "
        "выражений и без split;",
        "переход в ER оформлен исключением LexicalError с номером строки: недопустимый символ, "
        "незакрытый комментарий (строка начала комментария), неверное число, одиночные = & |.",
    ])
    r.listing("Программа pr3.py", source("pr3.py"))
    r.h2("Результаты")
    r.p("Для программы 2 из набора тестов (используются все формы записи чисел, все операции "
        "и комментарии) анализатор выдал последовательность лексем и заполненные таблицы "
        f"(Листинг {r.peek('listing')}). Видно, что 1010B, 17O, 0FFH и 12D переведены в "
        "десятичную систему, а действительные числа получили тип !.")
    r.listing("Вывод python pr3.py tests/ok2_numbers.txt", run("pr3.py", "tests/ok2_numbers.txt"))
    rows = []
    for name, what in [("err_lex1_symbol.txt", "символ # не входит в язык"),
                       ("err_lex2_comment.txt", "комментарий /* не закрыт"),
                       ("err_lex3_number.txt", "в восьмеричном числе цифра 9")]:
        rows.append([name, what, run("pr3.py", f"tests/{name}")])
    r.table("Лексические ошибки", ["Тест", "Ошибка", "Вывод программы"], rows,
            widths=[4, 4, 8.5], font_size=11)
    r.h2("Вывод")
    r.p("Построен лексический анализатор языка варианта 221122 в виде явного конечного автомата. "
        "Главная трудность — распознавание чисел, где одни и те же буквы служат и суффиксами, и "
        "шестнадцатеричными цифрами. Она решена отдельной таблицей переходов, в которой решение о "
        "виде числа принимается на его границе. Все четыре таблицы лексем формируются по ходу "
        "анализа, ошибки сообщаются с номером строки.")


# ---------- ПР4 ----------

def work4(r):
    r.h1("Практическая работа №4. Синтаксический анализатор")
    r.h2("Цель работы")
    r.p("Реализовать синтаксический анализатор входного языка методом рекурсивного спуска и "
        "дополнить его семантическими проверками.")
    r.h2("Задание")
    r.p("Реализовать синтаксический анализатор языка варианта 14 (задание 221122), который "
        "получает поток лексем от лексического анализатора ПР3. Метод — рекурсивный спуск, одна "
        "процедура на каждый нетерминал. Выполнить семантические проверки: переменная описана "
        "ровно один раз; используются только описанные переменные; типы в присваивании и "
        "операциях совместимы, условие if и while логического типа (через стек типов). "
        "Сообщение об ошибке содержит её вид (синтаксическая или семантическая), строку и то, "
        "что ожидалось.")
    r.h2("Краткие теоретические сведения")
    r.p("Синтаксис языков программирования описывается контекстно-свободными грамматиками. В "
        "методе рекурсивного спуска для каждого нетерминала пишется процедура, которая начиная с "
        "текущей лексемы распознаёт выводимую из него подцепочку: терминалы сравниваются с "
        "лексемой, нетерминалам соответствуют вызовы процедур. Разбор идёт сверху вниз и строит "
        "левосторонний вывод. Метод применим, если альтернативы одного нетерминала различаются по "
        "первой лексеме. Повторения {…} из РБНФ реализуются циклами while.")
    r.p("Контекстные условия (описание переменных, типы) грамматикой не выражаются и "
        "проверяются семантическими процедурами, встроенными в процедуры разбора. Таблица "
        "идентификаторов дополняется полями «описан» и «тип». Выражения проверяются с помощью "
        "стека: в него кладутся типы операндов и знаки операций, а процедура checkop снимает "
        "тип2, операцию и тип1, находит тип результата в таблице двуместных операций TOP и кладёт "
        "его обратно. После разбора выражения на вершине стека остаётся его тип.")
    r.h2("Ход работы")
    r.h3("Грамматика с семантическими действиями")
    r.p("Синтаксис взят из РБНФ ПР3 (Листинг 3.1). Ниже он записан вместе с семантическими "
        "процедурами в угловых скобках.")
    r.listing("Правила грамматики с семантическими процедурами", """\
PROG   -> "{" ITEM ";" {ITEM ";"} "}"
ITEM   -> DESCR | OPER        (выбор по следующей лексеме: "," или ":" — описание)
DESCR  -> <inst(0)> ID <instl> {"," ID <instl>} ":" TYPE <dec(TYPE)>
TYPE   -> "%" | "!" | "$"
OPER   -> begin OPER {";" OPER} end
        | ID <checkid> ":=" EXPR <eqtype>
        | if "(" EXPR <eqbool> ")" OPER [else OPER]
        | for ID <checkid> ":=" EXPR <eqtype> <тип % > to EXPR <eqint>
              [step EXPR <eqint>] OPER next
        | while "(" EXPR <eqbool> ")" OPER
        | readln ID <checkid> {"," ID <checkid>}
        | writeln EXPR {"," EXPR}
EXPR   -> ADD  {("!=" | "==" | "<" | "<=" | ">" | ">=") <inst(op)> ADD  <checkop>}
ADD    -> MULT {("+" | "-" | "||") <inst(op)> MULT <checkop>}
MULT   -> FACT {("*" | "/" | "&&") <inst(op)> FACT <checkop>}
FACT   -> ID <checkid> | NUM <inst(тип числа)> | (true | false) <inst($)>
        | "!" FACT <checknot> | "(" EXPR ")\"""")
    r.p("Конфликт метода рекурсивного спуска один: описание и присваивание начинаются с "
        "идентификатора. Он снимается просмотром следующей лексемы. Если это «,» или «:», "
        "разбирается описание, иначе — оператор. Лексема := отличается от «:» уже на уровне "
        "лексического анализатора. Висячий else относится к ближайшему if.", before=6)
    r.table("Процедуры анализатора", ["Нетерминал", "Процедура", "Что делает"], [
        ["PROG", "program", "скобки { }, список ITEM через «;», конец текста"],
        ["ITEM", "item", "выбор между описанием и оператором"],
        ["DESCR", "description, id_list", "список имён в стек, тип, dec"],
        ["TYPE", "data_type", "% | ! | $"],
        ["OPER", "operator", "выбор оператора по первой лексеме"],
        ["составной", "compound", "begin … end"],
        ["присваивание", "assignment", ":= и проверка eqtype"],
        ["условный", "conditional", "if (…) … [else …], eqbool"],
        ["цикл for", "for_loop", "переменная %, to, step, next"],
        ["цикл while", "while_loop", "while (…) …, eqbool"],
        ["ввод / вывод", "input_statement, output_statement", "readln, writeln"],
        ["EXPR, ADD, MULT, FACT", "expression, operand, term, factor", "выражения и стек типов"],
    ], widths=[3.5, 6, 7])

    r.h3("Семантические проверки")
    r.bullets([
        "обработка описаний: id_list кладёт в стек маркер 0 и номера имён в TI, dec снимает их "
        "до маркера и отмечает «описан = 1» и тип, повторное описание — ошибка (decid);",
        "checkid: при каждом использовании имя должно быть уже описано, иначе ошибка, а его тип "
        "кладётся в стек;",
        "checkop и checknot: типы операндов проверяются по таблице TOP, операция ! требует тип $;",
        "eqtype: в присваивании типы совпадают, допускается только присваивание целого "
        "действительному;",
        "eqbool: условие if и while должно иметь тип $;",
        "eqint: переменная цикла for, выражения to и step — целого типа.",
    ])
    top = {}
    for (op, t1, t2), res in pr4.OPERATIONS.items():
        top.setdefault((t1, t2, res), []).append(op)
    rows = [[" ".join(ops), t1, t2, res] for (t1, t2, res), ops in top.items()]
    r.table("Таблица двуместных операций TOP", ["Операции", "Тип 1", "Тип 2", "Результат"], rows,
            widths=[6.5, 3, 3, 3])
    trace_program = "{\n  a, b : %;\n  x : !;\n  x := a + 5 * b;\n}\n"
    path = os.path.join(ROOT, "tests", "_trace_example.txt")
    with open(path, "w", encoding="utf-8") as file:
        file.write(trace_program)
    trace = run("pr4.py", "tests/_trace_example.txt", "--trace")
    os.remove(path)
    lines = [line.strip() for line in trace.splitlines() if "стек:" in line]
    expr_lines = lines[lines.index(next(l for l in lines if l.startswith("inst(!)"))):]
    rows = []
    for line in expr_lines:
        action, stack = line.split("стек:")
        rows.append([action.strip(), stack.strip() or "пусто"])
    r.p(f"Динамика стека при проверке присваивания x := a + 5 * b (x — действительная, a и b — "
        f"целые) показана в Таблице {r.peek('table')}. Она получена ключом --trace. Сначала "
        "умножение 5 * b даёт %, затем a + % даёт %, и eqtype разрешает присвоить целое "
        "действительной переменной.", before=6)
    r.table("Содержимое стека при разборе x := a + 5 * b", ["Действие", "Стек (вершина справа)"],
            rows, widths=[7, 7], mono_cols=(0, 1), font_size=11)
    r.listing("Программа pr4.py", source("pr4.py"))

    r.h2("Результаты")
    r.p("Набор тестов: три правильные программы, вместе покрывающие все конструкции языка, и "
        "11 программ с ошибками — 3 лексические, 3 синтаксические и 5 семантических. Все тесты "
        "запускаются скриптом run_tests.py, фактический вывод сохраняется в tests/outputs.txt.")
    for name, title in [("ok1_factorial.txt", "Программа 1: факториал и сумма ряда (for, step, составной оператор)"),
                        ("ok2_numbers.txt", "Программа 2: все формы чисел, отношения и логические операции"),
                        ("ok3_gcd.txt", "Программа 3: НОД (while, вложенные if-else)")]:
        r.listing(title, source(f"tests/{name}"))
        r.listing(f"Вывод python pr4.py tests/{name}", run("pr4.py", f"tests/{name}"))
    rows = []
    for name, what in [
        ("err_lex1_symbol.txt", "недопустимый символ #"),
        ("err_lex2_comment.txt", "незакрытый комментарий"),
        ("err_lex3_number.txt", "неверное число 129O"),
        ("err_syn1_semicolon.txt", "нет «;» после a := 1"),
        ("err_syn2_next.txt", "цикл for без next"),
        ("err_syn3_paren.txt", "условие if без скобок"),
        ("err_sem1_redeclared.txt", "b описана дважды"),
        ("err_sem2_undeclared.txt", "total не описана"),
        ("err_sem3_types.txt", "a (%) := x * 2 (!)"),
        ("err_sem4_condition.txt", "while (n), n целое"),
        ("err_sem5_operation.txt", "a && b для целых"),
    ]:
        rows.append([name, what, run("pr4.py", f"tests/{name}")])
    r.table("Программы с ошибками и вывод анализатора", ["Тест", "Что неверно", "Вывод программы"],
            rows, widths=[4.3, 3.7, 8.5], font_size=10)
    r.p("Каждая ошибка обнаружена в нужной строке, и сообщение называет её вид и то, что "
        "ожидалось. Анализ прекращается на первой ошибке, как в процедуре err_proc из методички.",
        before=6)
    r.h2("Вывод")
    r.p("Реализован синтаксический анализатор языка варианта 221122 методом рекурсивного спуска: "
        "по одной процедуре на нетерминал, повторения РБНФ записаны циклами, единственный "
        "конфликт (описание или присваивание) снят просмотром на одну лексему вперёд. "
        "Семантический анализ совмещён с синтаксическим. Обработка описаний и стек типов "
        "устроены как в методичке, а таблица двуместных операций вынесена в данные, поэтому "
        "правила типов легко менять. Вместе с лексическим анализатором из ПР3 программа "
        "образует распознаватель модельного языка.")


# Отчёты сдаются раздельно: ПР1, ПР2 и общий ПР3-4 (лексер и парсер — один распознаватель)
REPORTS = [
    ("Отчет_ПР1_Мирзоян.docx", [(1, work1)]),
    ("Отчет_ПР2_Мирзоян.docx", [(2, work2)]),
    ("Отчет_ПР3-4_Мирзоян.docx", [(3, work3), (4, work4)]),
]


def build(template, out_path, works):
    """Один отчёт: титульный лист из шаблона + выбранные работы.
    Номера таблиц, рисунков и листингов — по номеру работы (Таблица 3.1, Листинг 4.2)."""
    doc = load_template(template)
    fill_title(doc)
    setup_heading_styles(doc)
    report = Report(doc)
    for number, work in works:
        report.section = number - 1      # h1 внутри work увеличит до number
        work(report)
    doc.core_properties.author = STUDENT
    doc.core_properties.title = "Отчёт о выполнении практических работ по ТФЯ"
    doc.save(out_path)
    print("Отчёт сохранён:", out_path)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--template", default=os.path.join(ROOT, "..", "Титульный лист.docx"))
    parser.add_argument("--out-dir", default=HERE)
    args = parser.parse_args()
    for name, works in REPORTS:
        build(args.template, os.path.join(args.out_dir, name), works)


if __name__ == "__main__":
    main()
