"""
Rebuild the small Chinese, Japanese and Korean fonts in assets/fonts. They only hold the characters the
translations use, so run this after changing one of those translations.

Needs fonttools and NotoSansCJK-Regular.ttc: python build_cjk_fonts.py /path/to/NotoSansCJK-Regular.ttc
"""
import os
import sys

from fontTools.subset import Options, Subsetter
from fontTools.ttLib import TTFont

ASSETS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'assets')
FACES = {'ja': 0, 'ko': 1, 'zh_CN': 2, 'zh_TW': 3}  # position in the .ttc
# Latin, Greek, Cyrillic, punctuation, currency, symbols, kana and full-width forms
COMMON = [*range(0x20, 0x250), *range(0x370, 0x460), *range(0x2010, 0x2040), 0x20AC, 0x2122, 0x2212,
          *range(0x3000, 0x3100), *range(0xFF00, 0xFFF0)]

for code, face in FACES.items():
    font = TTFont(sys.argv[1], fontNumber=face)
    with open(os.path.join(ASSETS, 'lang', f'{code}.json'), encoding='utf-8') as f:
        characters = {ord(char) for char in f.read()}
    options = Options()
    options.layout_features = []
    options.hinting = False
    subsetter = Subsetter(options)
    subsetter.populate(unicodes=characters.union(COMMON))
    subsetter.subset(font)
    # Same line height as Arial, so layouts do not depend on the language
    font['hhea'].ascent = font['OS/2'].sTypoAscender = font['OS/2'].usWinAscent = 905
    font['hhea'].descent = font['OS/2'].sTypoDescender = -212
    font['OS/2'].usWinDescent = 212
    font['hhea'].lineGap = font['OS/2'].sTypoLineGap = 0
    font.save(os.path.join(ASSETS, 'fonts', f'{code}.otf'))
