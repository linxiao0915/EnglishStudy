"""Windows per-user entry point. Run only with the bundled isolated Python."""
import ctypes
import shutil
import msvcrt
import os
from pathlib import Path
import socket
import sys
import traceback
import webbrowser

ROOT = Path(__file__).resolve().parent
HOME = Path(os.environ['LOCALAPPDATA']) / 'EnglishStudy'
HOME.mkdir(parents=True, exist_ok=True)
DATA = HOME / 'data'
STOP = HOME / 'stop.request'
OPEN = HOME / 'open.request'
LOG = HOME / 'desktop.log'
os.chdir(ROOT)
os.environ.update(ENGLISH_STUDY_ROOT=str(ROOT), ENGLISH_STUDY_DATA_DIR=str(DATA),
                  ENGLISH_STUDY_PACKS_DIR=str(HOME / 'packs'),
                  ENGLISH_STUDY_HOST='127.0.0.1', ENGLISH_STUDY_LAN_MODE='0',
                  ENGLISH_STUDY_ALLOW_CLOUD_TTS='0', ENGLISH_STUDY_SAPI=str(ROOT / 'Speak.exe'))


def acquire(file):
    file.seek(0)
    try:
        msvcrt.locking(file.fileno(), msvcrt.LK_NBLCK, 1)
        return True
    except OSError:
        return False


def models():
    os.environ["HF_HUB_DISABLE_IMPLICIT_TOKEN"] = "1"
    import download_offline_models as dl
    print('EnglishStudy | 正在下载可选离线资源。已有的完整文件将跳过。')
    dest = DATA / 'models'
    failed = []
    for fn in (dl.ensure_ecdict_sqlite, dl.ensure_spacy_model, dl.ensure_asr_model, dl.ensure_kokoro):
        try:
            fn(dest, dl.detect_proxy())
        except Exception as error:
            failed.append(fn.__name__)
            print(fn.__name__, type(error).__name__)
    if failed:
        print('部分下载未完成，请检查网络后重试。', ', '.join(failed))
    print('请从开始菜单停止并重新打开 EnglishStudy，使已下载的资源生效。')
    if sys.stdin.isatty():
        input('按 Enter 关闭窗口。')
    return int(bool(failed))


def run():
    import uvicorn
    for lesson in (ROOT / 'content/packs').iterdir():
        if lesson.is_dir() and not lesson.name.startswith('custom-'):
            target = HOME / 'packs' / lesson.name
            for source in lesson.rglob('*'):
                if source.is_file():
                    dest = target / source.relative_to(lesson)
                    if not dest.exists() or dest.stat().st_size != source.stat().st_size or dest.stat().st_mtime_ns != source.stat().st_mtime_ns:
                        dest.parent.mkdir(parents=True, exist_ok=True)
                        shutil.copy2(source, dest)
    OPEN.unlink(missing_ok=True)
    STOP.unlink(missing_ok=True)
    show = '--headless' not in sys.argv
    with socket.socket() as sock:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        try:
            sock.bind(('127.0.0.1', 8010))
        except OSError:
            sock.bind(('127.0.0.1', 0))
        port = sock.getsockname()[1]
        url = f'http://127.0.0.1:{port}/'
        os.environ['ENGLISH_STUDY_PORT'] = str(port)
        from app.main import app

        class Desktop(uvicorn.Server):
            async def on_tick(self, counter):
                if STOP.exists():
                    STOP.unlink(missing_ok=True)
                    return True
                if counter == 0:
                    print(url, flush=True)
                if (counter == 0 and show) or OPEN.exists():
                    OPEN.unlink(missing_ok=True)
                    webbrowser.open(url)
                return await super().on_tick(counter)

        server = Desktop(uvicorn.Config(app, host='127.0.0.1', port=port,
                                        access_log=False, log_config=None))
        server.run(sockets=[sock])
        if not server.started:
            raise RuntimeError("Local server startup failed")


def main():
    mutex = ctypes.windll.kernel32.CreateMutexW
    mutex.restype = ctypes.c_void_p
    name = "EnglishStudyModelsRunning" if "--models" in sys.argv else "EnglishStudyDesktopRunning"
    mutex(None, False, "Local\\" + name)
    if '--models' in sys.argv:
        with (HOME / 'models.lock').open('a+b') as lock:
            if acquire(lock):
                return models()
            return 1
    with (HOME / 'desktop.lock').open('a+b') as lock:
        if not acquire(lock):
            if '--stop' in sys.argv:
                STOP.touch()
                lock.seek(0)
                msvcrt.locking(lock.fileno(), msvcrt.LK_LOCK, 1)
            else:
                OPEN.touch()
            return 0
        if '--stop' not in sys.argv:
            run()
    return 0


if __name__ == '__main__':
    if sys.stdout is None:
        sys.stdout = sys.stderr = LOG.open('a', encoding='utf-8', buffering=1)
    try:
        sys.exit(main())
    except Exception:
        traceback.print_exc()
        if '--headless' not in sys.argv:
            ctypes.windll.user32.MessageBoxW(None, f'操作失败，请查看日志\n{LOG}', 'EnglishStudy', 16)
        sys.exit(1)
