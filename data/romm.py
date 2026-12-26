"""
Browse a self-hosted RomM server (https://github.com/rommapp/romm) as a library.
"""
import json
import os
from typing import Optional
from urllib.parse import quote

import requests

from utils.alert_manager import AlertManager
from utils.config import Config
from utils.i18n import tr
from utils.logger import logger

# RomM platform slug -> EmuDrop system. Platforms that are not listed are hidden,
# because there would be no folder to download their games to.
SYSTEMS = {
    '3do': 'PANASONIC', 'acpc': 'CPC', 'amiga': 'AMIGA', 'arcade': 'MAME', 'atari-st': 'ATARIST',
    'atari2600': 'ATARI2600', 'atari5200': 'ATARI5200', 'atari7800': 'ATARI7800', 'c64': 'C64',
    'colecovision': 'COLECO', 'cps1': 'CPS1', 'cps2': 'CPS2', 'cps3': 'CPS3', 'dc': 'DC', 'dos': 'DOS',
    'famicom': 'FC', 'fbneo': 'FBNEO', 'fds': 'FDS', 'gamegear': 'GG', 'gb': 'GB', 'gba': 'GBA', 'gbc': 'GBC',
    'genesis': 'MD', 'lynx': 'LYNX', 'mame': 'MAME', 'msx': 'MSX', 'msx2': 'MSX2', 'n64': 'N64',
    'naomi': 'NAOMI', 'nds': 'NDS', 'neo-geo-cd': 'NEOCD', 'neo-geo-pocket': 'NGP',
    'neo-geo-pocket-color': 'NGC', 'neogeoaes': 'NEOGEO', 'neogeomvs': 'NEOGEO', 'nes': 'FC', 'pc-fx': 'PCFX',
    'psp': 'PSP', 'psx': 'PS', 'saturn': 'SATURN', 'sega32': 'SEGA32X', 'segacd': 'SEGACD', 'sfam': 'SFC',
    'sg1000': 'SG1000', 'sharp-x68000': 'X68000', 'sms': 'MS', 'snes': 'SFC', 'tg16': 'PCE',
    'turbografx-cd': 'PCECD', 'virtualboy': 'VB', 'wonderswan': 'WS', 'wonderswan-color': 'WSC', 'zxs': 'ZXS',
}

# Emulators for these load the archive itself
KEEP_ARCHIVED = {'CPS1', 'CPS2', 'CPS3', 'DOS', 'FBNEO', 'MAME', 'NAOMI', 'NEOGEO'}


class RommLibrary:
    """Offers the same methods as data.database.Database, backed by RomM's API"""
    name = "RomM"

    @classmethod
    def from_config(cls) -> Optional['RommLibrary']:
        """Create the library from assets/romm.json, or return None if it is not set up"""
        path = os.path.join(Config.ASSETS_DIR, 'romm.json')
        if not os.path.exists(path):
            return None
        try:
            with open(path, 'r', encoding='utf-8') as f:
                settings = json.load(f)
            return cls(settings['url'], settings['username'], settings['password'])
        except (OSError, ValueError, KeyError, TypeError) as e:
            logger.error(f"Ignoring invalid romm.json: {e!r}")
            return None

    def __init__(self, url: str, username: str, password: str) -> None:
        self.url = url.rstrip('/')
        self.auth = (username, password)
        self.platforms = {}  # RomM platform ID -> platform

    def close(self) -> None:
        """Nothing is kept open between requests"""

    def _get(self, path: str, params: dict = None):
        response = requests.get(f"{self.url}/api/{path}", params=params, auth=self.auth, timeout=Config.TIMEOUT)
        response.raise_for_status()
        return response.json()

    def _report(self, error: Exception) -> None:
        logger.error(f"RomM request failed: {error}")
        status = getattr(getattr(error, 'response', None), 'status_code', None)
        detail = tr("Check the username and password in assets/romm.json") if status in (401, 403) else \
            tr("Check the address in assets/romm.json and that the server is running")
        AlertManager.get_instance().show_error(tr("Can't load from RomM"), detail)

    def get_platforms(self) -> list:
        """Get the platforms that have games and a matching system"""
        try:
            self.platforms = {
                p['id']: {'id': p['id'], 'system': SYSTEMS[p['slug']], 'image': f"{SYSTEMS[p['slug']]}.png",
                          'name': p.get('custom_name') or p['name']}
                for p in self._get('platforms')
                if p['slug'] in SYSTEMS and SYSTEMS[p['slug']] in Config.SYSTEMS_MAPPING and p['rom_count']
            }
        except (requests.RequestException, ValueError, KeyError) as e:
            self._report(e)
            return []
        if not self.platforms:
            return []
        return [{'id': "ALL", 'name': tr("All Platforms"), 'image': "all.png"}] + \
            sorted(self.platforms.values(), key=lambda p: p['name'].lower())

    def get_sources(self, platform_id) -> list:
        """RomM is a single source"""
        return [{'id': 0, 'source_name': self.name}]

    def get_games(self, platform_id, source_id=None, search_text=None, limit=None, offset=None):
        """Get the total number of matching games and one page of them"""
        params = {'platform_ids': list(self.platforms) if platform_id == "ALL" else [platform_id],
                  'order_by': 'name', 'order_dir': 'asc', 'limit': limit, 'offset': offset}
        if search_text and search_text.strip():
            params['search_term'] = search_text.strip()
        try:
            page = self._get('roms', params)
            return page['total'], [self._to_game(rom) for rom in page['items']]
        except (requests.RequestException, ValueError, KeyError) as e:
            self._report(e)
            return 0, []

    def _to_game(self, rom: dict) -> dict:
        platform = self.platforms[rom['platform_id']]
        # RomM zips games made of several files while sending them
        file_name = rom['fs_name'] + ('.zip' if rom.get('has_multiple_files') else '')
        cover = rom.get('url_cover') or rom.get('path_cover_small')
        if cover and cover.startswith('/'):
            cover = self.url + cover
        return {
            'id': rom['id'], 'name': rom.get('name') or rom['fs_name'],
            'platform_id': platform['system'], 'platform_name': platform['name'], 'source_name': self.name,
            'image_url': cover or None, 'game_url': f"{self.url}/api/roms/{rom['id']}/content/{quote(file_name)}",
            'isExtractable': platform['system'] not in KEEP_ARCHIVED, 'canBeRenamed': True, 'attributes': ''
        }
