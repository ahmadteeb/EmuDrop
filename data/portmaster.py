"""
PortMaster's ports (https://portmaster.games), listed as one platform of the catalog.

They are installed without opening PortMaster, but need its files to run.
"""
import contextlib
import glob
import hashlib
import os
import shutil
import threading
import zipfile
from urllib.parse import quote

import requests

from utils.alert_manager import AlertManager
from utils.config import Config
from utils.i18n import tr
from utils.logger import logger

PLATFORM_ID = 'PORTMASTER'
PORTS_URL = "https://github.com/PortsMaster/PortMaster-New/releases/latest/download/ports.json"
IMAGES_URL = "https://raw.githubusercontent.com/PortsMaster/PortMaster-New/main/ports"
READY, NEEDS_FILES = 1, 2  # source IDs

_install_lock = threading.Lock()  # two ports can need the same runtime
_ports = []  # filled the first time the platform is opened


def is_installed() -> bool:
    """Whether the launch script's PORTMASTER_DIR exists"""
    return os.path.isdir(os.environ.get('PORTMASTER_DIR', ''))


def install(file_path: str, url: str, cancelled: threading.Event, on_progress) -> list:
    """
    Install a downloaded port, and the runtime it needs. PortMaster finds ports that were unpacked like this.

    Args:
        url: Where the port was downloaded from
        on_progress: Called with the percentage of a runtime download

    Returns:
        The names of the port's scripts, which are what the system's menu lists
    """
    menu_dir = os.path.join(os.environ['ROMS_DIR'], Config.SYSTEMS_MAPPING[PLATFORM_ID])
    ports_dir = os.environ.get('PORTS_DIR') or menu_dir
    # Some ROCKNIX versions keep the scripts apart
    split_dir = os.path.join(os.environ['ROMS_DIR'], 'ports_scripts')
    script_dirs = [split_dir] if os.path.isdir(split_dir) else {ports_dir, menu_dir}

    port = next(port for port in _ports if port['game_url'] == url)
    with _install_lock, zipfile.ZipFile(file_path) as archive:
        for runtime in port['runtimes']:
            _install_runtime(runtime, cancelled, on_progress)

        names = [name for name in archive.namelist() if not name.endswith('/')]
        if any(name.startswith('/') or '..' in name.split('/') for name in names):
            raise ValueError("Unsafe path in the port's archive")
        scripts = [name for name in names if '/' not in name and name.lower().endswith('.sh')]
        files = [name for name in names if '/' in name]
        new_folders = [folder for folder in {name.split('/')[0] for name in files}
                       if not os.path.exists(os.path.join(ports_dir, folder))]
        try:
            for name in files:
                if cancelled.is_set():
                    raise RuntimeError("Operation cancelled")
                _extract(archive, name, ports_dir)
        except Exception:
            for folder in new_folders:
                shutil.rmtree(os.path.join(ports_dir, folder), ignore_errors=True)
            raise
        # Last, so the menu never lists half a port
        for folder in script_dirs:
            for name in scripts:
                _extract(archive, name, folder)

    # TrimUI's menu only lists new files after this is gone
    for cache in glob.glob(os.path.join(glob.escape(menu_dir), '*_cache7.db')):
        os.remove(cache)
    return scripts


def _extract(archive: zipfile.ZipFile, name: str, folder: str) -> None:
    path = archive.extract(name, folder)
    with contextlib.suppress(OSError):  # SD cards often have no permissions to set
        os.chmod(path, 0o755)


def _install_runtime(runtime: dict, cancelled: threading.Event, on_progress) -> None:
    folder = os.path.join(os.environ['PORTMASTER_DIR'], 'libs')
    target = os.path.join(folder, runtime['runtime_name'])
    if os.path.exists(target):
        return
    os.makedirs(folder, exist_ok=True)
    try:
        with requests.get(runtime['url'], stream=True, timeout=30) as response, open(target + '.part', 'wb') as file:
            response.raise_for_status()
            md5, done = hashlib.md5(), 0
            for chunk in response.iter_content(chunk_size=1 << 16):
                if cancelled.is_set():
                    raise RuntimeError("Operation cancelled")
                file.write(chunk)
                md5.update(chunk)
                done += len(chunk)
                on_progress(done * 100 // runtime['size'])
        if md5.hexdigest() != runtime['md5']:
            raise ValueError(f"{runtime['runtime_name']} is damaged")
        os.replace(target + '.part', target)
    finally:
        with contextlib.suppress(FileNotFoundError):
            os.remove(target + '.part')


def get_platform() -> dict:
    return {'id': PLATFORM_ID, 'name': "PortMaster", 'image': "portmaster.png"}


def get_sources() -> list:
    return [{'id': 0, 'source_name': tr("All Sources")},
            {'id': READY, 'source_name': tr("Ready to play")},
            {'id': NEEDS_FILES, 'source_name': tr("Needs your own game files")}]


def get_games(source_id=None, search_text=None, limit=None, offset=None):
    """Get the total number of matching ports and one page of them"""
    try:
        _load()
    except (requests.RequestException, ValueError, KeyError) as e:
        logger.error(f"Can't load PortMaster's ports: {e!r}")
        AlertManager.get_instance().show_error(tr("Can't load PortMaster"),
                                               tr("Check your internet connection and try again."))
        return 0, []
    words = (search_text or '').lower().split()
    found = [port for port in _ports
             if (not source_id or port['source_id'] == source_id) and all(w in port['name'].lower() for w in words)]
    start = offset or 0
    names = {source['id']: source['source_name'] for source in get_sources()}
    return len(found), [{**port, 'source_name': names[port['source_id']]}
                        for port in found[start:start + limit if limit else None]]


def _load() -> None:
    if _ports:
        return
    response = requests.get(PORTS_URL, timeout=Config.TIMEOUT)
    response.raise_for_status()
    catalog = response.json()
    runtimes = {runtime['runtime_name']: runtime for runtime in catalog['utils'].values()
                if runtime.get('runtime_arch') == 'aarch64'}
    ports = [_to_game(port, runtimes) for port in catalog['ports'].values()
             # Not every device can run 32-bit ports, and testing versions are not for everyone
             if 'aarch64' in (port['attr'].get('arch') or ['aarch64']) and not port['attr'].get('exp')]
    _ports.extend(sorted(ports, key=lambda port: port['name'].lower()))


def _to_game(port: dict, runtimes: dict) -> dict:
    attr = port['attr']
    images = attr.get('image') or {}
    image = (images.get('covers') or [images.get('screenshot')])[0]
    folder = port['name'].rsplit('.', 1)[0]
    needed = [name if name.endswith('.squashfs') else f'{name}.squashfs' for name in attr.get('runtime') or []]
    return {
        'id': port['name'], 'name': attr['title'], 'platform_id': PLATFORM_ID, 'platform_name': "PortMaster",
        'source_id': READY if attr.get('rtr') else NEEDS_FILES,
        'image_url': f"{IMAGES_URL}/{quote(folder)}/{quote(image)}" if image else None,
        'game_url': port['source']['url'], 'isExtractable': False, 'canBeRenamed': False, 'attributes': '',
        'runtimes': [runtimes[name] for name in needed if name in runtimes]  # a few ports name one that is gone
    }
