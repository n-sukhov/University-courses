"""Собрать переносимый архив с сохранением относительных путей моделей."""
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

base=Path(__file__).resolve().parent.parent
target=base/'SolidWorks_tp.zip'
plans=['*.SLDASM','*.SLDDRW','parts/*.SLDPRT','README.txt','scripts/KUDM.sldmat',
       'previews/KD.pdf','previews/*.png','scripts/logs/Контроль.txt']
paths=sorted(f for mask in plans for f in base.glob(mask) if f.is_file() and not f.name.startswith('~'))
for kind,n in [('.SLDASM',1),('.SLDPRT',19),('.SLDDRW',15)]:
    assert len([p for p in paths if p.suffix.upper()==kind])==n
with ZipFile(target,'w',compression=ZIP_DEFLATED,compresslevel=6) as z:
    for p in paths:z.write(p,'solidworks/'+p.relative_to(base).as_posix())
with ZipFile(target) as z:
    assert z.testzip() is None
    for p in paths:assert z.read('solidworks/'+p.relative_to(base).as_posix())==p.read_bytes()
print(target.name, len(paths), 'файлов, размер', target.stat().st_size)

