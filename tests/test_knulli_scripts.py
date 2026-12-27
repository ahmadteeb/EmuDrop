"""Tests the scripts that start EmuDrop on Knulli, in a temporary folder and without a network."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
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

    def test_ping_that_hangs_means_offline(self):
        with mock.patch.object(check_connection.subprocess, 'run', side_effect=subprocess.TimeoutExpired('ping', 5)):
            self.assertFalse(check_connection.check_internet_connection())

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


if __name__ == '__main__':
    unittest.main()
