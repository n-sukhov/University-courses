"""Проверки выпуска КУДМ.38.000. Размеры на листах задаются в миллиметрах."""
from pathlib import Path
import json
import re
import sys
from collections import Counter
from math import isclose
here=Path(__file__).resolve().parent
sw=here.parent
tex=sw.parent/'tex'
sys.path[:0]=[str(here/'deps'),str(here/'layout'),str(tex/'data')]
from structure import ITEMS,ROOT
from check_drawings import check
from package import sheets,check_report,check_calculation
import pymupdf as pdf

def close(a,b):return abs(a-b)<.01

def audit():
    logs=here/'logs'
    lines=['КУДМ.38.000. Проверка электронной редакции 02','']
    check_report()
    check_calculation()
    data=json.loads((tex/'data'/'calculation.json').read_text('utf-8'))
    def dec(v,n=2):return f'{v:.{n}f}'.replace('.',',')
    with pdf.open(tex/'output/pdf/main.pdf') as report:
        content='\n'.join(p.get_text() for p in report)
        assert ROOT+'ПЗ' in report[0].get_text()
        for i,p in enumerate(report):
            words=p.get_text('words')
            if i:
                footer=words.pop()
                assert footer[4]==str(i+1) and abs((footer[0]+footer[2])*25.4/144-105)<.5
            assert all(w[0]*25.4/72>=29 and w[2]*25.4/72<=196 and w[1]*25.4/72>=18.4 and w[3]*25.4/72<=278.4 for w in words),i+1
        aux=(tex/'build'/'main.aux').read_text('utf-8')
        citations=list(dict.fromkeys(k for m in re.findall(r'\\citation\{([^}]+)\}',aux) for k in m.split(',')))
        assert citations==re.findall(r'\\bibcite\{([^}]+)\}',aux)
        nums=[]
        for rx in (r'(?m)^\((\d+)\)$',r'Рисунок (\d+) —',r'Таблица (\d+) —'):
            seq=list(map(int,re.findall(rx,content)))
            assert seq and seq==list(range(1,len(seq)+1))
            nums.append(len(seq))
        summary=f'{len(report)} с., 1 кн., {nums[1]} рис., {nums[2]} табл., {len(citations)} источников'
        assert summary in report[1].get_text()
        assert all(t in content for t in (dec(data['critical']['yield_slot']),dec(data['clutch']['Fmax'],1),
            dec(data['dyn']['Tclutch']),dec(data['accuracy']['total']),dec(data['clutch']['moment_turn']),
            dec(data['clutch']['moment_turn']/6),dec(data['clutch']['moment_turn']/24)))
        lines.extend([summary+'.',f'Сквозная нумерация формул от 1 до {nums[0]}. Проверены поля, номера страниц, порядок источников и переходы из содержания.',''])
    total=views=0
    for idx,(stem,name,fmt) in enumerate(sheets,1):
        tag=f'{idx:02d}_{stem}'
        src=here/'sheets'/(tag+'.sheet')
        cmds=[l.split('\t') for l in src.read_text('utf-8').splitlines()]
        check(src,False,False,True)
        texts=[c for c in cmds if c[0]=='T']
        labels=[c[5] for c in texts]
        heights=set(float(c[3]) for c in texts)
        assert heights<={1.8,2.5,3.5,5.,7.,10.,14.,20.,28.,40.},(tag,heights)
        assert 'Вер.' in labels and '02' in labels and 'Формат '+fmt in labels
        if idx==2: # Форма 2а, последующий лист спецификации.
            assert '2' in labels and 'Лист' in labels and 'Разраб.' not in labels
        else:
            assert 'Сухов' in labels and 'Колганов' in labels
        code=(ROOT if idx<3 else ROOT+'СБ' if idx==3 else ROOT+'Е1' if idx==4 else ITEMS[idx-5].code)
        assert any(c[5]==code and c[3]=='7' for c in texts),code
        if idx>2:assert any(c[5]==code and c[4]=='180' for c in texts)
        if idx==3:
            assert set(range(1,20))=={int(c[5]) for c in texts if c[3]=='7' and c[5].isdigit()}
            a,b=labels.index('Техническая характеристика'),labels.index('Технические требования')
            assert all(c[3]=='3.5' for c in texts[a:])
            assert any('Размеры для справок' in t for t in labels[b:])
            assert not any('Размеры для справок' in t for t in labels[a:b])
        if idx==4:
            for item in ITEMS:assert 'Поз. '+str(item.pos) in labels
        if idx==1:assert all(ROOT+t in labels for t in ('СБ','Е1','ПЗ'))
        if idx in (7,8,9,15):
            g=[gear for pair in data['pairs'] for gear in pair['gears']][{7:0,8:1,9:3,15:2}[idx]]
            for key in ('Mmin','Mmax','D','df'):
                assert any(dec(g[key],3) in v for v in labels),(tag,key)
        if idx in (10,14):
            assert all(v in labels for v in ('[4±0,05]',))
            assert any('[⌀2 H7]' in v for v in labels) and any('совместно' in v for v in labels)
        if idx==12:
            for key in ('F2','F3'):
                assert any(v.startswith(dec(data['clutch'][key],1)+'±') for v in labels)
        if idx in (3,5):
            for p,t in zip(data['pairs'],data['accuracy']['fa_drawing']):
                assert any(dec(p['aw'])+' ±'+dec(t/1000,3) in v for v in labels)
        w,h=map(float,cmds[0][1:3])
        for x1,y1,x2,y2 in [(20,5,w-5,5),(w-5,5,w-5,h-5),(w-5,h-5,20,h-5),(20,h-5,20,5)]:
            assert any(c[0]=='L' and int(c[2])==4 and all(close(float(v),t) for v,t in zip(c[4:8],(x1,y1,x2,y2))) for c in cmds),tag
        d=pdf.open(sw/'previews'/(tag+'.pdf'))
        widths={round(item['width']*25.4/72,2) for item in d[0].get_drawings() if item.get('width')}
        assert {.25,.70}<=widths and widths<={.25,.7,1.0},(tag,widths)
        d.close()
        log=(logs/(tag+'.log')).read_text('utf-8-sig')
        m=re.search(r'Проверка открытия .+ errors=0 warnings=0 views=(\d+) notes=(\d+)/(\d+)',log.splitlines()[-1])
        assert m,tag
        v,n,k=map(int,m.groups())
        assert n==k and v==sum(c[0] in ('I','V') for c in cmds)
        views+=v;total+=n
        lines.append(f'{tag}   {code}   {fmt}   {w:g}×{h:g}   видов {v}   надписей {n}   проверено')
    report=(logs/'Check.log').read_text('utf-8').rsplit('34.5.2 Check',1)[-1]
    for term in ('Reopened e=0 w=0','NeedsRebuild=0','Interferences=0','Рабочая active=29 fixed=29','Без кожуха active=22','Зубчатые передачи active=14'):
        assert term in report,term
    actual=Counter(int(t) for t in re.findall(r'^\d+:\d+:\d+ (\d\d) .+?   \(',report,re.M))
    assert actual==Counter({it.pos:it.qty for it in ITEMS}),actual
    asm=float(re.search(r'Assembly kg=([0-9.]+)',report)[1])
    mass=data['mass']['total_kg']
    assert isclose(mass,asm,abs_tol=.0001)
    lines.extend(['',f'Примечаний {total}, связанных видов {views}. Все 15 документов открыты в SOLIDWORKS.',
        'Контуры рамок, высоты шрифта, обозначения, версии и толщина линий проверены.',
        'В рабочей конфигурации 19 позиций, 29 компонентов. Объёмных пересечений не найдено.',
        f'Масса в SOLIDWORKS {dec(asm,7)} кг, расчётная масса {dec(mass,7)} кг.',
        'Сверка не заменяет подписей ответственных лиц, нормоконтроля и испытаний.'])
    (logs/'Контроль.txt').write_text('\n'.join(lines)+'\n','utf-8-sig')
    print(*lines[-5:],sep='\n')
if __name__=='__main__':audit()
