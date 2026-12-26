"""
Translations. Each assets/lang/<code>.json maps the English text to its translation;
anything missing there is shown in English.
"""
import json
import os
import re
from functools import lru_cache

import arabic_reshaper
from bidi import get_display

from utils.config import Config
from utils.logger import logger

LANG_DIR = os.path.join(Config.ASSETS_DIR, 'lang')
CHOICE_FILE = os.path.join(Config.ASSETS_DIR, 'language.txt')  # the user's choice, if it is not the system's

# Where each OS keeps its language
SYSTEM_SETTINGS = [
    ('/mnt/UDISK/system.json', r'"language"\s*:\s*"([^"]+)"'),  # TrimUI, "en.lang"
    ('/userdata/system/knulli.conf', r'(?m)^system\.language=(\S+)'),
    ('/userdata/system/batocera.conf', r'(?m)^system\.language=(\S+)'),
    ('/storage/.config/system/configs/system.cfg', r'(?m)^system\.language=(\S+)'),  # ROCKNIX
]
# Codes that are not the name of one of our files, most of them TrimUI's own
ALIASES = {
    'br': 'pt_BR', 'jp': 'ja', 'kr': 'ko', 'ua': 'uk', 'vn': 'vi', 'cz': 'cs', 'gr': 'el', 'se': 'sv',
    'cn': 'zh_CN', 'chs': 'zh_CN', 'zh': 'zh_CN', 'zh_sg': 'zh_CN', 'zh_hans': 'zh_CN',
    'cht': 'zh_TW', 'tw': 'zh_TW', 'zh_hk': 'zh_TW', 'zh_mo': 'zh_TW', 'zh_hant': 'zh_TW',
}

language = 'en'
_translations = {}


def languages() -> dict:
    """Code -> own name of every language there is a file for, sorted by name"""
    names = {}
    for file_name in os.listdir(LANG_DIR):
        code, extension = os.path.splitext(file_name)
        if extension == '.json':
            names[code] = _read(code).get('LANGUAGE_NAME', code)
    return dict(sorted(names.items(), key=lambda item: item[1].lower()))


def _read(code: str) -> dict:
    try:
        with open(os.path.join(LANG_DIR, f'{code}.json'), 'r', encoding='utf-8') as f:
            return json.load(f)
    except (OSError, ValueError) as e:
        logger.error(f"Ignoring language {code}: {e}")
        return {}


def match(code: str):
    """Find our language for a code such as 'pt_BR.UTF-8', 'fr-CA' or 'jp.lang', or return None"""
    known = {os.path.splitext(name)[0].lower(): os.path.splitext(name)[0] for name in os.listdir(LANG_DIR)}
    full = re.split(r'[.@:]', code.strip())[0].replace('-', '_').lower()
    for candidate in (full, full.rsplit('_', 1)[0], full.split('_')[0]):
        found = known.get(candidate) or ALIASES.get(candidate)
        if found:
            return found
    return None


def system_language() -> str:
    """The language the device is set to, or English if it is unknown or not translated"""
    for path, pattern in SYSTEM_SETTINGS:
        try:
            with open(path, 'r', encoding='utf-8', errors='replace') as f:
                setting = re.search(pattern, f.read())
        except OSError:
            continue
        if setting:
            return match(setting.group(1)) or 'en'
    for variable in ('LANGUAGE', 'LC_ALL', 'LC_MESSAGES', 'LANG'):
        if os.environ.get(variable):
            return match(os.environ[variable]) or 'en'
    return 'en'


def chosen_language() -> str:
    """The language picked in the app, or '' to follow the system"""
    try:
        with open(CHOICE_FILE, 'r', encoding='utf-8') as f:
            return match(f.read()) or ''
    except OSError:
        return ''


def choose(code: str) -> None:
    """Remember a language, or '' to follow the system, and switch to it"""
    try:
        with open(CHOICE_FILE, 'w', encoding='utf-8') as f:
            f.write(code)
    except OSError as e:
        logger.error(f"Can't save the language: {e}")
    use(code or system_language())


def use(code: str) -> None:
    """Switch the app to a language"""
    global language, _translations
    language, _translations = code, _read(code)


def tr(text: str, **values) -> str:
    """Translate an English text and fill in its {placeholders}"""
    text = _translations.get(text, text)
    if language == 'ar' and values:  # keep sizes and names, and the phrase itself, in one piece
        text = f'\u2068{text}\u2069'
        values = {name: f'\u2068{value}\u2069' for name, value in values.items()}
    return text.format(**values) if values else text


def is_rtl(text: str) -> bool:
    """Whether a text contains Arabic letters"""
    return any('\u0600' <= char <= '\u06ff' for char in text)


@lru_cache(maxsize=512)
def visual(text: str) -> str:
    """Join Arabic letters and put them in drawing order, which SDL_ttf can't be relied on to do"""
    if not is_rtl(text):
        return re.sub('[\u2068\u2069]', '', text)
    return re.sub('[\u2068\u2069]', '', get_display(arabic_reshaper.reshape(text)))
