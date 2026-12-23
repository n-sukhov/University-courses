"""Подготовка команд для редактируемых листов SOLIDWORKS.

Размеры в мм, начало координат в левом нижнем углу. Исходные DXF — из
../dxf. Файлы sheets/*.sheet — производные данные для Drawings.cs.
"""
from pathlib import Path
from math import dist
import os
import sys

HERE = Path(__file__).resolve().parent
os.environ.setdefault("XDG_CACHE_HOME", str(HERE / "logs" / "cache"))
sys.path.insert(0, str(HERE / "deps"))
import ezdxf


# Номер файла: свободная зона изометрии (x1, y1, x2, y2), наибольший масштаб.
# Масштаб уточняется по реальному габариту вида. Под ним оставлена строка подписи.
VIEWS = {
    3: (36, 13, 187, 128, .5),
    5: (519, 159, 583, 239, .4),
    6: (23, 10, 63, 63, .25),
    7: (66, 11, 173, 73, 4),
    8: (65, 11, 175, 78, 1),
    9: (165, 10, 231, 117, 1),
    10: (363, 222, 411, 269, .4),
    11: (56, 14, 170, 97, 1),
    12: (152, 128, 198, 187, 1),
    13: (26, 109, 54, 156, 1),
    14: (50, 18, 170, 100, 2),
    15: (156, 77, 232, 174, 2),
}

# Вид, угол поворота, масштаб, прямоугольник внешних кромок модели.
# Разрезы и выносные элементы остаются на листе. Условные изображения
# зубьев, резьбы, осевые линии и обозначения не подменяются кромками тел.
PROJECTIONS = {
    5: [("*Front", 0, 2, 86, 158, 336, 350)],
    6: [("*Back", 180, 2, 65, 89, 315, 249)],
    10: [("*Top", 90, 4, 51, 101, 359, 245)],
    11: [("*Back", 0, 4, 45, 121, 189, 265)],
    14: [("*Front", 90, 5, 55, 122, 195, 262),
         ("*Top", 90, 5, 283, 122, 323, 262)],
}


def fmt(v):
    if isinstance(v, str):
        return v
    return f"{v:.7f}".rstrip("0").rstrip(".") or "0"


def convert(path):
    n = int(path.stem[:2])
    m = ezdxf.readfile(path).modelspace()
    w, h = m.dxf.extmax.x, m.dxf.extmax.y
    commands = []

    def put(*items):
        commands.append("\t".join(map(fmt, items)))

    put("S", w, h)
    if n in VIEWS:
        put("I", *VIEWS[n])
    views = PROJECTIONS.get(n, ())
    for i, view in enumerate(views, 1):
        put("V", i, *view)

    def geom(kind, layer, style, *pts):
        # Опорная точка контура нужна только для выбора проекции.
        group = 0
        if layer == "MAIN":
            for i, (_, _, _, x1, y1, x2, y2) in enumerate(views, 1):
                if x1-.001 <= pts[0] <= x2+.001 and y1-.001 <= pts[1] <= y2+.001:
                    group = i
                    break
        # swLineWeights_e: 1 = 0,25 мм, 4 = 0,7 мм, 5 = 1,0 мм.
        weight = 4 if layer in ("MAIN", "FRAME", "DOT") else 5 if layer == "THICK" else 1
        put(kind, group, weight, style, *pts)

    def entity(e):
        layer = e.dxf.layer.upper()
        style = 1 if layer == "DASH" else 4 if layer == "AXIS" and e.dxf.linetype.upper() != "CONTINUOUS" else 0
        kind = e.dxftype()
        if kind == "TEXT":
            assert not set("\t\n\r").intersection(e.dxf.text)
            put("T", e.dxf.insert.x, e.dxf.insert.y, e.dxf.height, e.dxf.rotation, e.dxf.text)
        elif kind == "LINE":
            if dist(e.dxf.start, e.dxf.end) > .001:
                geom("L", layer, style, *e.dxf.start.vec2, *e.dxf.end.vec2)
        elif kind == "CIRCLE":
            geom("C", layer, style, *e.dxf.center.vec2, e.dxf.radius)
        elif kind == "ARC":
            geom("A", layer, style, *e.dxf.center.vec2, *e.start_point.vec2, *e.end_point.vec2)
        elif kind == "LWPOLYLINE":
            if e.dxf.const_width and len(e) == 2:
                a, b = e.get_points("xy")
                geom("C", "DOT", 0, (a[0]+b[0])/2, (a[1]+b[1])/2, e.dxf.const_width/2)
            else:
                for child in e.virtual_entities():
                    entity(child)
        elif kind == "SOLID":
            # Заполняем головку стрелки веером коротких линий эскиза.
            tip, a, b = e.dxf.vtx0, e.dxf.vtx1, e.dxf.vtx2
            count = max(3, round(dist(a,b)/.21))
            for k in range(count + 1):
                geom("L", layer, 0, *tip.vec2, *(a+(b-a)*(k/count)).vec2)
        else:
            raise ValueError(f"{path.stem}: {kind}")

    for e in m:
        entity(e)
    dest = HERE / "sheets" / (path.stem + ".sheet")
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text("\n".join(commands) + "\n", encoding="utf-8")
    print(path.stem, len(commands), "commands")


if __name__ == "__main__":
    for source in sorted((HERE.parent / "dxf").glob("*.dxf")):
        convert(source)
