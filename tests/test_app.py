"""Runs the real app without a display against a tiny catalog.

Set SCREENSHOT_DIR to also save what each view looks like on every screen size.
"""
import ast
import ctypes
import glob
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import xml.etree.ElementTree as ET
import zipfile
from dataclasses import fields
from http.server import BaseHTTPRequestHandler, HTTPServer, ThreadingHTTPServer
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WORK = tempfile.mkdtemp(prefix='emudrop-test-')
os.environ['SDL_VIDEODRIVER'] = 'dummy'
os.environ['LANGUAGE'] = 'en'
os.environ['ROMS_DIR'] = os.path.join(WORK, 'Roms')
os.environ['EXECUTABLES_DIR'] = WORK
sys.path.insert(0, ROOT)
shutil.copytree(os.path.join(ROOT, 'assets'), os.path.join(WORK, 'assets'),
                ignore=shutil.ignore_patterns('catalog.db', 'romm.json', 'language.txt', 'cache'))
sys.argv[0] = os.path.join(WORK, 'main.py')  # Config finds the assets next to the program
os.chdir(WORK)  # the log file goes to the current directory

import sqlite3

import sdl2
import sdl2.sdlimage

from app import GameDownloaderApp
from data import portmaster
from data.romm import RommLibrary
from ui.base_view import BaseView, _font_name
from utils import i18n
from utils.alert_manager import AlertManager
from utils.config import Config
from utils.download_manager import DownloadManager, GameProp
from utils.games_extractor_converter import GamesExtractorConverter
from utils.screenscrapper import ScreenScraper
from utils.texture_manager import TextureManager

SCREENS = [(1280, 720), (1024, 768), (720, 720), (640, 480)]
SCREENSHOT_DIR = os.environ.get('SCREENSHOT_DIR')


def tearDownModule():
    os.chdir(ROOT)
    shutil.rmtree(WORK)


def create_catalog():
    db = sqlite3.connect(os.path.join(Config.ASSETS_DIR, 'catalog.db'))
    db.executescript('''
        CREATE TABLE platforms (id TEXT, name TEXT, image TEXT, isExtractable, canBeRenamed);
        CREATE TABLE sources (id INTEGER PRIMARY KEY, source_name TEXT);
        CREATE TABLE games (id INTEGER PRIMARY KEY, platform_id TEXT, source_id INTEGER, name, image_url, game_url, attributes);
        CREATE VIRTUAL TABLE games_fts USING fts5(id, name);
    ''')
    for i, system in enumerate(['PS', 'GBA', 'SFC', 'MD', 'N64', 'PSP', 'DC', 'GG', 'MS', 'FC', 'WS']):
        db.execute('INSERT INTO platforms VALUES (?, ?, ?, 1, 1)', (system, f'Platform {system}', f'{system}.png'))
        db.execute('INSERT INTO games (platform_id, source_id, name) VALUES (?, 3, ?)', (system, f'Only {system}'))
    db.executemany('INSERT INTO sources VALUES (?, ?)', [(1, 'One'), (2, 'Two'), (3, 'Three')])
    names = [f'Game {i:02}' for i in range(23)] + [
        'Pokémon – A Very Long Title That Certainly Does Not Fit In One Row (Europe) (En,Fr,De)', 'Spider-Man']
    for name in names:
        db.execute("INSERT INTO games (platform_id, source_id, name, game_url) VALUES ('PS', 1, ?, 'http://x/y')", (name,))
    db.execute('INSERT INTO games_fts SELECT id, name FROM games')
    db.commit()
    db.close()


class TranslationTest(unittest.TestCase):
    def test_every_text_is_translated_everywhere(self):
        texts = {'Catalog', 'Sources', 'Language'}  # passed to tr() by name
        for path in glob.glob(os.path.join(ROOT, '*.py')) + glob.glob(os.path.join(ROOT, '[adu]*', '*.py')):
            with open(path, encoding='utf-8') as f:
                for node in ast.walk(ast.parse(f.read())):
                    if isinstance(node, ast.Call) and getattr(node.func, 'id', getattr(node.func, 'attr', '')) in (
                            'tr', '_run_command'):
                        texts.update(arg.value for arg in node.args if isinstance(arg, ast.Constant) and arg.value)
        self.assertGreater(len(texts), 70)
        for code in set(i18n.languages()) - {'en'}:
            translations = i18n._read(code)
            self.assertEqual(texts - {'OK', 'RomM'} - set(translations), set(), code)
            for text, translation in translations.items():
                self.assertEqual(sorted(re.findall(r'{\w+}', text)), sorted(re.findall(r'{\w+}', translation)), code)

    def test_language_codes(self):
        for code, expected in [
            ('en.lang', 'en'), ('jp.lang', 'ja'), ('br.lang', 'pt_BR'), ('cht.lang', 'zh_TW'), ('ua.lang', 'uk'),
            ('fr_FR', 'fr'), ('pt_BR', 'pt_BR'), ('pt_PT.UTF-8', 'pt'), ('zh_CN', 'zh_CN'), ('zh-Hant-HK', 'zh_TW'),
            ('de_AT:en', 'de'), ('C.UTF-8', None), ('xx', None), ('', None),
        ]:
            self.assertEqual(i18n.match(code), expected, code)

    def test_system_language(self):
        path = os.path.join(WORK, 'system.json')
        for content, expected in [('{"vol":\t6,\n\t"language":\t"vn.lang"}', 'vi'), ('{"language": "xx.lang"}', 'en'),
                                  ('#system.language=en_US\nsystem.language=ko_KR\n', 'ko'), ('broken', 'el')]:
            with open(path, 'w') as f:
                f.write(content)
            with mock.patch.object(i18n, 'SYSTEM_SETTINGS', [(path, pattern) for _, pattern in i18n.SYSTEM_SETTINGS]), \
                    mock.patch.dict(os.environ, LANGUAGE='el_GR.UTF-8'):
                self.assertEqual(i18n.system_language(), expected, content)


class AppTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        create_catalog()
        with mock.patch.object(Config, 'LOADING_ANIMATION_SPEED', 0):
            cls.app = GameDownloaderApp()

    @classmethod
    def tearDownClass(cls):
        cls.app.cleanup()

    def setUp(self):
        from app import NavigationState, ViewState
        self.app.view_state = ViewState()
        self.app.nav_state = NavigationState()
        self.app.downloads = {}
        self.app.search_text = ""
        self.app.cached_games = {}
        self.app.toast = ("", 0)

    def press(self, *keys):
        for key in keys:
            self.app._handle_input_event(key)

    def current_games(self):
        return [game['name'] for game in self.app._get_current_games_list()[1]]

    def test_every_view_renders_on_every_screen(self):
        def screenshot(name):
            # The views log their errors and carry on, so look for those
            with self.assertNoLogs('utils.logger', 'ERROR'):
                self.app._render()
            if SCREENSHOT_DIR:
                surface = sdl2.SDL_CreateRGBSurfaceWithFormat(0, width, height, 32, sdl2.SDL_PIXELFORMAT_RGBA32)
                sdl2.SDL_RenderReadPixels(self.app.renderer, None, sdl2.SDL_PIXELFORMAT_RGBA32,
                                          surface.contents.pixels, surface.contents.pitch)
                path = os.path.join(SCREENSHOT_DIR, f'{width}x{height}-{name}.png')
                sdl2.sdlimage.IMG_SavePNG(surface, path.encode())
                sdl2.SDL_FreeSurface(surface)

        for width, height in SCREENS:
            with self.subTest(screen=(width, height)):
                self.setUp()
                sdl2.SDL_SetWindowSize(self.app.window, width, height)
                Config.update_screen_size(width, height)
                event = sdl2.SDL_Event()
                while sdl2.SDL_PollEvent(ctypes.byref(event)):
                    pass
                self.press(sdl2.SDLK_RIGHT)
                screenshot('platforms')
                self.app.nav_state.selected_platform = [p['id'] for p in self.app.cached_platforms].index('PS')
                self.press(sdl2.SDLK_RETURN, sdl2.SDLK_PAGEUP, sdl2.SDLK_PAGEUP, sdl2.SDLK_DOWN, sdl2.SDLK_DOWN,
                           sdl2.SDLK_DOWN)
                self.app.is_image_loaded = True
                screenshot('games')
                self.press(sdl2.SDLK_s)
                screenshot('sources')
                self.press(sdl2.SDLK_BACKSPACE, sdl2.SDLK_SPACE)
                self.app.search_text = 'GAME'
                screenshot('search')
                self.press(sdl2.SDLK_BACKSPACE)
                states = [dict(state='downloading', progress=37, total_size=166e6, current_size=61e6, download_speed=12e6),
                          dict(state='downloading', progress=70, total_size=9e8, current_size=6e8, is_paused=True),
                          dict(state='processing', progress=100, current_operation='Extracting'),
                          dict(state='error', error_message='404 Client Error:\nNot Found'),
                          dict(state='queued', queue_position=1), dict(state='scraping')]
                for i, state in enumerate(states):
                    manager = DownloadManager({f.name: '' for f in fields(GameProp)} | {'name': f'Game {i}'})
                    manager.status.update(state)
                    self.app.downloads[f'Game {i}'] = {'manager': manager}
                self.app._show_toast('Downloading: Game 1')
                screenshot('toast')
                self.app.toast = ("", 0)
                self.press(sdl2.SDLK_d)
                screenshot('downloads')
                self.press(sdl2.SDLK_RETURN)
                screenshot('confirm')

    def test_every_language_can_be_shown(self):
        self.addCleanup(i18n.use, 'en')
        for code in i18n.languages():
            i18n.use(code)
            for text in map(i18n.visual, i18n._read(code).values()):
                font = BaseView._open_font(_font_name(text, code), 12)
                missing = [char for char in text if not sdl2.sdlttf.TTF_GlyphIsProvided(font, ord(char))]
                self.assertEqual(missing, [], f'{code}: run tools/build_cjk_fonts.py? {text}')

    def test_arabic_keeps_sizes_readable(self):
        self.addCleanup(i18n.use, 'en')
        i18n.use('ar')
        self.assertTrue(i18n.visual(i18n.tr('Free: {free} of {total}', free='1.5 GB', total='29.7 GB')).startswith('29.7 GB'))
        self.assertIn('1.5 GB', i18n.visual(i18n.tr('Free: {free} of {total}', free='1.5 GB', total='29.7 GB')))
        self.assertTrue(i18n.visual('58.2 MB / 158.3 MB   ·   ' + i18n.tr('{time} left', time='1m 8s'))
                        .startswith('58.2 MB / 158.3 MB   ·   1m 8s '))

    def test_language_picker(self):
        self.addCleanup(i18n.choose, '')
        self.press(sdl2.SDLK_s)
        self.assertEqual((self.app.view_state.mode, self.app.nav_state.selected_source), ('languages', 0))
        self.app.nav_state.selected_source = [card['id'] for card in self.app._get_cards()].index('de')
        self.press(sdl2.SDLK_RETURN)
        self.app._render()
        self.assertEqual(self.app.view_state.mode, 'platforms')
        self.assertEqual(self.app.cached_platforms[0]['name'], 'Alle Plattformen')
        self.assertEqual(i18n.chosen_language(), 'de')
        self.press(sdl2.SDLK_s, sdl2.SDLK_BACKSPACE)  # leaving changes nothing
        self.assertEqual((self.app.view_state.mode, i18n.language), ('platforms', 'de'))

    def test_grid_navigation(self):
        move = self.app._handle_grid_navigation
        up, down, left, right = sdl2.SDLK_UP, sdl2.SDLK_DOWN, sdl2.SDLK_LEFT, sdl2.SDLK_RIGHT
        # 11 items: a full page of 3x3 and a second page holding items 9 and 10
        for key, start, expected in [
            (right, 0, 1), (down, 0, 3), (left, 0, 0), (up, 0, 0),
            (right, 2, 9), (right, 5, 10), (down, 6, 9), (down, 8, 10),  # on to the next page
            (left, 9, 2), (up, 10, 7),  # back to the previous page
            (down, 9, 9), (right, 10, 10),  # nothing there
        ]:
            with self.subTest(key=key, start=start):
                self.assertEqual(move(key, 11, start), expected)

    def test_face_buttons_win_over_hat_values(self):
        # TrimUI: A is button 1, and the D-pad is a hat whose UP value is also 1
        with mock.patch.multiple(Config, CONTROLLER_BUTTON_A=1, CONTROLLER_BUTTON_B=0, CONTROLLER_BUTTON_X=3,
                                 CONTROLLER_BUTTON_Y=2, CONTROLLER_BUTTON_L=4, CONTROLLER_BUTTON_R=5,
                                 CONTROLLER_BUTTON_UP=1, CONTROLLER_BUTTON_DOWN=4,
                                 CONTROLLER_BUTTON_LEFT=8, CONTROLLER_BUTTON_RIGHT=2):
            self.assertEqual(self.app._controller_key(1), sdl2.SDLK_RETURN)
            self.assertEqual(self.app._controller_key(2), sdl2.SDLK_SPACE)
            self.assertEqual(self.app._controller_key(4), sdl2.SDLK_PAGEDOWN)
            self.assertIsNone(self.app._controller_key(99))

    def play(self, *events, step=0.01):
        """Send (kind, value) input events, one per step of a pretend clock. Returns the keys they acted as."""
        keys, clock = [], [1000.0]
        app = self.app
        app.held_keys, app.held_hat_key, app.last_input = {}, None, {}
        app.controller_heard = False
        event = sdl2.SDL_Event()
        while sdl2.SDL_PollEvent(ctypes.byref(event)):
            pass
        with mock.patch.object(app, '_handle_input_event', side_effect=lambda key: keys.append(key) or True), \
                mock.patch('app.time', mock.Mock(time=lambda: clock[0], monotonic=lambda: clock[0])):
            for kind, value in events:
                if kind == 'wait':
                    clock[0] += value
                    app._process_events()
                    continue
                event = sdl2.SDL_Event()
                if kind == 'hat':
                    event.type, event.jhat.value = sdl2.SDL_JOYHATMOTION, value
                elif kind in ('down', 'up'):
                    event.type = sdl2.SDL_JOYBUTTONDOWN if kind == 'down' else sdl2.SDL_JOYBUTTONUP
                    event.jbutton.button = value
                else:
                    event.type, event.key.keysym.sym = sdl2.SDL_KEYDOWN, value
                sdl2.SDL_PushEvent(ctypes.byref(event))
                app._process_events()
                clock[0] += step
        return keys

    def test_one_press_moves_one_step(self):
        right, down, centre = sdl2.SDL_HAT_RIGHT, sdl2.SDL_HAT_DOWN, sdl2.SDL_HAT_CENTERED
        key = sdl2.SDLK_RIGHT
        for name, events in {
            'plain': [('hat', right), ('wait', .1), ('hat', centre)],
            'rolls over a diagonal': [('hat', right), ('wait', .1), ('hat', right | down), ('wait', .1),
                                      ('hat', right), ('hat', centre)],
            'bounces': [('hat', right), ('hat', centre), ('hat', right), ('wait', .1), ('hat', centre)],
            'also sent as a key': [('hat', right), ('key', key), ('wait', .2), ('key', key), ('hat', centre)],
            'key comes first': [('key', key), ('hat', right), ('wait', .1), ('hat', centre)],
            'key comes again on release': [('hat', right), ('wait', .1), ('hat', centre), ('key', key)],
        }.items():
            with self.subTest(name):
                self.assertEqual(self.play(('wait', 1), *events), [key])

    def test_start_that_also_comes_as_enter(self):
        with mock.patch.multiple(Config, CONTROLLER_BUTTON_START=60, CONTROLLER_BUTTON_A=61):
            tap = [('down', 61), ('up', 61), ('wait', 1)]
            for start in ([('down', 60), ('key', sdl2.SDLK_RETURN), ('wait', .3), ('up', 60)],
                          [('key', sdl2.SDLK_RETURN), ('down', 60), ('wait', .3), ('up', 60)],
                          [('down', 60), ('wait', .3), ('up', 60), ('key', sdl2.SDLK_RETURN)]):
                self.assertEqual(self.play(*tap, *start), [sdl2.SDLK_RETURN, sdl2.SDLK_p])

    # The TrimUI Smart Pro on Knulli: button numbers, and the keyboard copy that comes 2 ms before each press
    SMART_PRO = {'A': 0, 'B': 1, 'X': 2, 'Y': 3, 'L': 4, 'R': 5, 'SELECT': 8, 'START': 9}
    SMART_PRO_HAT = {'UP': 1, 'RIGHT': 2, 'DOWN': 4, 'LEFT': 8}
    SMART_PRO_KEYS = {'A': sdl2.SDLK_a, 'B': sdl2.SDLK_BACKSPACE, 'X': sdl2.SDLK_d, 'Y': sdl2.SDLK_SPACE,
                      'START': sdl2.SDLK_RETURN, 'SELECT': sdl2.SDLK_s, 'UP': sdl2.SDLK_UP, 'DOWN': sdl2.SDLK_DOWN,
                      'LEFT': sdl2.SDLK_LEFT, 'RIGHT': sdl2.SDLK_RIGHT}

    def smart_pro(self):
        """Pretend to be a Smart Pro. Returns a function that presses buttons and says whether the app keeps running."""
        mapping = {**self.SMART_PRO, **self.SMART_PRO_HAT}
        patch = mock.patch.multiple(Config, **{f'CONTROLLER_BUTTON_{k}': v for k, v in mapping.items()})
        patch.start()
        self.addCleanup(patch.stop)
        clock = [5000.0]
        patch = mock.patch('app.time', mock.Mock(time=lambda: clock[0], monotonic=lambda: clock[0]))
        patch.start()
        self.addCleanup(patch.stop)
        app = self.app
        app.held_keys, app.held_hat_key, app.last_input, app.last_pause_toggle = {}, None, {}, 0.0
        app.controller_heard = True
        self.addCleanup(setattr, app, 'controller_heard', False)
        self.addCleanup(app.held_keys.clear)

        def send(kind, value):
            event = sdl2.SDL_Event()
            event.type = kind
            if kind == sdl2.SDL_KEYDOWN:
                event.key.keysym.sym = value
            elif kind == sdl2.SDL_JOYHATMOTION:
                event.jhat.value = value
            else:
                event.jbutton.button = value
            sdl2.SDL_PushEvent(ctypes.byref(event))
            running = app._process_events()
            clock[0] += 0.002
            return running

        def press(*names, hold=0.1, gap=0.3):
            running = True
            for name in names:
                running &= send(sdl2.SDL_KEYDOWN, self.SMART_PRO_KEYS.get(name, sdl2.SDLK_F1))
                hat = self.SMART_PRO_HAT.get(name)
                down, up = ((sdl2.SDL_JOYHATMOTION, hat), (sdl2.SDL_JOYHATMOTION, 0)) if hat else (
                    (sdl2.SDL_JOYBUTTONDOWN, self.SMART_PRO[name]), (sdl2.SDL_JOYBUTTONUP, self.SMART_PRO[name]))
                running &= send(*down)
                clock[0] += hold
                running &= send(*up)
                clock[0] += gap
            app._render()
            return running
        while sdl2.SDL_PollEvent(ctypes.byref(sdl2.SDL_Event())):
            pass
        return press

    def test_quitting_and_lost_connections_leave_nothing_behind(self):
        class Slow(BaseHTTPRequestHandler):
            def do_GET(self):
                self.send_response(200)
                self.send_header('Content-Length', str(50_000_000))
                self.end_headers()
                try:
                    for _ in range(20 if 'lost' in self.path else 2000):
                        self.wfile.write(b'x' * 20000)
                        time.sleep(0.005)
                except OSError:
                    pass

            def log_message(self, *args):
                pass

        server = ThreadingHTTPServer(('127.0.0.1', 0), Slow)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.shutdown)

        def start(name):
            manager = self.add_download(name, 'queued')
            manager.game_prop.game_url = f'http://127.0.0.1:{server.server_port}/{name}.zip'
            self.assertTrue(manager.start_download())
            return manager

        def wait_until(condition):
            end = time.time() + 5
            while not condition() and time.time() < end:
                time.sleep(0.01)
            self.assertTrue(condition())

        running, paused, lost = start('running'), start('paused'), start('lost')
        wait_until(lambda: running.status['current_size'] and paused.status['current_size'])
        paused.pause()
        time.sleep(0.15)
        size = paused.status['current_size']
        time.sleep(0.15)
        self.assertEqual(paused.status['current_size'], size)
        paused.resume()
        wait_until(lambda: paused.status['current_size'] > size)
        paused.pause()
        # The connection drops: it says so, tidies up, and the others go on
        wait_until(lambda: lost.status['state'] == 'error')
        wait_until(lambda: not os.path.exists(lost.download_path))
        self.assertTrue(lost.status['error_message'])
        lost.pause()
        self.assertFalse(lost.status['is_paused'])
        # Quitting stops running and paused ones quickly
        started = time.time()
        for manager in (running, paused, lost):
            manager.cancel()
        self.assertLess(time.time() - started, 2)
        self.assertEqual(os.listdir(Config.DOWNLOAD_DIR), [])

    def test_every_button_hint_is_true_on_a_smart_pro(self):
        press, app = self.smart_pro(), self.app
        view, nav = app.view_state, app.nav_state
        app._render()
        with self.assertNoLogs('utils.logger', 'ERROR'), mock.patch.object(DownloadManager, 'get_game_size_async'):
            # Platforms: one step per press, also for the very first one
            press('RIGHT')
            self.assertEqual(nav.selected_platform, 1)
            press('DOWN', 'LEFT', 'UP')
            self.assertEqual(nav.selected_platform, 0)
            press('R')
            self.assertEqual(nav.platform_page, 1)
            press('L')
            self.assertEqual(nav.platform_page, 0)
            press('SELECT')
            self.assertEqual(view.mode, 'languages')
            press('B')
            self.assertEqual(view.mode, 'platforms')
            press('X')
            self.assertEqual(view.mode, 'download_status')
            press('B')
            self.assertEqual(view.mode, 'platforms')
            self.assertTrue(press('B'))
            self.assertEqual((view.showing_confirmation, view.confirmation_type), (True, 'exit'))
            self.assertTrue(press('B'))
            self.assertFalse(view.showing_confirmation)
            press('B', 'LEFT')
            self.assertFalse(press('A'))  # Exit
            press('B')
            # Games
            nav.selected_platform = [p['id'] for p in app.cached_platforms].index('PS')
            press('A')
            self.assertEqual(view.mode, 'games')
            press('DOWN', 'DOWN')
            self.assertEqual(nav.selected_game, 2)
            press('R')
            self.assertEqual(nav.game_page, 1)
            press('L')
            self.assertEqual(nav.game_page, 0)
            press('Y')
            self.assertTrue(view.showing_keyboard)
            press('A')
            self.assertEqual(app.search_text, '1')
            press('Y')
            self.assertEqual(app.search_text, '')
            press('B')
            self.assertFalse(view.showing_keyboard)
            press('SELECT')
            self.assertEqual(view.mode, 'sources')
            press('B')
            self.assertEqual(view.mode, 'games')
            press('A')
            self.assertEqual(view.confirmation_type, 'download')
            press('B')
            self.assertFalse(view.showing_confirmation)
            # Downloads
            manager = self.add_download('First', 'downloading')
            press('X')
            self.assertEqual(view.mode, 'download_status')
            for button in ('START', 'A'):
                for paused in (True, False):
                    press(button)
                    self.assertEqual((manager.status['is_paused'], view.showing_confirmation), (paused, False))
            press('X')
            self.assertEqual(view.confirmation_type, 'cancel')
            press('B')
            self.assertIn('First', app.downloads)
            press('X', 'LEFT', 'A')
            self.assertEqual(app.downloads, {})
            press('B')
            self.assertEqual(view.mode, 'games')

    def test_random_buttons_never_break_anything(self):
        import random
        self.addCleanup(i18n.use, 'en')
        self.addCleanup(i18n.choose, '')
        first = int(os.environ.get('MONKEY_FIRST_SEED', 0))
        for seed in range(first, first + 3):
            with self.subTest(seed=seed):
                self.setUp()
                self.app.selected_download, self.app.scroll_offset = None, 0
                rng, press = random.Random(seed), self.smart_pro()
                self.app._render()
                names = list(self.SMART_PRO) + list(self.SMART_PRO_HAT) * 2
                done = []
                with self.assertNoLogs('utils.logger', 'ERROR'), \
                        mock.patch.object(DownloadManager, 'start_download'), \
                        mock.patch.object(DownloadManager, 'get_game_size_async'):
                    for step in range(400):
                        if step % 40 == 0:
                            self.add_download(f'Download {step} ' + 'long ' * rng.randint(0, 40),
                                              rng.choice(['queued', 'downloading', 'processing', 'error']))
                        if step % 55 == 54 and self.app.downloads:
                            rng.choice(list(self.app.downloads.values()))['manager'].status['state'] = 'completed'
                        self.app._update_downloads()
                        done.append(rng.choice(names))
                        try:
                            press(done[-1], hold=rng.choice((.03, .1, .7)), gap=rng.choice((.07, .3)))
                        except Exception as e:
                            raise AssertionError(f'{done[-12:]} in {self.app.view_state}') from e
                        view = self.app.view_state
                        self.assertIn(view.mode, ('platforms', 'games', 'sources', 'languages', 'download_status'))
                        if self.app.downloads and view.mode == 'download_status':
                            self.assertIn(self.app.selected_download, self.app.downloads, done[-12:])

    def test_quick_taps_and_holding_still_work(self):
        right, down, centre = sdl2.SDL_HAT_RIGHT, sdl2.SDL_HAT_DOWN, sdl2.SDL_HAT_CENTERED
        tap = [('hat', right), ('wait', .06), ('hat', centre), ('wait', .06)]
        self.assertEqual(self.play(*tap * 3), [sdl2.SDLK_RIGHT] * 3)
        self.assertEqual(self.play(('hat', right), ('hat', down), ('hat', centre)), [sdl2.SDLK_RIGHT, sdl2.SDLK_DOWN])
        self.assertEqual(self.play(('hat', right), ('wait', .3), ('wait', .2), ('wait', .13), ('hat', centre), ('wait', 1)),
                         [sdl2.SDLK_RIGHT] * 3)
        self.assertEqual(self.play(('key', sdl2.SDLK_RIGHT), ('wait', .2), ('key', sdl2.SDLK_RIGHT)), [sdl2.SDLK_RIGHT] * 2)
        with mock.patch.multiple(Config, CONTROLLER_BUTTON_RIGHT=60):
            self.assertEqual(self.play(('down', 60), ('wait', .5), ('up', 60), ('wait', 1)), [sdl2.SDLK_RIGHT] * 2)

    def add_download(self, name, state):
        manager = DownloadManager({f.name: '' for f in fields(GameProp)} | {'name': name})
        manager.status['state'] = state
        self.app.downloads[name] = {'manager': manager}
        return manager

    def test_a_failed_download_is_shown(self):
        manager = self.add_download('Game', 'processing')
        self.app._update_downloads()
        manager.status['state'] = 'error'
        self.app.needs_redraw = False
        self.app._update_downloads()
        self.assertTrue(self.app.needs_redraw)
        self.assertEqual(self.app.toast[0], 'Failed: Game')

    def test_only_the_download_asked_about_is_stopped(self):
        first, second = self.add_download('First', 'processing'), self.add_download('Second', 'processing')
        self.press(sdl2.SDLK_d, sdl2.SDLK_d)
        first.status['state'] = 'completed'  # while the dialog is open
        self.app._update_downloads()
        self.press(sdl2.SDLK_LEFT, sdl2.SDLK_RETURN)
        self.assertEqual(list(self.app.downloads), ['Second'])
        self.assertEqual(second.status['state'], 'processing')

    def test_pausing_never_asks(self):
        manager = self.add_download('First', 'downloading')
        self.press(sdl2.SDLK_d)
        for key in (sdl2.SDLK_p, sdl2.SDLK_RETURN):
            for paused in (True, False):
                self.app.last_pause_toggle = 0
                self.press(key)
                self.assertEqual(manager.status['is_paused'], paused)
                self.assertEqual(manager.pause_download.is_set(), paused)
                self.assertFalse(self.app.view_state.showing_confirmation)
        # One press that arrives as both keys
        self.app.last_pause_toggle = 0
        self.press(sdl2.SDLK_p, sdl2.SDLK_RETURN)
        self.assertTrue(manager.status['is_paused'])
        # Stopping still asks, and START does nothing behind the question
        self.press(sdl2.SDLK_d)
        self.assertTrue(self.app.view_state.showing_confirmation)
        self.app.last_pause_toggle = 0
        self.press(sdl2.SDLK_p)
        self.assertTrue(manager.status['is_paused'])

    def test_pages_of_downloads_and_games(self):
        for i in range(12):
            self.add_download(f'{i}', 'processing')
        self.press(sdl2.SDLK_d, sdl2.SDLK_PAGEUP)
        self.assertEqual(self.app.selected_download, '5')
        self.press(sdl2.SDLK_PAGEDOWN)
        self.assertEqual((self.app.selected_download, self.app.scroll_offset), ('0', 0))
        self.press(sdl2.SDLK_BACKSPACE)
        self.app.nav_state.selected_platform = [p['id'] for p in self.app.database.get_platforms()].index('PS')
        self.press(sdl2.SDLK_RETURN, *[sdl2.SDLK_DOWN] * 8, sdl2.SDLK_RIGHT)
        self.assertEqual((self.app.nav_state.game_page, self.app.nav_state.selected_game), (1, 8))
        self.press(sdl2.SDLK_RIGHT)  # the last page has 6 games
        self.assertEqual((self.app.nav_state.game_page, self.app.nav_state.selected_game), (2, 5))

    def test_covers(self):
        """The cover on screen loads even after scrolling past others, and a bad one is only tried once"""
        textures, asked, go = TextureManager(self.app.renderer), [], threading.Event()
        bad = os.path.join(WORK, 'bad.png')
        with open(bad, 'w') as f:
            f.write('not an image')

        def download(url):
            asked.append(url)
            go.wait(5)
            return {'http://a': None, 'http://c': bad}[url]

        def wait_for(url):
            for _ in range(200):
                if textures.get_texture(url):
                    return True
                time.sleep(0.01)

        with mock.patch('utils.texture_manager.ImageCache.download_image', side_effect=download):
            for url in ('http://a', 'http://b', 'http://c'):
                self.assertIsNone(textures.get_texture(url))
                while not asked:  # the first download has to be busy while the others are asked for
                    time.sleep(0.01)
            go.set()
            for _ in range(200):  # without asking again
                if 'http://c' in textures.image_paths:
                    break
                time.sleep(0.01)
            self.assertTrue(wait_for('http://c'))
            self.assertTrue(wait_for('http://a'))
        self.assertEqual(asked, ['http://a', 'http://c'])
        textures.cleanup()

    def test_game_list_is_kept_safe(self):
        folder = os.path.join(os.environ['ROMS_DIR'], Config.SYSTEMS_MAPPING['GBA'])
        os.makedirs(folder, exist_ok=True)
        path = os.path.join(folder, 'gamelist.xml')
        scraper = ScreenScraper()
        with open(path, 'w') as f:
            f.write('<gameList><game id="9"><path>./Old.zip</path><favorite>true</favorite></game></gameList>')
        for _ in range(2):
            scraper._add_to_gamelist('GBA', 'New.zip', 'New-image.png')
        games = ET.parse(path).getroot().findall('game')
        self.assertEqual([(g.findtext('path'), g.findtext('name')) for g in games], [('./Old.zip', None), ('./New.zip', 'New')])
        self.assertEqual((games[0].get('id'), games[0].findtext('favorite')), ('9', 'true'))
        # A list that can't be read is left alone, and the game still counts as installed
        with open(path, 'w') as f:
            f.write('<gameList><game>')
        with mock.patch.dict(os.environ, IMGS_DIR=os.path.join(WORK, '{SYSTEM}', '{IMAGE_NAME}.png')), \
                mock.patch.object(Config, 'SYSTEMS_OS', 'knulli'), \
                mock.patch.object(scraper.session, 'get', side_effect=OSError):
            scraper.scrape_rom(None, 'New.zip', 'GBA')
        with open(path) as f:
            self.assertEqual(f.read(), '<gameList><game>')

    def test_source_is_chosen_by_id_and_only_on_select(self):
        self.app._render()
        self.app.nav_state.selected_platform = [p['id'] for p in self.app.cached_platforms].index('PS')
        self.press(sdl2.SDLK_RETURN, sdl2.SDLK_PAGEUP, sdl2.SDLK_s)
        # PS has sources 1 and 3: the third card is source 3
        self.press(sdl2.SDLK_RIGHT, sdl2.SDLK_RIGHT, sdl2.SDLK_BACKSPACE)
        self.assertEqual(self.app._get_current_games_list()[0], 26)
        self.press(sdl2.SDLK_s, sdl2.SDLK_RIGHT, sdl2.SDLK_RIGHT, sdl2.SDLK_RETURN)
        self.assertEqual(self.current_games(), ['Only PS'])

    def test_search_accepts_punctuation(self):
        self.app._render()
        self.press(sdl2.SDLK_RETURN)
        for text, expected in [('SPIDER-MAN', ['Spider-Man']), ('GAME 07', ['Game 07']), ('"', []), ('?-', [])]:
            with self.subTest(text=text), self.assertNoLogs('data.database', 'ERROR'):
                self.app.search_text = text
                self.assertEqual(self.current_games(), expected)

    def test_confirmation_starts_on_the_safe_answer(self):
        self.press(sdl2.SDLK_BACKSPACE)
        self.assertEqual(self.app.view_state.confirmation_type, 'exit')
        self.assertTrue(self.app._handle_input_event(sdl2.SDLK_RETURN), 'A must not exit right away')


class ExitTest(unittest.TestCase):
    def test_closing_does_not_wait_for_background_work(self):
        code = '''
import sys, threading, time, types
sys.modules['dotenv'] = types.SimpleNamespace(load_dotenv=lambda: None)
sys.path.insert(0, sys.argv[1])
import app, main
class App:
    def run(self):
        threading.Thread(target=time.sleep, args=(30,)).start()
main.GameDownloaderApp = App
sys.argv[0] = 'main.py'
main.main()
'''
        result = subprocess.run([sys.executable, '-c', code.replace('sys.argv[1]', repr(ROOT)).replace(
            "import app, main", f"sys.argv[0] = {os.path.join(WORK, 'main.py')!r}\nimport app, main")],
            timeout=15, capture_output=True, text=True, cwd=WORK)
        self.assertEqual(result.returncode, 0, result.stderr)


@unittest.skipUnless(shutil.which('7z'), 'needs 7z')
class SplitArchiveTest(unittest.TestCase):
    def test_parts_are_joined_into_the_disc_image(self):
        """Archives holding game.001, game.002, ... (issue #16)"""
        link = os.path.join(WORK, '7z')
        if not os.path.exists(link):
            os.symlink(shutil.which('7z'), link)
        image = bytes(0x8001) + b'CD001' + os.urandom(300_000)
        folder = tempfile.mkdtemp(dir=WORK)
        parts = tempfile.mkdtemp(dir=WORK)
        for i in range(4):
            with open(os.path.join(parts, f'game.{i + 1:03}'), 'wb') as f:
                f.write(image[i * 100_000:(i + 1) * 100_000])
        subprocess.run(['7z', 'a', os.path.join(folder, 'game.zip'), '.'], cwd=parts, check=True,
                       stdout=subprocess.DEVNULL)

        game = mock.Mock(platform_id='PSP', isExtractable=True, canBeRenamed=True)
        game.name = 'Game'
        names = GamesExtractorConverter({}, game, folder).move_game()
        self.assertEqual(names, ['game.iso'])
        with open(os.path.join(os.environ['ROMS_DIR'], Config.SYSTEMS_MAPPING['PSP'], 'game.iso'), 'rb') as f:
            self.assertEqual(f.read(), image)


class PortMasterTest(unittest.TestCase):
    """Lists and downloads ports from a stand-in, into a folder standing in for PortMaster's"""

    def setUp(self):
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, 'w') as archive:
            archive.writestr('Zelda Like.sh', '#!/bin/bash')
            archive.writestr('zelda/data.bin', 'data')
        content, runtime = buffer.getvalue(), b'a game engine'

        def port(name, title, **attr):
            return {'name': name, 'attr': {'title': title, 'image': {'screenshot': 'screenshot.jpg', 'covers': []}, **attr},
                    'source': {'url': f'{self.url}/{name}'}}

        class Handler(BaseHTTPRequestHandler):
            def do_GET(handler):
                files = {'/zelda.like.zip': content, '/engine.squashfs': runtime}
                utils = {'engine.squashfs': {
                    'runtime_name': 'engine.squashfs', 'runtime_arch': 'aarch64', 'size': len(runtime),
                    'md5': hashlib.md5(runtime).hexdigest(), 'url': self.url + '/engine.squashfs'}}
                body = files.get(handler.path) or json.dumps({'utils': utils, 'ports': {p['name']: p for p in [
                    port('zelda.like.zip', 'Zelda Like', rtr=True, arch=[], runtime=['engine']),
                    port('bought.zip', 'Bought Game', rtr=False, arch=['aarch64', 'armhf'],
                         image={'screenshot': 's.png', 'covers': ['my cover.png']}),
                    port('old.zip', 'Only 32-bit', rtr=True, arch=['armhf']),
                    port('beta.zip', 'Testing', rtr=True, exp=True)]}}).encode()
                handler.send_response(200)
                handler.send_header('Content-Length', str(len(body)))
                handler.end_headers()
                handler.wfile.write(body)

            def log_message(self, *args):
                pass

        server = HTTPServer(('127.0.0.1', 0), Handler)
        self.url = f'http://127.0.0.1:{server.server_port}'
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        self.folder, self.ports, roms = (tempfile.mkdtemp(dir=WORK) for _ in range(3))
        self.menu = os.path.join(roms, Config.SYSTEMS_MAPPING['PORTMASTER'])
        os.makedirs(self.menu)
        for patch in (mock.patch('utils.download_manager.ScreenScraper'),
                      mock.patch.object(portmaster, 'PORTS_URL', self.url + '/ports.json'),
                      mock.patch.object(portmaster, '_ports', []),
                      mock.patch.dict(os.environ, PORTMASTER_DIR=self.folder, PORTS_DIR=self.ports, ROMS_DIR=roms)):
            patch.start()
            self.addCleanup(patch.stop)

    def test_only_offered_when_installed(self):
        self.assertTrue(portmaster.is_installed())
        for folder in ('', os.path.join(self.folder, 'missing')):
            with mock.patch.dict(os.environ, PORTMASTER_DIR=folder):
                self.assertFalse(portmaster.is_installed())

    def test_list_filter_and_search(self):
        def names(**filters):
            total, games = portmaster.get_games(**filters)
            return total, [game['name'] for game in games]
        self.assertEqual(names(), (2, ['Bought Game', 'Zelda Like']))
        self.assertEqual(names(limit=1, offset=1), (2, ['Zelda Like']))
        self.assertEqual(names(source_id=portmaster.READY), (1, ['Zelda Like']))
        self.assertEqual(names(source_id=portmaster.NEEDS_FILES), (1, ['Bought Game']))
        self.assertEqual(names(search_text='LIKE zel'), (1, ['Zelda Like']))
        bought, zelda = portmaster.get_games()[1]
        self.assertTrue(bought['image_url'].endswith('/ports/bought/my%20cover.png'))
        self.assertTrue(zelda['image_url'].endswith('/ports/zelda.like/screenshot.jpg'))
        self.assertEqual(bought['source_name'], 'Needs your own game files')

    def install(self):
        manager = DownloadManager(portmaster.get_games()[1][1])
        manager.start_download()
        manager.download_thread.join(10)
        return manager

    def files(self, folder):
        return sorted(os.path.relpath(os.path.join(path, name), folder)
                      for path, _, names in os.walk(folder) for name in names)

    def test_port_is_installed_with_its_runtime(self):
        with open(os.path.join(self.menu, 'PORTS_cache7.db'), 'w'):
            pass
        manager = self.install()
        self.assertEqual((manager.status['state'], manager.status['error_message']), ('completed', ''))
        self.assertEqual(self.files(self.ports), ['Zelda Like.sh', 'zelda/data.bin'])
        self.assertEqual(self.files(self.menu), ['Zelda Like.sh'])
        self.assertTrue(os.access(os.path.join(self.menu, 'Zelda Like.sh'), os.X_OK))
        self.assertEqual(self.files(self.folder), ['libs/engine.squashfs'])
        self.assertFalse(os.path.exists(manager.download_path))

    def test_damaged_runtime_installs_nothing(self):
        portmaster.get_games()
        with mock.patch.dict(portmaster._ports[1]['runtimes'][0], md5='0'):
            self.assertEqual(self.install().status['state'], 'error')
        self.assertEqual((self.files(self.ports), self.files(self.menu), self.files(self.folder)), ([], [], []))

    def test_failed_install_is_removed_unless_it_was_there_before(self):
        def fail(archive, name, folder):
            archive.extract(name, folder)
            raise OSError('disk full')
        with mock.patch.object(portmaster, '_extract', side_effect=fail):
            self.assertEqual(self.install().status['state'], 'error')
            self.assertEqual((os.listdir(self.ports), os.listdir(self.menu)), ([], []))
            os.makedirs(os.path.join(self.ports, 'zelda', 'saves'))
            self.assertEqual(self.install().status['state'], 'error')
        self.assertTrue(os.path.isdir(os.path.join(self.ports, 'zelda', 'saves')))

    def test_unreachable_list_is_reported(self):
        alerts = AlertManager.get_instance()
        self.addCleanup(alerts.hide_alert)
        with mock.patch.object(portmaster, 'PORTS_URL', 'http://127.0.0.1:1/ports.json'):
            self.assertEqual(portmaster.get_games(), (0, []))
        self.assertEqual(alerts.get_message(), "Can't load PortMaster")


class RommTest(unittest.TestCase):
    """Against a stand-in that answers like RomM's documented API"""

    def test_browse_and_download_url(self):
        requests_seen = []

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                requests_seen.append((self.path, self.headers.get('Authorization')))
                body = {
                    '/api/platforms': [
                        {'id': 7, 'slug': 'psx', 'name': 'PlayStation', 'custom_name': None, 'rom_count': 1},
                        {'id': 8, 'slug': 'ps5', 'name': 'PlayStation 5', 'custom_name': None, 'rom_count': 1}],
                    '/api/roms': {'total': 1, 'items': [{
                        'id': 42, 'platform_id': 7, 'name': None, 'fs_name': 'Café & Co', 'has_multiple_files': True,
                        'url_cover': '', 'path_cover_small': '/assets/cover.png'}]},
                }[self.path.split('?')[0]]
                self.send_response(200)
                self.end_headers()
                self.wfile.write(json.dumps(body).encode())

            def log_message(self, *args):
                pass

        server = HTTPServer(('127.0.0.1', 0), Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        url = f'http://127.0.0.1:{server.server_port}'

        library = RommLibrary(url + '/', 'user', 'pass')
        self.assertEqual([p['name'] for p in library.get_platforms()], ['All Platforms', 'PlayStation'])
        total, games = library.get_games(7, 0, ' cafe ', 10, 0)
        self.assertEqual(total, 1)
        self.assertEqual(games[0]['platform_id'], 'PS')
        self.assertEqual(games[0]['image_url'], url + '/assets/cover.png')
        self.assertIn('platform_ids=7', requests_seen[-1][0])
        self.assertIn('search_term=cafe', requests_seen[-1][0])
        self.assertTrue(requests_seen[-1][1].startswith('Basic '))

        manager = DownloadManager(games[0], library.auth)
        self.assertEqual(manager.session.auth, ('user', 'pass'))
        self.assertTrue(manager._get_download_url().startswith(url + '/api/roms/42/content/'))
        self.assertEqual(manager.filename, 'Café & Co.zip')

    def test_login_is_read_from_the_assets_folder(self):
        self.assertIsNone(RommLibrary.from_config())
        path = os.path.join(Config.ASSETS_DIR, 'romm.json')
        with open(path, 'w') as f:
            json.dump({'url': 'http://romm/', 'username': 'user', 'password': 'pass'}, f)
        self.addCleanup(os.remove, path)
        library = RommLibrary.from_config()
        self.assertEqual((library.url, library.auth), ('http://romm', ('user', 'pass')))

    def test_unreachable_server_is_reported(self):
        library = RommLibrary('http://127.0.0.1:1', 'user', 'pass')
        self.assertEqual(library.get_platforms(), [])


if __name__ == '__main__':
    unittest.main()
