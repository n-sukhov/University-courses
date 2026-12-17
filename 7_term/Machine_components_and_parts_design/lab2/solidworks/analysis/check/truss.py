"""Контрольный расчёт пространственной фермы. Python 3.9+, только стандартная библиотека.

Запуск: python truss.py. Единицы: Н, мм, кг, МПа. Числа из решения в tex
не используются в расчёте. Если таблица members.csv доступна, выполняется
независимая сверка с округлёнными результатами из неё.

Шарнирная стержневая схема. F задаёт 3750 Н вниз в C, G учитывает собственный
вес труб по длинам осей, блок C и 1 кг на четырёх опорах. Реакции в nodes.csv
действуют на конструкцию. Растяжение в members.csv положительно.

checks.csv содержит оценки по формулам записки для двух крайних состояний:
abs_sigma — максимум модуля осевого напряжения, bend_G — местный изгиб от веса
по схеме балки на двух опорах, sigma_star — их сумма. Проверка сжатия выполнена
по кривой c при расчётной длине, равной длине стержня. Для каждого показателя
eta допустимо значение до единицы. range — номинальный размах, e_FAT50 —
предельный одноплоскостной эксцентриситет при условной категории FAT 50.
Оценки усталости относятся к заданному симметричному циклу внешней силы.
Местные напряжения соединений и долговечность реальных швов не определялись.
"""
import csv
from math import dist, hypot, pi, sqrt
from pathlib import Path

OUT = Path(__file__).resolve().parent
E, FY, RHO, G = 210000.0, 235.0, 7850e-9, 9.81
AREA = 20**2 - 16**2
I = (20**4 - 16**4) / 12
W = I / 10
Q = AREA * RHO * G
F = 3750.0
XYZ = {"A-": (0, -150, 0), "A+": (0, 150, 0),
       "B-": (2050, -150, 0), "B+": (2050, 150, 0),
       "C": (1210, 0, 0), "O-": (1210, -150, -500), "O+": (1210, 150, -500)}
FIXED = {"A-": "xyz", "A+": "xz", "B-": "z", "B+": "z"}
BARS = {}
for side in ("-", "+"):
    a, b, o = (letter + side for letter in "ABO")
    BARS.update({"AC"+side: (a, "C"), "CB"+side: ("C", b), "AO"+side: (a, o),
                 "BO"+side: (b, o), "CO"+side: ("C", o), "AB"+side: (a, b)})
for letter in "ABO":
    BARS[2*letter] = (letter+"-", letter+"+")

DOF = {n: [3*i+j for j in range(3)] for i, n in enumerate(XYZ)}
FREE = [i for n in XYZ for axis, i in zip("xyz", DOF[n]) if axis not in FIXED.get(n, "")]
SIZE = len(XYZ)*3


def zeros():
    return [[0.0]*SIZE for _ in range(SIZE)]


def dot(u, v):
    return sum(a*b for a, b in zip(u, v))


def cholesky(matrix):
    """Разложение симметричной матрицы после исключения закреплённых DOF."""
    l = []
    for i, x in enumerate(FREE):
        row = []
        for j, y in enumerate(FREE[:i]):
            row.append((matrix[x][y] - dot(row, l[j])) / l[j][j])
        d = matrix[x][x] - dot(row, row)
        if d <= 0:
            raise ValueError("Потеря положительной определённости")
        l.append(row + [sqrt(d)])
    return l


def solve(k, p):
    l = cholesky(k)
    y = []
    for i, idx in enumerate(FREE):
        y.append((p[idx] - dot(l[i], y)) / l[i][i])
    u = [0.0]*SIZE
    for i in reversed(range(len(FREE))):
        s = sum(l[j][i]*u[FREE[j]] for j in range(i+1, len(FREE)))
        u[FREE[i]] = (y[i] - s) / l[i][i]
    r = [dot(row, u)-f for row, f in zip(k, p)]
    assert max(abs(r[i]) for i in FREE) < 1e-8
    for i in FREE:
        r[i] = 0.0
    # Баланс сил и моментов относительно начала координат.
    h = [a+b for a, b in zip(p, r)]
    for i in range(3):
        assert abs(sum(h[i::3])) < 1e-8
        j, m = (i+1) % 3, (i+2) % 3
        assert abs(sum(x[j]*h[DOF[n][m]] - x[m]*h[DOF[n][j]] for n, x in XYZ.items())) < 1e-5
    return u, r


def geometric(forces):
    kg = zeros()
    for bar, (length, dof, v) in geom.items():
        for a, i in enumerate(dof):
            for b, j in enumerate(dof):
                sign = 1 if a//3 == b//3 else -1
                kg[i][j] += forces[bar]/length * (sign*(a % 3 == b % 3) - v[a]*v[b])
    return kg


def critical(sign):
    """Первый нуль K + Kg(G) + sign*lambda*Kg(F), собственный вес фиксирован."""
    kg, kf = geometric(forces["G"]), geometric(forces["F"])
    def stable(factor):
        tangent = [[x+y+sign*factor*z for x, y, z in zip(a, b, c)]
                   for a, b, c in zip(K, kg, kf)]
        try:
            cholesky(tangent)
        except ValueError:
            return False
        return True

    lo, hi = 0., 1.
    while stable(hi):
        hi *= 2
        if hi > 1e12:
            raise ValueError("Критическое значение не найдено")
    for _ in range(60):
        factor = (lo+hi)/2
        if stable(factor):
            lo = factor
        else:
            hi = factor
    return lo


def export(name, header, rows):
    with (OUT / name).open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f, delimiter=";")
        writer.writerow(header.split())
        for row in rows:
            writer.writerow(f"{(0 if abs(v) < 5e-10 else v):.9f}" if isinstance(v, float)
                            else v for v in row)


# Положительное направление z вверх. Вес каждого стержня делится поровну.
K = zeros()
geom = {}
gravity = [0.0]*SIZE
gravity[DOF["C"][2]] = -15*200*Q
for n in FIXED:
    gravity[DOF[n][2]] = -1.0*G/4
for bar, (a, b) in BARS.items():
    length = dist(XYZ[a], XYZ[b])
    t = [(y-x)/length for x, y in zip(XYZ[a], XYZ[b])]
    dof, v = DOF[a]+DOF[b], [-x for x in t]+t
    geom[bar] = length, dof, v
    for n in (a, b):
        gravity[DOF[n][2]] -= Q*length/2
    for i, x in zip(dof, v):
        for j, y in zip(dof, v):
            K[i][j] += E*AREA/length*x*y

forces, nodes_out, bars_out = {}, [], []
print(f"Mass {abs(sum(gravity))/G:.9f} kg. Weight {abs(sum(gravity)):.9f} N.")
for case, weight, multiplier in [("F", 0, 1), ("G", 1, 0), ("G+F", 1, 1), ("G-F", 1, -1)]:
    loads = [weight*q for q in gravity]
    loads[DOF["C"][2]] -= multiplier*F
    u, r = solve(K, loads)
    for n, indices in DOF.items():
        d = [u[i] for i in indices]
        nodes_out.append([case, n, loads[indices[2]], *d, hypot(*d), *(r[i] for i in indices)])
    forces[case] = {}
    for bar, (length, dof, v) in geom.items():
        axial = E*AREA/length * dot(v, [u[i] for i in dof])
        forces[case][bar] = axial
        bars_out.append([case, bar, *BARS[bar], length, axial, axial/AREA])
    print(case, "Uz(C), mm =", round(u[DOF["C"][2]], 9), "Rz, N =",
          [round(r[DOF[n][2]], 6) for n in FIXED])

checks = []
for bar, (length, _, v) in geom.items():
    down, up = forces["G+F"][bar], forces["G-F"][bar]
    sigma = max(abs(down), abs(up))/AREA
    bend = Q*hypot(v[0], v[1])*length**2/(8*W)
    ncr = pi**2*E*I/length**2
    slender = sqrt(AREA*FY/ncr)
    phi = (1 + 0.49*(slender-0.2) + slender**2)/2
    chi = min(1., 1/(phi+sqrt(phi**2-slender**2)))
    nb = chi*AREA*FY/1.5
    eta = max(0., -down, -up)/nb
    ds = abs(down-up)/AREA
    checks.append([bar, sigma, bend, sigma+bend, ncr, nb, eta, eta+bend/(FY/1.5),
                   ds, ds*1.35/50, ds*1.35/36, ds*1.35/71, (50/(1.35*ds)-1)*W/AREA])

export("nodes.csv", "case node Pz_N Ux_mm Uy_mm Uz_mm Ures_mm Rx_N Ry_N Rz_N", nodes_out)
export("members.csv", "case member i j length_mm axial_N sigma_MPa", bars_out)
export("checks.csv", "member abs_sigma_MPa bend_G_MPa sigma_star_MPa Euler_N Nb_allow_N "
       "eta_buckling eta_with_bending range_MPa eta_FAT50 eta_FAT36 eta_FAT71 e_FAT50_mm", checks)
print("FAT 50, m=3, cycles for maximum range", 2e6/max(c[9] for c in checks)**3)
print("Critical nodal factors (down, up)", critical(+1), critical(-1))
for i, label in [(1, "axial MPa"), (3, "combined MPa"), (6, "buckling"), (8, "range MPa")]:
    row = max(checks, key=lambda a: a[i])
    print("Maximum", label, row[0], row[i])

reference = OUT.parents[2] / "tex" / "data" / "members.csv"
if reference.is_file():
    with reference.open(encoding="utf-8-sig") as f:
        refs = {row["member"]: row for row in csv.DictReader(f, delimiter=";")}
    assert set(refs) == set(BARS)
    for key, case in [("NF_down_N", "F"), ("NG_N", "G")]:
        err = max(abs(forces[case][bar]-float(refs[bar][key])) for bar in BARS)
        print(case, "max. error vs. tex/data/members.csv, N", err)
        assert err < 5.01e-5
