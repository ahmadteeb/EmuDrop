"""Take the button numbers from Knulli's own controller settings, so that they match the printed letters."""
import json
import os
import xml.etree.ElementTree as ET

# The user's own settings come first
INPUT_FILES = [
    '/userdata/system/configs/emulationstation/es_input.cfg',
    '/usr/share/emulationstation/es_input.cfg',
]
NAMES = {
    'a': 'A', 'b': 'B', 'x': 'X', 'y': 'Y', 'pageup': 'L', 'pagedown': 'R', 'select': 'SELECT', 'start': 'START',
    'up': 'UP', 'down': 'DOWN', 'left': 'LEFT', 'right': 'RIGHT',
}
DONE = 'keyMappingFromKnulli'


def connected_controller():
    """Name of the first controller, or None"""
    import pygame
    started = not pygame.joystick.get_init()  # leave the rest of pygame alone, the setup screen needs it
    pygame.joystick.init()
    try:
        return pygame.joystick.Joystick(0).get_name() if pygame.joystick.get_count() else None
    finally:
        if started:
            pygame.joystick.quit()


def read_mapping(controller, files=None):
    """Get the mapping for a controller, or None if Knulli does not know all its buttons"""
    for path in files or INPUT_FILES:
        try:
            configs = ET.parse(path).getroot().findall('inputConfig')
        except (OSError, ET.ParseError):
            continue
        for config in configs:
            if config.get('deviceName') != controller:
                continue
            mapping = {}
            for item in config.findall('input'):
                name = NAMES.get(item.get('name'))
                if name and item.get('type') in ('button', 'hat'):
                    mapping[f'CONTROLLER_BUTTON_{name}'] = int(item.get('id' if item.get('type') == 'button' else 'value'))
            if len(mapping) == len(NAMES):
                return mapping
    return None


def apply(settings_path):
    """Replace the mapping once. Buttons the user chooses with EmuDropKeyConfig afterwards stay."""
    with open(settings_path, 'r') as f:
        settings = json.load(f)
    if settings.get(DONE):
        return False
    mapping = read_mapping(connected_controller())
    if not mapping:
        return False
    settings['keyMapping'] = mapping
    settings[DONE] = True
    with open(settings_path + '.new', 'w') as f:
        json.dump(settings, f, indent=4)
    os.replace(settings_path + '.new', settings_path)
    return True
