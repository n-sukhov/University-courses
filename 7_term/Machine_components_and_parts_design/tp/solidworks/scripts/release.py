"""Альбом из листов SOLIDWORKS с оглавлением и ссылками, контроль состава."""
from pathlib import Path
import sys, os, json
here=Path(__file__).resolve().parent
sw=here.parent
tex=sw.parent/'tex'
os.environ.setdefault('XDG_CACHE_HOME',str(here/'tmp'/'cache'))
sys.path[:0]=[str(here/'deps'),str(tex/'data'),str(here/'layout')]
import pymupdf as pdf
from package import check_report,check_calculation,sheets,check_shape

def main():
    check_calculation()
    check_report()
    assert len([p for p in (sw/'parts').glob('*.SLDPRT') if not p.name.startswith('~')])==19
    assert (sw/'КУДМ.38.000.SLDASM').exists()
    assert len([p for p in sw.glob('*.SLDDRW') if not p.name.startswith('~')])==15
    dest=sw/'previews'/'KD.pdf'
    album=pdf.open()
    source=pdf.open(here/'tmp'/'KD.pdf')
    for i,(stem,name,fmt) in enumerate(sheets):
        code=f'{i+1:02d}_{stem}'
        assert (sw/(code+'.SLDDRW')).is_file()
        with pdf.open(sw/'previews'/(code+'.pdf')) as single:
            assert len(single)==1
            check_shape(single[0],fmt)
            assert 'КУДМ.38.' in single[0].get_text()
            album.insert_pdf(single)
    # Области ссылок в миллиметрах листа совпадают с проверенным макетом.
    for i,p in enumerate(source):
        assert abs(album[i].rect.width-p.rect.width)<.1
        assert abs(album[i].rect.height-p.rect.height)<.1
        for link in p.get_links():
            box=link['from']
            assert box.intersects(album[i].rect)
            assert album[i].get_textbox(box+(-2,-2,2,2)).strip(),(i,box)
            album[i].insert_link(dict(kind=pdf.LINK_GOTO,page=link['page'],to=pdf.Point(0,0),**{'from':box}))
    album.set_toc(source.get_toc())
    album.set_metadata({'title':'КУДМ.38.000. Редуктор с электродвигателем',
                        'author':'Сухов Николай Михайлович','subject':'Университет ИТМО. Конструкторская документация',
                        'creator':'SOLIDWORKS 2026. Объединение листов и навигация в PyMuPDF'})
    album.save(dest,deflate=True,garbage=4)
    album.close()
    with pdf.open(dest) as doc:
        assert len(doc)==15 and len(doc.get_toc())==15
        assert [len(p.get_links()) for p in doc]==[len(p.get_links()) for p in source]
        assert all(0<=l['page']<15 for p in doc for l in p.get_links())
        for p in doc:
            assert p.get_pixmap(matrix=pdf.Matrix(.45,.45)).width>240
        print('КД, листов',len(doc),'переходов',sum(len(p.get_links()) for p in doc))
    source.close()
    with pdf.open(tex/'output/pdf/main.pdf') as doc:
        assert len(doc)>0 and len(doc.get_toc())>=3
        assert all(p.get_pixmap(matrix=pdf.Matrix(.6,.6)).width>330 for p in doc)
        assert any('SOLIDWORKS' in p.get_text() and p.get_images() for p in doc)
    print('Проверены ссылки, размеры и рендеринг. Моделей деталей 19, сборок 1, чертежей 15.')
if __name__=='__main__':main()
