"""Launch a verified RetroArch with the kit's pinned Apple Silicon SameBoy core."""
from contextlib import ExitStack
import fcntl
import hashlib
import os
from pathlib import Path
import platform
import subprocess
import tempfile
import threading

from fastapi import HTTPException
from scripts.storage import PinnedDirectory, StorageError

CORE_FILE = 'sameboy_libretro.dylib'
CORE_DIR = 'runtime/games/cores'
CORE_SHA256 = 'bd66272935c44fc234430f763f2abc97f3d03f235521f31e2757f53374101e40'


def verified_core(root, identity):
    if platform.system() != 'Darwin' or platform.machine() != 'arm64':
        return None
    try:
        with PinnedDirectory(root, CORE_DIR, expected_identity=identity) as cores:
            with cores.open(CORE_FILE, 'rb') as source:
                core = source.read(1024 * 1024)
    except (OSError, StorageError):
        return None
    return core if hashlib.sha256(core).hexdigest() == CORE_SHA256 else None


def launch_game(root, identity, executable, game_fd, filename, file_reference):
    # Private copies keep core verification and ROM selection bound to the bytes
    # the child loads. They also isolate RetroArch from adjacent config overrides.
    with ExitStack() as resources:
        work = Path(resources.enter_context(tempfile.TemporaryDirectory(prefix='offline-kit-game-')))
        core = verified_core(root, identity)
        if core is None:
            raise HTTPException(409, 'SameBoy core failed verification')
        (work / CORE_FILE).write_bytes(core)
        with os.fdopen(os.dup(game_fd), 'rb') as source:
            game = source.read(8 * 1024 * 1024 + 1)
        if len(game) > 8 * 1024 * 1024:
            raise HTTPException(413, 'Game exceeds the supported Game Boy cartridge size')
        rom = work / filename
        rom.write_bytes(game)
        save_key = hashlib.sha256(game).hexdigest()
        saves = resources.enter_context(PinnedDirectory(root, f'runtime/games/saves/{save_key}',
                                                       create=True, expected_identity=identity))
        lock = resources.enter_context(saves.open('session.lock', 'ab'))
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise HTTPException(409, 'This game is already running') from None
        for name in (rom.stem + ext for ext in ('.srm', '.rtc', '.state')):
            if saves.exists(name):
                with saves.open(name, 'rb'):
                    pass
        directory = file_reference(saves.fds[-1])
        config = work / 'retroarch.cfg'
        config.write_text(f'savefile_directory = "{directory}"\n'
                          f'savestate_directory = "{directory}"\n'
                          'video_driver = "glcore"\nsavestate_auto_load = "false"\n'
                          'savestate_auto_save = "false"\nhistory_list_enable = "false"\n'
                          'quit_press_twice = "false"\n'
                          'sort_savefiles_enable = "false"\nsort_savestates_enable = "false"\n')
        process = subprocess.Popen([
            '/usr/bin/sandbox-exec', '-p', '(version 1)(allow default)(deny network*)',
            str(executable), '-c', str(config), '-L', str(work / CORE_FILE),
            str(rom),
        ], cwd=work, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
           pass_fds=(lock.fileno(),), start_new_session=True)
        try:
            code = process.wait(timeout=1)
        except subprocess.TimeoutExpired:
            lifetime = resources.pop_all()

            def wait_for_quit():
                with lifetime:
                    process.wait()

            threading.Thread(target=wait_for_quit, daemon=True).start()
        else:
            raise HTTPException(503, f'RetroArch exited during startup ({code})')
