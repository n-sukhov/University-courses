"""Проверка расчёта, отчёта и размеров. Подготовка макетов DXF для SOLIDWORKS."""
from pathlib import Path
import os
os.environ.setdefault('XDG_CACHE_HOME',str(Path(__file__).resolve().parents[1]/'tmp'/'cache'))
import shutil
import json
import re
import pymupdf as pdf
from structure import ITEMS, ROOT
import ezdxf
from calc import one, two, dyn
from housing import A,B,C

BASE=Path(__file__).resolve().parents[1]
TEX=BASE.parents[1]/'tex'
PDF=BASE/'tmp'
DXF=BASE.parent/'dxf'
IN=BASE/'tmp'/'sheets'
for p in [PDF,DXF]:p.mkdir(exist_ok=True,parents=True)
formats={'A4':(210,297),'A3':(420,297),'A2':(594,420),'A1':(841,594)}
sheets=[
    ('SP1','Спецификация. Документация и детали','A4'),
    ('SP2','Спецификация. Стандартные и прочие изделия','A4'),
    ('SB','Сборочный чертёж','A1'),('E1','Схема деления изделия','A3')]
for obj in ITEMS[:11]:
    sheets.append((f'{obj.pos:03}',obj.code+'  '+obj.name,obj.fmt.replace('А','A')))
def compact(t):
    return re.sub(r'[\s\W]+','',t.lower())
def check_shape(p,fmt):
    w,h=formats[fmt]
    assert abs(p.rect.width*25.4/72-w)<.05 and abs(p.rect.height*25.4/72-h)<.05,fmt
    assert p.get_fonts() and '.notdef' not in p.get_text()
def link(p,r,number):
    p.insert_link({'kind':pdf.LINK_GOTO,'page':number,'from':r,'to':pdf.Point(0,0),'zoom':0})
def rect_expand(r,pad):
    return pdf.Rect(r.x0-pad,r.y0-pad,r.x1+pad,r.y1+pad)
def link_code(p,code,number):
    areas=p.search_for(code)
    assert areas,code
    for r in areas:link(p,rect_expand(r,2),number)
def check_report():
    with pdf.open(TEX/'output'/'pdf'/'main.pdf') as d:
        for i,p in enumerate(d):
            check_shape(p,'A4')
            txt=p.get_text().strip()
            assert '??' not in txt and '�' not in txt and len(txt)>330
            if i>0: assert txt.split()[-1]==str(i+1),i+1
        toc=d.get_toc()
        targets=[l['page']+1 for l in d[2].get_links() if l.get('page',-1)>=0]
        assert targets==[v[2] for v in toc[2:]],'Ссылки содержания'
        assert all(compact(name) in compact(d[n-1].get_text()) for _,name,n in toc)
        assert f'{len(d)} с.' in d[1].get_text()
        txt=' '.join(p.get_text() for p in d)
        assert all(v in txt for v in ['356,35','143,2','0,475','16,38','150','3000'])
        print(f'Записка: {len(d)} с., {len(targets)} ссылок содержания.')
def check_calculation():
    data=json.loads((TEX/'data'/'calculation.json').read_text(encoding='utf8'))
    assert data['dyn']==dyn and data['pairs']==[one,two]
    assert abs(B-A-one['aw'])<1e-7 and abs(C-B-two['aw'])<1e-7
    assert one['u']*two['u']==3000/150
    assert sum(q.qty for q in ITEMS)==29 and [q.pos for q in ITEMS]==list(range(1,20))
def album():
    d=pdf.open()
    d.set_metadata({'title':'КУДМ.38.000. Редуктор с электродвигателем. Конструкторская документация',
                    'author':'Сухов Николай Михайлович','subject':'Университет ИТМО. Вариант 38'})
    toc=[]
    for i,(stem,name,fmt) in enumerate(sheets):
        with pdf.open(IN/(stem+'.pdf')) as doc:
            assert len(doc)==1
            check_shape(doc[0],fmt)
            d.insert_pdf(doc)
        f=IN/(stem+'.dxf')
        model=ezdxf.readfile(f)
        audit=model.audit()
        assert not audit.errors and not audit.fixes and model.units==4
        assert len(model.modelspace())>70
        text='\n'.join(e.dxf.text for e in model.modelspace().query('TEXT'))
        assert (ROOT if i<4 else ITEMS[i-4].code) in text
        assert 'Формат '+fmt in text
        shutil.copyfile(f,DXF/f'{i+1:02d}_{stem}.dxf')
        toc.append([1,name,i+1])
    sp=d[0].get_text()+d[1].get_text()
    assert all(p.code in sp for p in ITEMS[:11])
    assert all(f'Поз. {p.pos}\n{p.qty} шт.' in d[3].get_text() for p in ITEMS)
    for item in ITEMS[:11]:
        j=item.pos+3
        assert item.code in d[j].get_text() and item.name in d[j].get_text()
        link_code(d[0],item.code,j)
        link_code(d[3],item.code,j)
        link_code(d[j],item.code,0)
    link_code(d[0],ROOT+'СБ',2)
    link_code(d[0],ROOT+'Е1',3)
    link_code(d[2],ROOT+'СБ',0)
    link_code(d[3],ROOT+'Е1',0)
    # Выноски выполнены шрифтом высотой 7 мм. Ссылка ставится только на номер позиции.
    page=d[2]
    found=set()
    for bl in page.get_text('dict')['blocks']:
        for line in bl.get('lines',[]):
            for spn in line['spans']:
                t=spn['text'].strip()
                if t.isdigit() and int(t) in range(1,20) and spn['size']>25:
                    pos=int(t)
                    found.add(pos)
                    link(page,rect_expand(pdf.Rect(spn['bbox']),2),pos+3 if pos<=11 else 1)
    assert found==set(range(1,20)),found
    checks={'001':['24,68 ±0,016','37,80 ±0,018'],'002':['82,48 ±0,1'],
            '006':['⌀6,8 h6','⌀10 g6'],'007':['8 H7','⌀10 H7'],'008':['84,8±4,2','101,7±5,1'],
            '010':['⌀6,8 H7','⌀2 H7'],'SB':['0,475 ± 0,020','19*','143,2*']}
    for i,(stem,label,fmt) in enumerate(sheets):
        for term in checks.get(stem,[]):assert term in d[i].get_text(),(stem,term)
    d.set_toc(toc)
    d.save(PDF/'KD.pdf',garbage=4,deflate=True)
    d.close()
    with pdf.open(PDF/'KD.pdf') as check:
        assert len(check)==15
        links=[l for p in check for l in p.get_links()]
        assert all(0<=l['page']<15 for l in links)
        print(f'Альбом: {len(check)} листов, {len(found)} позиций, {len(links)} переходов. Проверка 15 DXF пройдена.')
if __name__=='__main__':
    check_calculation()
    if (TEX/'output'/'pdf'/'main.pdf').exists():check_report()
    album()
