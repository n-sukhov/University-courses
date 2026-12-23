"""Комплект КУДМ.38.000. Спецификация и схема деления на общей номенклатуре.

Запуск через сценарий layout.ps1.
Чертёжные примитивы, шрифт, рамки и основные надписи определены в draw.py.
"""
from dataclasses import dataclass
from pathlib import Path

from draw import Sheet

ROOT = 'КУДМ.38.000'
TITLE = 'Редуктор с\nэлектродвигателем'
DEVELOPER = 'Университет ИТМО'
OUT = Path(__file__).resolve().parents[1] / 'tmp' / 'sheets'


@dataclass(frozen=True)
class Item:
    pos: int
    qty: int
    code: str
    name: str
    source: str
    fmt: str = ''
    sp_lines: tuple = ()
    note: str = ''


def part(pos, fmt, name):
    return Item(pos, 1, f'КУДМ.38.{pos:03d}', name, DEVELOPER, fmt)


def pin(pos, qty, dia, length):
    code = f'ISO 8734 – {dia}×{length} – A – St'
    return Item(pos, qty, code, 'Штифт цилиндрический', 'ISO',
                sp_lines=('Штифт цилиндрический', code), note=f'⌀{dia}m6')


# Для стандартных изделий обозначения указываются в графе «Наименование».
# Для каталожных изделий в графе «Примечание» приведён изготовитель.
ITEMS = (
    part(1, 'А2', 'Плата'),
    part(2, 'А3', 'Кожух'),
    part(3, 'А3', 'Шестерня'),
    part(4, 'А3', 'Колесо зубчатое'),
    part(5, 'А3', 'Колесо зубчатое'),
    part(6, 'А3', 'Вал выходной'),
    part(7, 'А3', 'Диск нажимной'),
    part(8, 'А4', 'Пружина'),
    part(9, 'А4', 'Шайба опорная'),
    part(10, 'А3', 'Поводок'),
    part(11, 'А3', 'Вал-шестерня'),
    Item(12, 3, 'ISO 7046-1 – M2×6 – 4.8 – H', 'Винт с потайной головкой', 'ISO',
         sp_lines=('Винт с потайной головкой', 'ISO 7046-1 –', 'M2×6 – 4.8 – H')),
    Item(13, 6, 'ISO 4762 – M3×35 – 8.8', 'Винт с цилиндрической головкой', 'ISO',
         sp_lines=('Винт с цилиндрической', 'головкой ISO 4762 –', 'M3×35 – 8.8')),
    Item(14, 1, 'ISO 8673 – M8×1 – 8', 'Гайка шестигранная', 'ISO',
         sp_lines=('Гайка шестигранная', 'ISO 8673 – M8×1 – 8')),
    pin(15, 1, 2, 28),
    pin(16, 2, 4, 16),
    Item(17, 2, '626-2Z', 'Подшипник радиальный', 'SKF',
         sp_lines=('Подшипник радиальный','626-2Z'), note='SKF'),
    Item(18, 2, '608-2Z', 'Подшипник радиальный', 'SKF',
         sp_lines=('Подшипник радиальный','608-2Z'), note='SKF'),
    Item(19, 1, '118752', 'Электродвигатель RE 25', 'maxon',
         sp_lines=('Электродвигатель RE 25', '№ 118752'), note='maxon'),
)


class Specification:
    """ГОСТ Р 2.106–2019, прил. А, формы 1 и 1а. Высота строки 8 мм."""
    edges = (20, 26, 32, 40, 110, 173, 183, 205)

    def __init__(self, page):
        self.page = page
        self.s = s = Sheet('A4', ROOT, TITLE, '', page=page, pages=2,
                            frame='2' if page == 1 else '2a')
        self.nrows = 24 if page == 1 else 27
        self.row = 0
        bottom = 277 - self.nrows * 8
        for x in self.edges[1:-1]:
            s.line(x, bottom, x, 292, 'frame')
        for i in range(self.nrows + 1):
            y = 277 - 8 * i
            s.line(20, y, 205, y, 'frame' if i in (0, self.nrows) else 'grid')
        for x, name in ((23, 'Формат'), (29, 'Зона'), (36, 'Поз.'), (178, 'Кол.')):
            s.text(x, 284.5, name, 2.5 if x < 32 else 3.5, angle=90)
        s.text(75, 284.5, 'Обозначение')
        s.text(141.5, 284.5, 'Наименование')
        s.text(194, 284.5, 'Приме-\nчание')

    def blank(self, n=1):
        self.row += n
        assert self.row <= self.nrows

    def put(self, col, txt, left=False, h=3.5):
        if not txt:
            return
        x, x1 = self.edges[col:col + 2]
        y = 273 - 8 * self.row
        available = x1 - x - (2.8 if left else 1.1)
        if self.s.width(txt, h) > available + .01:
            raise ValueError(f'Лист {self.page}, строка {self.row+1}, графа {col+1}: {txt}')
        self.s.text(x + 1.4 if left else (x+x1)/2, y, txt, h, 'left' if left else 'center')

    def heading(self, name):
        self.put(4, name)
        w = self.s.width(name)
        y = 270.35 - 8 * self.row
        self.s.line(141.5 - w/2, y, 141.5 + w/2, y, 'grid')
        self.blank(2)

    def document(self, fmt, kind, *lines):
        self.put(0, fmt, h=2.5)
        self.put(3, ROOT + kind, left=True)
        for line in lines:
            self.put(4, line, left=True)
            self.blank()

    def item(self, item):
        self.put(0, item.fmt, h=2.5)
        self.put(2, str(item.pos))
        if item.fmt:
            self.put(3, item.code, left=True)
        self.put(5, str(item.qty))
        self.put(6, item.note)
        for text in item.sp_lines or (item.name,):
            self.put(4, text, left=True)
            self.blank()

    def save(self):
        self.s.save(OUT / f'SP{self.page}')


def specifications():
    one = Specification(1)
    one.blank()
    one.heading('Документация')
    one.document('А1', 'СБ', 'Сборочный чертёж')
    one.document('А3', 'Е1', 'Схема деления изделия', 'на составные части')
    one.document('А4', 'ПЗ', 'Пояснительная записка')
    one.blank(2)
    one.heading('Детали')
    for item in ITEMS[:11]:
        one.item(item)
    one.save()

    two = Specification(2)
    two.blank()
    two.heading('Стандартные изделия')
    for item in ITEMS[11:16]:
        two.item(item)
    two.blank(2)
    two.heading('Прочие изделия')
    for item in ITEMS[16:]:
        two.item(item)
    two.save()


def block(s, x, y, item, w=80):
    """Строки обозначения, наименования, организации и состава.

    ГОСТ Р 2.711–2023, п. 5.2, таблица А.1. Двойная рамка покупных СЧ.
    x — левая сторона, y — середина по высоте.
    """
    purchased = item is not None and not item.fmt
    s.rect(x, y-14.5, w, 29)
    if purchased:
        s.rect(x+1, y-13.5, w-2, 27)
    off = 1 if purchased else 0
    for dy in (6.5, 0, -6.5):
        s.line(x+off, y+dy, x+w-off, y+dy, 'thin')
    s.line(x+w/2, y-6.5, x+w/2, y-14.5+off, 'thin')
    if item is None:
        body = (ROOT, TITLE.replace('\n', ' '), DEVELOPER)
        last = (f'{len(ITEMS)} позиций', f'Всего {sum(i.qty for i in ITEMS)} шт.')
    else:
        body = (item.code, item.name, item.source if item.source!='ISO' else 'Стандартное изделие')
        last = (f'Поз. {item.pos}', f'{item.qty} шт.')
    for dy, text in zip((10, 3.25, -3.25), body):
        if s.width(text) > w - 5:
            raise ValueError(f'Превышение ширины УГО: {text}')
        s.text(x+w/2, y+dy, text)
    for factor, text in zip((.25, .75), last):
        s.text(x+w*factor, y-10.25, text)


def structure():
    s = Sheet('A3', ROOT + 'Е1', TITLE + '\nСхема деления изделия\nна составные части', '')
    # У изделия один уровень входимости. Все четыре ветви относятся к нему
    # напрямую, без вымышленных промежуточных сборочных единиц.
    root_x = 219
    block(s, root_x - 50, 270, None, 100)
    bus_y = 243
    stems = (27, 123, 219, 315)
    s.line(stems[0], bus_y, stems[-1], bus_y, 'thin')
    s.line(root_x, bus_y, root_x, 255.5, 'thin')
    s.arrow(root_x, 255.5, 90, 4, 1.5)
    for x, group in zip(stems, (ITEMS[:6], ITEMS[6:11], ITEMS[11:16], ITEMS[16:])):
        s.line(x, 216-34*(len(group)-1), x, bus_y, 'thin')
        s.arrow(x, bus_y, 90, 3.5, 1.3)
        for j, item in enumerate(group):
            y = 216 - 34*j
            s.line(x, y, x+11, y, 'thin')
            s.arrow(x, y, 180, 3.5, 1.3)
            block(s, x+11, y, item)

    # Условные обозначения и расшифровка полей помещены вне дерева.
    s.rect(326, 114, 9, 9)
    s.text(340, 118.5, 'Разрабатываемая деталь', align='left')
    s.rect(326, 100, 9, 9)
    s.rect(327, 101, 7, 7)
    s.text(340, 104.5, 'Покупное изделие', align='left')
    s.text(326, 87, 'Поз. — позиция в спецификации', align='left')
    s.text(326, 78, 'шт. — количество на один редуктор', align='left')
    n, m, k = (sum(i.qty for i in part) for part in (ITEMS[:11], ITEMS[11:16], ITEMS[16:]))
    s.text(28, 23, f'На один редуктор требуется {n} деталей, {m} стандартных и {k} прочих изделий.',
           3.5, 'left')
    s.save(OUT / 'E1')


if __name__ == '__main__':
    assert tuple(i.pos for i in ITEMS) == tuple(range(1, 20))
    assert sum(i.qty for i in ITEMS) == 29
    specifications()
    structure()
