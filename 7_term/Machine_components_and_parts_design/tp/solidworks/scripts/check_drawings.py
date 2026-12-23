"""Проверка превью, экспортированных из SLDDRW. Запуск без аргументов для всех листов.

Пример: check_drawings.py 1 3 5 --verbose --render
Выводятся ошибки положения начала надписей в мм и отношение высот букв.
"""
from pathlib import Path
import argparse
import math
import statistics
import sys
from collections import Counter

HERE = Path(__file__).resolve().parent
PREVIEWS = HERE.parent / "previews"
sys.path.insert(0, str(HERE / "deps"))
import pymupdf
from fontTools.ttLib import TTFont

font = TTFont("C:/Windows/Fonts/GOST_BU.ttf")
cap = font["OS/2"].sCapHeight / font["head"].unitsPerEm
mm = 25.4 / 72


def median(values):
    return round(statistics.median(values), 3) if values else None


def clean(s):
    return "".join(s.split())


def check(path, verbose, render, strict=False):
    commands = [line.split("\t") for line in path.read_text("utf-8").splitlines()]
    source = PREVIEWS / (path.stem + ".pdf")
    if not source.exists():
        if strict:
            raise FileNotFoundError(source)
        print(path.stem, "missing PDF")
        return
    page = pymupdf.open(source)[0]
    w, h = page.rect.width * mm, page.rect.height * mm
    if abs(float(commands[0][1])-w) > .1 or abs(float(commands[0][2])-h) > .1:
        raise ValueError(f"{path.stem}: unexpected dimensions {w} x {h}")
    if render:
        folder = PREVIEWS / "rendered"
        folder.mkdir(exist_ok=True)
        pix = page.get_pixmap(matrix=pymupdf.Matrix(mm*3,mm*3))
        pix.save(folder / (path.stem + ".png"))
    actual = []
    # get_text("dict") выравнивает индексы по соседней строке при группировке.
    # get_texttrace отражает позицию первого глифа непосредственно в PDF.
    for span in page.get_texttrace():
        if not span["chars"]:continue
        u,v=span['dir']
        parts=[[]]
        for glyph in span["chars"]:
            if parts[-1]:
                prev=parts[-1][-1]
                x0,y0=prev[2]
                x1,y1,x2,y2=prev[3]
                advance=abs(u)*(x2-x1)+abs(v)*(y2-y1)
                if math.dist((x0+advance*u,y0+advance*v),glyph[2])*mm>.1:
                    parts.append([])
            parts[-1].append(glyph)
        for run in parts:
            x,y=run[0][2]
            value="".join(chr(g[0]) for g in run)
            actual.append((x*mm, h-y*mm, span["size"]*mm*cap,
                           value, span["font"], span["dir"]))
    positions, missing, fonts = {}, [], Counter()
    for p in commands:
        if p[0] != "T":
            continue
        x, y, height, angle = map(float,p[1:5])
        text = p[5]
        options = [s for s in actual if clean(s[3]) == clean(text)]
        if not options:
            missing.append(text)
            continue
        match = min(options,key=lambda s: math.hypot(s[0]-x,s[1]-y))
        actual.remove(match)
        xx, yy, hh, _, face, direction = match
        fonts[face] += 1
        dx, dy = xx-x, yy-y
        positions.setdefault(angle,[]).append((dx,dy,hh/height))
        if verbose and (math.hypot(dx,dy) > .2 or abs(hh/height-1) > .025):
            print(f"  {text[:22]:22} {angle:3.0f}° h={height:.2f} dx={dx:.2f} dy={dy:.2f} k={hh/height:.3f}")
    print(path.stem, f"{sum(fonts.values())} matched, {len(missing)} unmatched", dict(fonts))
    for angle, rows in sorted(positions.items()):
        dx,dy,k = zip(*rows)
        print(f"  {angle:3.0f}° dx {median(dx)} dy {median(dy)} cap {median(k)} max {max(math.hypot(a,b) for a,b,c in rows):.3f} mm")
    if verbose:
        print("Unmatched", missing)
        print("Other spans",[s[3] for s in actual])
    if strict:
        if missing:
            raise ValueError(f"{path.stem}: missing text: {missing}")
        for rows in positions.values():
            if any(math.hypot(dx,dy) > .2 or abs(k-1) > .025 for dx,dy,k in rows):
                raise ValueError(f"{path.stem}: check note positions or font metrics")
        if any(c[0]=="I" for c in commands) and not any(s[3].startswith("М ") for s in actual):
            raise ValueError(f"{path.stem}: missing scale of the linked isometric view")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("numbers",nargs="*",type=int)
    cli.add_argument("--render",action="store_true")
    cli.add_argument("--verbose",action="store_true")
    cli.add_argument("--strict",action="store_true",help="Завершиться ошибкой при расхождении")
    args = cli.parse_args()
    for path in sorted((HERE/"sheets").glob("*.sheet")):
        if not args.numbers or int(path.stem[:2]) in args.numbers:
            check(path,args.verbose,args.render,args.strict)
