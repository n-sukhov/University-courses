"""Чтение результатов балочной модели Frame39 (SOLIDWORKS Simulation 2026).
Стандартный Python 3.10+. Запуск из любого каталога:
  python read_sw.py
  python read_sw.py путь_к_первому.CWR путь_ко_второму.CWR

Без аргументов рассматриваются архивы Frame*.CWR в соседнем каталоге Simulation.
Вместо архива можно передать каталог с одним комплектом OUT, LOG, GEN, LCD, STE, ELF.
Это проверка именно двух исследований данной работы. Формат бинарных записей
проверен на их данных, не предполагается совместимость с другими задачами.
В sw_stress.csv peak_down и peak_up — модули максимальных нормальных напряжений
на концах элементов при двух сочетаниях. Δσ определяется в одной и той же точке
обеих фаз из трёх подписанных компонент STE для всех четырёх наружных углов.
Положительная ось Z направлена вверх. Единицы выгрузки — мм, Н, рад.
"""
import csv
import math
import re
import sys
from collections import defaultdict
from pathlib import Path
from struct import unpack_from as unpack

HERE = Path(__file__).resolve().parent
STREAMS = ('GEN', 'LCD', 'OUT', 'LOG', 'STE', 'ELF')
XYZ = {"A-": (0, -150, 0), "A+": (0, 150, 0), "B-": (2050, -150, 0),
       "B+": (2050, 150, 0), "C": (1210, 0, 0), "O-": (1210, -150, -500),
       "O+": (1210, 150, -500)}
BARS = {}
for side in ("-", "+"):
    a, b, o = (label+side for label in "ABO")
    BARS.update({"AC"+side: (a, "C"), "CB"+side: ("C", b), "AO"+side: (a, o),
                 "BO"+side: (b, o), "CO"+side: ("C", o), "AB"+side: (a, b)})
for label in "ABO":
    BARS[2*label] = (label+"-", label+"+")


def check(ok, msg):
    if not ok:
        raise ValueError(msg)


def cwr(path):
    """Потоки составного файла CFB, один сектор таблицы FAT, без сжатия."""
    buf = path.read_bytes()
    check(buf[:8] == bytes.fromhex("D0 CF 11 E0 A1 B1 1A E1"), 'Ожидался файл CFB')
    check(unpack('<HH', buf, 30) == (12, 6), 'Неверный размер сектора')
    check(unpack('<I', buf, 44)[0] == 1, 'Неверное число секторов FAT')

    def sectors(start, data, links, step):
        used, chunks = set(), []
        while start != -2:
            check(0 <= start < len(links) and start not in used, 'Нарушена цепочка CFB')
            used.add(start)
            chunks.append(data[start*step:(start+1)*step])
            start = links[start]
        return b''.join(chunks)

    big = buf[4096:]
    fat = unpack('<1024i', big, 4096*unpack('<I', buf, 76)[0])
    directory = sectors(unpack('<i', buf, 48)[0], big, fat, 4096)
    entries = {}
    for pos in range(0, len(directory), 128):
        length = unpack('<H', directory, pos+64)[0]
        if 2 <= length <= 64:
            key = directory[pos:pos+length-2].decode('utf-16le')
            entries[key] = unpack('<iQ', directory, pos+116)
    mini_fat = unpack('<1024i', sectors(unpack('<i', buf, 60)[0], big, fat, 4096))
    small = sectors(entries['Root Entry'][0], big, fat, 4096)
    result = {}
    for key in STREAMS:
        start, length = entries[key]
        payload = sectors(start, small, mini_fat, 64) if length < 4096 else sectors(start, big, fat, 4096)
        check(len(payload) >= length and payload[:4] == b'\x01\0\0\0', 'Неверный поток '+key)
        result[key] = payload[4:length]
    return result


def read_files(path):
    if path.is_file():
        return cwr(path)
    files = list(path.glob('*.LCD'))
    check(len(files) == 1, 'Нужен один комплект выгрузки в '+str(path))
    data = {ext:files[0].with_suffix('.'+ext).read_bytes() for ext in STREAMS}
    archive = files[0].with_suffix('.CWR')
    if archive.is_file():
        check(data == cwr(archive), 'Данные архива CWR и выгрузки не совпали')
    return data


def topology(gen, n, ne):
    """В GEN после заголовка идут координаты узлов, затем связность балок."""
    coords = {i+1:tuple(1000*v for v in unpack('<3f', gen, 1032+i*52)) for i in range(n)}
    parts = defaultdict(list)
    connectivity = []
    for k in range(ne):
        start, end, ref = unpack('<3I', gen, 1000+n*52+k*140+96)
        parts[ref].append((start, end))
        connectivity.append((start,end,ref))
    physical = {i for edges in parts.values() for ends in edges for i in ends}
    check(len(parts)==15 and len(physical)==496 and physical|set(parts)==set(coords),
          'Неверное число рабочих узлов или точек ориентации')
    joints = {i:name for i in physical for name, pos in XYZ.items() if math.dist(coords[i],pos)<.001}
    check(len(joints)==7 and set(joints.values())==set(XYZ), 'Не найдены семь стыков')
    members = defaultdict(list)
    bar_by_ref = {}
    for orient_id,edges in parts.items():
        degree = defaultdict(int)
        for i,j in edges:
            degree[i] += 1
            degree[j] += 1
        ends = {joints[i] for i,d in degree.items() if d == 1}
        bar, = [name for name, pair in BARS.items() if set(pair)==ends]
        bar_by_ref[orient_id] = bar
        a,b = (XYZ[node] for node in BARS[bar])
        # Совпадение всех внутренних точек и отрезков с одной из 15 осей.
        length = math.dist(a,b)
        station = {}
        for i in degree:
            s = math.dist(a,coords[i])/length
            expected = [x+s*(y-x) for x,y in zip(a,b)]
            check(math.dist(coords[i],expected)<.001, 'Отклонение от оси '+bar)
            station[i] = s
            members[i].append(bar)
        ordered = sorted(station,key=station.get)
        check(len(ordered)==len(edges)+1 and {frozenset(e) for e in edges} ==
              {frozenset(e) for e in zip(ordered,ordered[1:])}, 'Разрыв сетки '+bar)
    check({s for seq in members.values() for s in seq}==set(BARS), 'Неполная схема')
    mesh = (coords,connectivity,bar_by_ref)
    return {i:coords[i] for i in physical}, joints, members, mesh


def beam_displacement(ref,case,member,point):
    """Перемещения между стыками независимой рамы Эйлера и Бернулли.

    Интерполяция Эрмита поперёк оси, линейная вдоль оси, с добавлением
    точного частного решения для равномерно распределённого веса трубы.
    """
    ea,ei,q=210000*144,210000*7872,9.81*7850e-9*144
    n,m=BARS[member]
    length=math.dist(XYZ[n],XYZ[m])
    t=min(1., math.dist(XYZ[n],point)/length)
    axis=[(j-i)/length for i,j in zip(XYZ[n],XYZ[m])]
    records=ref[case,n],ref[case,m]
    u,v=[[float(r['U'+k+'_mm']) for k in 'xyz'] for r in records]
    d,w=[[float(r['R'+k+'_rad']) for k in 'xyz'] for r in records]
    extension=sum((v[i]-u[i])*axis[i] for i in range(3))
    qa=-q*axis[2]
    h=3*t*t-2*t**3
    shape=t*(1-t)
    result=[]
    for i in range(3):
        j,k=(i+1)%3,(i+2)%3
        slope0=d[j]*axis[k]-d[k]*axis[j]
        slope1=w[j]*axis[k]-w[k]*axis[j]
        linear=(extension*(t-h)+qa*length**2*shape/(2*ea))*axis[i]
        qb=-q*(i==2)-qa*axis[i]
        cubic=u[i]*(1-h)+v[i]*h+length*shape*((1-t)*slope0-t*slope1)
        result.append(linear+cubic+qb*length**4*shape**2/(24*ei))
    return result


def read_study(path, ref):
    data = read_files(path)
    out = data['OUT'].decode('latin1')
    log = data['LOG'].decode('utf-16')
    n, ne, dof = [int(re.search(r'\('+key+r'\)\s*=\s*(\d+)',out)[1])
                  for key in ('NUMNP','NUME','NEQ')]
    check([n,ne,dof]==[511,504,2969]==[int(v) for v in re.findall(r'=\s*(\d+)',log)[:3]],
          'Неверные характеристики задачи в OUT и LOG')
    check(re.search(r'\(IGRAV\)\s*=\s*1\b',out), 'Ожидается учёт гравитации')
    xyz, joints, members, mesh = topology(data['GEN'],n,ne)
    lcd = data['LCD']
    check(unpack('<6I',lcd)==(n+12,80,100,n,1,n) and len(lcd)==(n+11)*80, 'Формат LCD')
    values, reactions = {}, {}
    for i in range(1,n+1):
        # Идентификатор, три линейных перемещения (м), три угла (рад),
        # три компоненты реакции (Н). В точках ориентации нет рабочих DOF.
        key, *v = unpack('<I6d3f', lcd, 880+80*(i-1))
        check(i==key and all(map(math.isfinite,v)), 'Неверная запись LCD')
        values[i], reactions[i] = v[:6], v[6:]
        if i not in xyz:
            check(not any(v), 'Обнаружено движение точки ориентации')

    # Независимая сверка всех шести компонент по обеим строкам экстремумов OUT.
    for sign, op in (('MIN',min), ('MAX',max)):
        ids, nums = re.search(r'NODE\s+([\d ]+)\s*\n\s*'+sign+r'\.\s+([^\r\n]+)',out).groups()
        check(len(ids.split())==len(nums.split())==6, 'Не найдены шесть компонент')
        for k, (idx, value) in enumerate(zip(ids.split(),nums.split())):
            extreme = op(v[k] for v in values.values())
            check(math.isclose(float(value),extreme,rel_tol=6e-6,abs_tol=1e-12)
                  and abs(values[int(idx)][k]-extreme)<1e-11, 'Экстремум вне допуска '+sign)
    ures = {i:math.hypot(*values[i][:3]) for i in xyz}
    peak = max(ures, key=ures.get)
    peak_id, peak_disp = re.search(r'MAXIMUM RESULTANT DISPLACEMENT\s+NODE\s+(\d+)\s+MAX\.\s+(\S+)',out).groups()
    check(abs(ures[int(peak_id)]-ures[peak])<1e-11 and
          math.isclose(ures[peak],float(peak_disp),rel_tol=6e-6), 'Пик Ures не совпал с OUT')
    totals = [sum(r[j] for r in reactions.values()) for j in range(3)]
    logged = [float(v) for v in re.search(r'Total React\.\s+([^\r\n]+)',out)[1].split()[:3]]
    check(all(math.isclose(a,b,abs_tol=.001,rel_tol=.0005) for a,b in zip(totals,logged)),
          'Сумма реакций не совпала с OUT')
    case = 'G+F' if totals[2]>0 else 'G-F'
    check(abs(totals[2]-206.784548677-(3750 if case=='G+F' else -3750))<.01,
          'Нарушен баланс вертикальных сил')
    rows, comparison = [], []
    for i in sorted(xyz):
        label = joints.get(i,'')
        uv = [1000*x for x in values[i][:3]]
        predicted=beam_displacement(ref,case,members[i][0],xyz[i])
        error=math.dist(predicted,uv)
        check(error < .005, 'Расхождение перемещений более 0,005 мм в узле '+str(i))
        rows.append([case,i,label,','.join(sorted(members[i])),*xyz[i],*uv,1000*ures[i],
                     *values[i][3:],*reactions[i],int(i==peak),math.hypot(*predicted),error])
        if label:
            row = ref[case,label]
            fe = [float(row['U'+a+'_mm']) for a in 'xyz']
            fz = float(row['Fz_N'])
            check(math.dist(fe,uv)<.0002 and abs(fz-reactions[i][2])<.01, 'Сверка с рамой '+label)
            comparison.append([case,label,i,*uv,1000*ures[i],fe[2],uv[2]-fe[2],
                               reactions[i][2],fz,reactions[i][2]-fz])
    print(case, 'max Ures',1000*ures[peak],'mm at',peak,members[peak],xyz[peak])
    print('Frame peak Ures mm',max(r[-2] for r in rows),'max norm difference mm',max(r[-1] for r in rows))
    print('C',next(row for row in comparison if row[1]=='C'),'sum Rz',totals[2])
    return case,rows,comparison,mesh,stress_points(data['STE'],data['ELF'],mesh)


def local_actions(global_actions,p,q,orientation,end):
    """Проверка локальных сил и моментов через поворот глобальных усилий ELF."""
    def unit(v):
        return [s/math.hypot(*v) for s in v]

    def cross(a,b):
        return [a[j]*b[k]-a[k]*b[j] for j,k in ((1,2),(2,0),(0,1))]

    def dot(u,v):
        return sum(a*b for a,b in zip(u,v))

    x=unit([b-a for a,b in zip(p,q)])
    z=unit(cross(x,[a-b for a,b in zip(orientation,q)]))
    basis=[x,cross(z,x),z]
    # Согласованная нагрузка от веса. Длины в мм, моменты в Н·м.
    length=math.dist(p,q)
    load=[-9.81*7850e-9*144*v[2] for v in basis]
    torques=[0,-load[2]*length**2/12000,load[1]*length**2/12000]
    forces=[dot(global_actions[:3],v)-f*length/2 for v,f in zip(basis,load)]
    moments=[dot(global_actions[3:],v)-(1-2*end)*m for v,m in zip(basis,torques)]
    return forces,moments


def stress_points(ste,elf,mesh):
    """Проверка локальных компонент N/A, M1/W1, M2/W2 с обоих торцов балки."""
    coords,edges,bar_by_ref = mesh
    start = unpack('<I',ste,80)[0]
    check(start==2896 and len(ste)==start+124*len(edges), 'Формат STE')
    check(len(elf)==912+76*len(edges), 'Формат ELF')
    values = {}
    for k,(i,j,orient) in enumerate(edges):
        member = bar_by_ref[orient]
        pos = start+124*k
        check(unpack('<I',ste,pos)[0]==k+1, 'Неверный номер элемента STE')
        # Проверяем согласованность величин в записях STE. Полученные для AC
        # эффективные W отличаются от номинала. В саму формулу напряжений
        # эти контрольные величины не подставляются, берутся три поля STE.
        w1,w2 = (793.22435,799.11307) if member.startswith('AC') else (787.2,787.2)
        for end,node in enumerate((i,j)):
            nid,axial,v1,v2,twist,m1,m2,_,sa,s1,s2,_ = unpack('<I11f',ste,pos+28+48*end)
            actions=unpack('<6f',elf,916+76*k+24*end)
            forces,moments=local_actions(actions,coords[i],coords[j],coords[orient],end)
            check(math.dist(forces,[axial,v1,v2])<.001 and math.dist(moments,[twist,m1,m2])<.00001,
                  'Не совпали усилия по локальным и глобальным осям '+member)
            check(nid==node, 'Неверный номер узла STE')
            sign = 2*end-1
            sigma = (sa/1e6,s1/1e6,s2/1e6)
            estimate = (sign*axial/144,sign*m1*1e3/w1,-sign*m2*1e3/w2)
            check(math.dist(sigma,estimate)<5e-6,'Не совпали усилия и напряжения STE '+member)
            # Знаки двух изгибных компонент соответствуют углам в локальном
            # сечении SOLIDWORKS. Для обеих фаз индексация одинакова.
            for a in (-1,1):
                for b in (-1,1):
                    values[member,node,k+1,end,a,b] = (sa+a*s1+b*s2)/1e6
    return values


def compare_stress(down,up):
    """Сравнение на совпадающей сетке с неизменными точками ориентации."""
    c1,e1,names1 = down[2]
    c2,e2,names2 = up[2]
    check(e1==e2 and names1==names2 and all(math.dist(c1[i],c2[i])<.001 for i in c1),
          'Различная сетка или ориентация сечений для двух сочетаний')
    a,b = down[3],up[3]
    check(a.keys()==b.keys(),'Состав точек не совпадает')
    with (HERE/'frame_stress.csv').open(encoding='utf-8-sig') as file:
        ref={r['member']:float(r['range_MPa']) for r in csv.DictReader(file,delimiter=';')
             if r['criterion']=='range'}
    results=[]
    for bar in BARS:
        points=[p for p in a if p[0]==bar]
        peak_a,peak_b = [max(abs(s[p]) for p in points) for s in (a,b)]
        key=max(points,key=lambda p:abs(a[p]-b[p]))
        ds=abs(a[key]-b[key])
        node=key[1]
        results.append([bar,peak_a,peak_b,ds,node,*c1[node],a[key],b[key],ref[bar],ds-ref[bar]])
    print('Maximum range MPa',max(results,key=lambda r:r[3]))
    return results


def export(name,header,rows):
    with (HERE/name).open('w',newline='',encoding='utf-8-sig') as file:
        writer=csv.writer(file,delimiter=';')
        writer.writerow(header.split())
        for row in rows:
            writer.writerow(f'{0. if abs(v)<5e-11 else v:.10f}' if isinstance(v,float) else v for v in row)


def main(args):
    with (HERE/'frame_nodes.csv').open(encoding='utf-8-sig') as file:
        reference={(r['case'],r['node']):r for r in csv.DictReader(file,delimiter=';')}
    paths = list(map(Path,args)) if args else sorted((HERE.parent/'Simulation').rglob('Frame*.CWR'))
    check(paths, 'Укажите выгрузку Frame39')
    studies = {}
    for path in paths:
        case,rows,comparison,mesh,stress=read_study(path,reference)
        check(case not in studies, 'Повтор сочетания '+case)
        studies[case]=(rows,comparison,mesh,stress)
        print('Maximum absolute normal stress MPa',max(abs(v) for v in stress.values()))
    if 'G+F' in studies and 'G-F' in studies:
        results=compare_stress(studies['G+F'],studies['G-F'])
        export('sw_stress.csv','member peak_down_MPa peak_up_MPa range_MPa node_id X_mm Y_mm Z_mm '
               'sigma_down_MPa sigma_up_MPa range_frame_MPa delta_MPa',results)
    export('sw_nodes.csv','case node_id joint members X_mm Y_mm Z_mm Ux_mm Uy_mm Uz_mm Ures_mm '
           'Rx_rad Ry_rad Rz_rad Fx_N Fy_N Fz_N peak_Ures Ures_frame_mm norm_delta_U_mm',
           [row for k in sorted(studies) for row in studies[k][0]])
    export('sw_compare.csv','case joint node_id Ux_mm Uy_mm Uz_mm Ures_mm Uz_frame_mm dUz_mm '
           'Fz_N Fz_frame_N dFz_N',
           [row for k in sorted(studies) for row in sorted(studies[k][1])])


if __name__ == '__main__':
    main(sys.argv[1:])

