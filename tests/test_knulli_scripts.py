"""Tests the scripts that start EmuDrop on Knulli, in a temporary folder and without a network."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
import zipfile
from pathlib import Path
from unittest import mock

os.environ['SDL_VIDEODRIVER'] = 'dummy'
APP = Path(__file__).resolve().parent.parent / 'os' / 'Knulli' / 'EmuDrop'
sys.path[:0] = [str(APP), str(APP / 'scripts')]

try:
    import pygame
except ImportError:
    raise unittest.SkipTest('pygame is only needed on Knulli')

import app_ota
import check_connection
import db_ota
import main_updater
from scripts import knulli_buttons
from scripts.joystick_mapper import JoystickMapper


class KnulliScriptsTest(unittest.TestCase):
    def setUp(self):
        self.old = os.getcwd()
        self.dir = tempfile.mkdtemp()
        os.chdir(self.dir)
        Path('assets').mkdir()
        Path('assets/settings.json').write_text('{"keyMapping": {"CONTROLLER_BUTTON_A": 7, "CONTROLLER_BUTTON_LEFT": [-1, 0]}}')

    def tearDown(self):
        os.chdir(self.old)
        shutil.rmtree(self.dir)

    def test_a_failed_lookup_changes_nothing(self):
        for ota in (app_ota, db_ota):
            screen = mock.Mock()
            with mock.patch.object(ota.requests, 'get', side_effect=OSError('offline')) as get:
                ota.run(screen)
            get.assert_called_once()  # no download attempt
            self.assertIn('timeout', get.call_args.kwargs)
            self.assertNotEqual(get.call_args.kwargs.get('verify'), False)

    def test_rate_limit_is_not_an_update(self):
        response = mock.Mock()
        response.raise_for_status.side_effect = app_ota.requests.HTTPError('403')
        with mock.patch.object(app_ota.requests, 'get', return_value=response):
            self.assertIsNone(app_ota.get_latest_version())

    def test_update_keeps_the_buttons_and_catalog(self):
        Path('assets/catalog.db').write_text('catalog')
        Path('EmuDrop').write_text('old')
        with zipfile.ZipFile('latest_release.zip', 'w') as z:
            z.writestr('EmuDropKnulli/EmuDrop', 'new')
            z.writestr('EmuDropKnulli/assets/settings.json', '{"os": "knulli", "keyMapping": {}}')
        self.assertTrue(app_ota.install_new_version())
        self.assertEqual(Path('EmuDrop').read_text(), 'new')
        self.assertEqual(Path('assets/catalog.db').read_text(), 'catalog')
        self.assertEqual(json.loads(Path('assets/settings.json').read_text()),
                         {'os': 'knulli', 'keyMapping': {'CONTROLLER_BUTTON_A': 7, 'CONTROLLER_BUTTON_LEFT': 8}})

    def test_only_newer_versions_are_installed(self):
        for local, tags, expected in [
            ('v2.1.6-test6', ['v2.1.6'], False), ('v2.1.6-test6', ['v2.1.6-test6'], False), ('v2.1.6-test6', [], False),
            ('v2.1.6-test6', ['9-db'], False), ('v2.1.6-test9', ['v2.1.6-test9', 'v2.1.6-test10', 'v2.1.6'], True),
            ('v2.1.6-test6', ['2.1.10'], True), ('v0.0.0', ['v2.1.6'], True),
        ]:
            with self.subTest(local=local, tags=tags):
                Path('version.txt').write_text(f'{local}\nv2.0.0\n')
                response = mock.Mock(json=lambda: [{'name': tag} for tag in tags])
                with mock.patch.object(app_ota.requests, 'get', return_value=response), \
                        mock.patch.object(app_ota, 'download_latest_release', return_value=False) as download:
                    app_ota.run(mock.Mock())
                self.assertEqual(download.called, expected)

    def test_leftovers_are_removed_and_nothing_else(self):
        Path('downloads/Game').mkdir(parents=True)
        for name in ('downloads/Game/half.zip', 'latest_release.zip', 'catalog.db', 'assets/catalog.db', 'EmuDrop'):
            Path(name).write_text('x')
        for _ in range(2):
            main_updater.remove_leftovers()
        self.assertEqual(sorted(p.name for p in Path('.').iterdir()), ['EmuDrop', 'assets'])
        self.assertTrue(Path('assets/catalog.db').exists())

    def test_buttons_come_from_knulli_once(self):
        inputs = [('a', 'button', 0, 1), ('b', 'button', 1, 1), ('x', 'button', 2, 1), ('y', 'button', 3, 1),
                  ('pageup', 'button', 4, 1), ('pagedown', 'button', 5, 1), ('l2', 'button', 6, 1),
                  ('select', 'button', 8, 1), ('start', 'button', 9, 1),
                  ('up', 'hat', 0, 1), ('right', 'hat', 0, 2), ('down', 'hat', 0, 4), ('left', 'hat', 0, 8)]
        rows = ''.join(f'<input name="{n}" type="{t}" id="{i}" value="{v}" />' for n, t, i, v in inputs)
        Path('es_input.cfg').write_text('<inputList><inputConfig deviceName="Half"><input name="a" type="button" id="0" value="1" />'
                                        f'</inputConfig><inputConfig deviceName="Pad">{rows}</inputConfig></inputList>')
        files = mock.patch.object(knulli_buttons, 'INPUT_FILES', ['missing.cfg', 'es_input.cfg'])
        pad = lambda name: mock.patch.object(knulli_buttons, 'connected_controller', return_value=name)
        for name in ('Half', 'Other', None):
            with files, pad(name):
                self.assertFalse(knulli_buttons.apply('assets/settings.json'))
        with files, pad('Pad'):
            self.assertTrue(knulli_buttons.apply('assets/settings.json'))
            settings = json.loads(Path('assets/settings.json').read_text())
            keys = settings['keyMapping']
            self.assertEqual([keys[f'CONTROLLER_BUTTON_{b}'] for b in
                              ('A', 'B', 'X', 'Y', 'L', 'R', 'SELECT', 'START', 'UP', 'DOWN', 'LEFT', 'RIGHT')],
                             [0, 1, 2, 3, 4, 5, 8, 9, 1, 4, 8, 2])
            keys['CONTROLLER_BUTTON_A'] = 1  # the user's own choice
            Path('assets/settings.json').write_text(json.dumps(settings))
            self.assertFalse(knulli_buttons.apply('assets/settings.json'))
        self.assertIsNone(knulli_buttons.connected_controller())

    def test_online_when_any_server_answers(self):
        def connect(server, timeout):
            asked.append(server)
            if server[0] in answering and len(asked) > misses:
                return mock.Mock()
            raise OSError('unreachable')

        for answering, misses, expected in [
            (['github.com'], 0, True), (['1.1.1.1'], 0, True), (['8.8.8.8'], 0, True),
            (['github.com', '1.1.1.1'], 4, True),  # only the second try gets through
            ([], 0, False),
        ]:
            asked = []
            with self.subTest(answering=answering, misses=misses), \
                    mock.patch.object(check_connection.socket, 'create_connection', side_effect=connect), \
                    mock.patch.object(check_connection.time, 'sleep'):
                self.assertEqual(check_connection.check_internet_connection(), expected)

    def test_servers_that_never_answer_do_not_block_the_start(self):
        with mock.patch.object(check_connection, 'TIMEOUT', 0.1), mock.patch.object(check_connection, 'ROUNDS', 2), \
                mock.patch.object(check_connection, 'try_server', side_effect=lambda *a: time.sleep(20)):
            started = time.monotonic()
            self.assertFalse(check_connection.check_internet_connection())
        self.assertLess(time.monotonic() - started, 4)

    def test_mapping_a_hat_dpad(self):
        E = pygame.event.Event
        press = lambda b: [E(pygame.JOYBUTTONDOWN, button=b), E(pygame.JOYBUTTONUP, button=b)]
        hat = lambda v: [E(pygame.JOYHATMOTION, value=v), E(pygame.JOYHATMOTION, value=(0, 0))]
        events = [press(0)[:1]] + [press(b) for b in range(8)] + [hat(v) for v in ((0, 1), (0, -1), (-1, 0), (1, 0))] + [press(0)]
        mapper = JoystickMapper('assets/settings.json')
        with mock.patch.object(mapper, 'show_message', side_effect=lambda *a, **k: k.get('wait_for_button') and events.pop(0)), \
                mock.patch.object(pygame.event, 'get', side_effect=lambda: events.pop(0)):
            mapper.run()
        keys = json.loads(Path('assets/settings.json').read_text())['keyMapping']
        self.assertEqual([keys[f'CONTROLLER_BUTTON_{d}'] for d in ('A', 'UP', 'DOWN', 'LEFT', 'RIGHT')], [0, 1, 4, 8, 2])


class LauncherTest(unittest.TestCase):
    def test_app_starts_right_after_an_update(self):
        """Updates are unpacked without the permission to run"""
        with tempfile.TemporaryDirectory() as folder:
            app = os.path.join(folder, 'EmuDrop')
            shutil.copytree(APP, app)
            os.makedirs(os.path.join(app, 'assets'))
            with open(os.path.join(app, 'assets', 'settings.json'), 'w') as f:
                json.dump({'keyMapping': {'CONTROLLER_BUTTON_A': 0}, 'keyMappingFromKnulli': True}, f)
            with open(os.path.join(app, 'scripts', 'main_updater.py'), 'w') as f:
                f.write("open('EmuDrop', 'w').write('#!/bin/sh\\ntouch started')")
            subprocess.run([sys.executable, os.path.join(app, 'EmuDrop.pygame')], check=True)
            self.assertTrue(os.path.exists(os.path.join(app, 'started')))


if __name__ == '__main__':
    unittest.main()
