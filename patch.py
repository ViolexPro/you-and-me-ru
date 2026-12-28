import hashlib, json, shutil, tempfile, subprocess
from pathlib import Path
from archive import rebuild

ROOT = Path(__file__).parent
DATA = json.loads((ROOT/'data.json').read_text(encoding='utf8'))

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def apply(path, undo=False):
    if b'thenoexistencenofyouandme.exe' in subprocess.check_output(['tasklist.exe','/FI','IMAGENAME eq TheNOexistenceNofyouANDme.exe'], creationflags=subprocess.CREATE_NO_WINDOW).lower():
        raise SystemExit('Закройте игру перед установкой или восстановлением.')
    folder = path/'TheNOexistenceNofyouANDme_Data'
    backup = path/'YouAndMe-RU-backup'
    with tempfile.TemporaryDirectory(dir=folder) as temp:
        stage = Path(temp)
        changes = []
        for name,(original,translated,edits) in DATA.items():
            dest = folder/name
            current = digest(dest)
            saved = backup/name
            if current == (original if undo else translated):
                if not undo and not saved.exists():
                    raise SystemExit('Перевод уже установлен. Оригиналы можно вернуть через проверку файлов Steam.')
                continue
            if current != (translated if undo else original):
                raise SystemExit('Другая версия игры или изменённые файлы. Установка отменена.')
            ready = stage/name
            if undo:
                shutil.copyfile(saved, ready)
            else:
                backup.mkdir(exist_ok=True)
                if not saved.exists():
                    shutil.copyfile(dest, stage/'backup')
                    (stage/'backup').rename(saved)
                if digest(saved) != original:
                    raise SystemExit('Резервная копия отличается от оригинала.')
                ready.write_bytes(rebuild(saved.read_bytes(), edits))
            if digest(ready) != (original if undo else translated):
                raise SystemExit('Проверка подготовленных файлов не пройдена.')
            changes.append((dest,ready,current))
        for dest,ready,current in changes:
            if digest(dest) != current:
                raise SystemExit('Файлы игры изменились во время установки.')
            ready.replace(dest)

