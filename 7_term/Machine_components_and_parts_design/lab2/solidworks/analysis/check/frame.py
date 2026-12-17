"""ЛР 2. Влияние жёсткости стыков. Запуск python frame.py.

Независимая модель Эйлера–Бернулли, 6 степеней свободы на узел. Повороты
общие для всех примыкающих труб, на опорах повороты свободны. Оси сечения
заданы как в Geometry.cs. Локальная x направлена от i к j, y вдоль Z × x,
z = x × y. Координата s измеряется от узла i вдоль оси x. Н, мм, кг, рад, МПа.

frame_nodes.csv — перемещения и реакции, действующие на конструкцию.
frame_stress.csv — максимумы абсолютного нормального напряжения по двум
сочетаниям (peak) и размаха (range) на четырёх наружных углах по всей длине
трубы. Оба напряжения в строке относятся к одной и той же материальной точке.
Растяжение положительно. Сравнение FAT условно, как в расчётной записке.
Торсионная жёсткость учтена. Касательные напряжения, локальные концентраторы,
податливость сварки, конечные размеры и эксцентриситеты стыков не исследованы.
"""
import csv
from itertools import product
from math import hypot, sqrt
from pathlib import Path

OUT = Path(__file__).resolve().parent
E, NU, RHO, G = 210000., 0.30, 7850e-9, 9.81
A, I, J = 144., 7872., 11664.
W = RHO*A*G
F = 3750.
XYZ = {"A-": (0, -150, 0), "A+": (0, 150, 0), "B-": (2050, -150, 0),
       "B+": (2050, 150, 0), "C": (1210, 0, 0), "O-": (1210, -150, -500),
       "O+": (1210, 150, -500)}
IDX = {n: list(range(i*6, i*6+6)) for i, n in enumerate(XYZ)}
FIXED = {"A-": (0, 1, 2), "A+": (0, 2), "B-": (2,), "B+": (2,)}
FREE = [i for n in XYZ for k, i in enumerate(IDX[n]) if k not in FIXED.get(n, ())]
SIZE = len(XYZ)*6
BARS = {}
for side in ("-", "+"):
    a, b, o = (label+side for label in "ABO")
    BARS.update({"AC"+side: (a, "C"), "CB"+side: ("C", b), "AO"+side: (a, o),
                 "BO"+side: (b, o), "CO"+side: ("C", o), "AB"+side: (a, b)})
for label in "ABO":
    BARS[2*label] = (label+"-", label+"+")


def zeros(n):
    return [[0.]*n for _ in range(n)]


def dot(u, v):
    return sum(a*b for a, b in zip(u, v))


def cross(u, v):
    return [u[j]*v[k]-u[k]*v[j] for j, k in ((1, 2), (2, 0), (0, 1))]


def matmul(a, b):
    columns = list(zip(*b))
    return [[dot(row, col) for col in columns] for row in a]


def solve(k, p):
    """Холецкий после исключения заданных поступательных перемещений."""
    l, y = [], []
    for i, a in enumerate(FREE):
        row = []
        for j, b in enumerate(FREE[:i]):
            row.append((k[a][b]-dot(row, l[j]))/l[j][j])
        d = sqrt(k[a][a]-dot(row, row))
        y.append((p[a]-dot(row, y))/d)
        l.append(row + [d])
    u = [0.]*SIZE
    for i in reversed(range(len(FREE))):
        u[FREE[i]] = (y[i] - sum(l[j][i]*u[FREE[j]] for j in range(i+1, len(FREE))))/l[i][i]
    r = [dot(row, u)-f for row, f in zip(k, p)]
    for i in FREE:
        assert abs(r[i]) < 1e-6
        r[i] = 0.
    # Баланс трёх сил и трёх моментов с учётом узловых моментов от веса.
    total = [0.]*6
    for n, pos in XYZ.items():
        h = [p[i]+r[i] for i in IDX[n]]
        for axis, m in enumerate(cross(pos, h)):
            total[axis] += h[axis]
            total[3+axis] += m+h[3+axis]
    assert max(map(abs, total[:3])) < 1e-7 and max(map(abs, total[3:])) < 1e-5
    return u, r


def beam(a, b):
    delta = [j-i for i, j in zip(XYZ[a], XYZ[b])]
    L = hypot(*delta)
    x = [v/L for v in delta]
    y = cross((0, 0, 1), x)
    y = [v/hypot(*y) for v in y]
    z = cross(x, y)
    t = zeros(12)
    for i in (0, 3, 6, 9):
        for j, axis in enumerate((x, y, z)):
            t[i+j][i:i+3] = axis
    k = zeros(12)
    for i, stiffness in [(0, E*A/L), (3, E*J/(2*(1+NU)*L))]:
        k[i][i] = k[i+6][i+6] = stiffness
        k[i+6][i] = k[i][i+6] = -stiffness
    for v, rot, sign in ((1, 5, 1), (2, 4, -1)):
        dof = [v, rot, v+6, rot+6]
        c, d = sign*6*L, L**2
        block = ((12, c, -12, c), (c, 4*d, -c, 2*d),
                 (-12, -c, 12, -c), (c, 2*d, -c, 4*d))
        for i, row in zip(dof, block):
            for j, value in zip(dof, row):
                k[i][j] = value*E*I/L**3
    q = [-W*axis[2] for axis in (x, y, z)]
    f = [v*L/2 for v in q]
    m = [0., -q[2]*L**2/12, q[1]*L**2/12]
    return L, t, k, q, f+m+f+[-v for v in m], IDX[a]+IDX[b]


def actions(member, u, weight):
    L, t, k, load, f, dof = elements[member]
    local = [dot(row, [u[i] for i in dof]) for row in t]
    h = [dot(row, local)-weight*fi for row, fi in zip(k, f)]
    q = [weight*v for v in load]
    # Точное восстановление N, My, Mz из равновесия отсечённой части.
    def section(s):
        return (-h[0]-s*q[0], -h[4]-s*h[2]-s**2*q[2]/2, -h[5]+s*h[1]+s**2*q[1]/2)
    assert max(abs(value-h[i]) for value, i in zip(section(L), (6, 10, 11))) < 1e-6
    return section


def stress(member):
    """Для равномерного веса напряжение по длине не выше второй степени."""
    L = elements[member][0]
    points = []
    for y, z in product((-10, 10), repeat=2):
        def sigma(case, s):
            n, my, mz = sections[case][member](s)
            return n/A + (my*z - mz*y)/I
        # Корень производной квадратного многочлена и оба конца.
        # Размах зависит только от F, максимум достигается на конце.
        stations = [0., L]
        for case in ("G+F", "G-F"):
            a, b, c = [sigma(case, s) for s in (0., L/2, L)]
            curvature = 2*(a-2*b+c)
            if abs(curvature) > 1e-10:
                root = (1-(c-a)/curvature)*L/2
                if 0 < root < L:
                    stations.append(root)
        for s in stations:
            down, up = sigma("G+F", s), sigma("G-F", s)
            ds = abs(down-up)
            assert abs(ds-2*abs(sigma("F", s))) < 1e-7
            assert abs(down+up-2*sigma("G", s)) < 1e-7
            points.append([s, y, z, down, up, max(abs(down), abs(up)), ds, 1.35*ds/50])
    for criterion, index in (("peak", 5), ("range", 6)):
        yield [member, *BARS[member], criterion, *max(points, key=lambda a: a[index])]


def export(name, header, rows):
    with (OUT/name).open("w", newline="", encoding="utf-8-sig") as file:
        writer = csv.writer(file, delimiter=";")
        writer.writerow(header.split())
        for row in rows:
            writer.writerow(f"{(0 if abs(v) < 5e-12 else v):.11f}" if isinstance(v, float)
                            else v for v in row)


K, gravity = zeros(SIZE), [0.]*SIZE
elements = {bar: beam(*ab) for bar, ab in BARS.items()}
for L, t, k, q, f, dof in elements.values():
    tt = list(zip(*t))
    kg = matmul(tt, matmul(k, t))
    for i, row, rot in zip(dof, kg, tt):
        gravity[i] += dot(rot, f)
        for j, value in zip(dof, row):
            K[i][j] += value
gravity[IDX["C"][2]] -= W*3000
for node in FIXED:
    gravity[IDX[node][2]] -= G/4
assert abs(sum(gravity[2::6]) + W*(3000+sum(e[0] for e in elements.values()))+G) < 1e-9
sections, nodes = {}, []
for case, weight, multiplier in [("F", 0, 1), ("G", 1, 0), ("G+F", 1, 1), ("G-F", 1, -1)]:
    p = [weight*v for v in gravity]
    p[IDX["C"][2]] -= multiplier*F
    u, r = solve(K, p)
    sections[case] = {bar: actions(bar, u, weight) for bar in BARS}
    for node, ids in IDX.items():
        nodes.append([case, node, *(u[i] for i in ids), *(r[i] for i in ids[:3])])
    print(case, "Uz(C), mm =", u[IDX["C"][2]], "Rz, N =", [r[IDX[n][2]] for n in FIXED])
results = [row for bar in BARS for row in stress(bar)]
for criterion, index in (("peak", 9), ("range", 10)):
    print(criterion, max((row for row in results if row[3] == criterion), key=lambda row: row[index]))
if (OUT/"nodes.csv").is_file():
    with (OUT/"nodes.csv").open(encoding="utf-8-sig") as file:
        ref = {(r["case"], r["node"]): [float(r["R"+a+"_N"]) for a in "xyz"]
               for r in csv.DictReader(file, delimiter=";")}
    err = max(abs(v-w) for c, n, *values in nodes for v, w in zip(values[-3:], ref[c, n]))
    print("Maximum reaction difference vs. truss, N", err)
    assert err < 1e-8
export("frame_nodes.csv", "case node Ux_mm Uy_mm Uz_mm Rx_rad Ry_rad Rz_rad Fx_N Fy_N Fz_N", nodes)
export("frame_stress.csv", "member i j criterion s_mm y_mm z_mm sigma_down_MPa sigma_up_MPa "
       "abs_max_MPa range_MPa eta_FAT50", results)
