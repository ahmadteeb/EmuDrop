"""
Drawing primitives and shared layout (header, footer, grid, dialog) for all views.
"""
import ctypes
import math
import os
import time
from functools import lru_cache
from typing import Callable, List, Optional, Tuple

import sdl2
import sdl2.sdlttf
from PIL import Image, ImageDraw

from utils import i18n
from utils.i18n import tr
from utils.theme import Theme
from utils.config import Config

Hint = Tuple[str, str]  # (button label, action)


@lru_cache(maxsize=512)
def _font_name(text: str, language: str) -> str:
    """Pick a font that has every character of a text, starting with the language's own"""
    others = sorted(name for name in os.listdir(Config.FONTS_DIR) if name.endswith('.otf'))
    names = [name for name in others if name == f'{language}.otf'] + [Config.FONT_NAME]
    if text.isascii():
        return names[0]
    for name in names + others:
        font = BaseView._open_font(name, 12)
        if all(ord(char) <= 0xFFFF and sdl2.sdlttf.TTF_GlyphIsProvided(font, ord(char)) for char in text):
            return name
    return names[0]


class BaseView:
    """Base class for all views in the application"""

    HEADER_HEIGHT = 72
    FOOTER_HEIGHT = 56
    MARGIN = 32
    MARQUEE_SPEED = 60  # layout units per second
    MARQUEE_PAUSE = 1.2  # seconds at each end

    # Set while rendering when something on screen moves, so the app draws another frame
    animating = False

    # Shared by all views, released by reset()
    _fonts = {}
    _corner_masks = {}
    _marquees = {}

    def __init__(self, renderer):
        self.renderer = renderer
        self.texture_manager = None

    @classmethod
    def reset(cls) -> None:
        """Release shared fonts and textures. Call before destroying the renderer."""
        for font in cls._fonts.values():
            sdl2.sdlttf.TTF_CloseFont(font)
        for texture in cls._corner_masks.values():
            sdl2.SDL_DestroyTexture(texture)
        cls._fonts.clear()
        cls._corner_masks.clear()
        cls._marquees.clear()

    def set_texture_manager(self, texture_manager):
        """Set the texture manager instance"""
        self.texture_manager = texture_manager

    def get_texture(self, image_path: str) -> Optional[sdl2.SDL_Texture]:
        """Get a texture using the texture manager"""
        if self.texture_manager:
            return self.texture_manager.get_texture(image_path)
        return None

    # --- Shapes ---------------------------------------------------------

    def fill_rect(self, x: int, y: int, w: int, h: int, color: tuple) -> None:
        """Fill a rectangle. Colours without alpha are opaque."""
        sdl2.SDL_SetRenderDrawBlendMode(self.renderer, sdl2.SDL_BLENDMODE_BLEND)
        sdl2.SDL_SetRenderDrawColor(self.renderer, *(tuple(color) + (255,))[:4])
        sdl2.SDL_RenderFillRect(self.renderer, sdl2.SDL_Rect(int(x), int(y), int(w), int(h)))

    def _corner_mask(self, radius: int) -> sdl2.SDL_Texture:
        """White anti-aliased circle, tinted and quartered to draw rounded corners"""
        if radius not in self._corner_masks:
            size = radius * 2
            mask = Image.new('L', (size * 4, size * 4), 0)
            ImageDraw.Draw(mask).ellipse((0, 0, size * 4 - 1, size * 4 - 1), fill=255)
            mask = mask.resize((size, size), Image.LANCZOS)
            white = Image.new('L', (size, size), 255)
            pixels = Image.merge('RGBA', (white, white, white, mask)).tobytes()
            surface = sdl2.SDL_CreateRGBSurfaceWithFormatFrom(
                pixels, size, size, 32, size * 4, sdl2.SDL_PIXELFORMAT_RGBA32)
            texture = sdl2.SDL_CreateTextureFromSurface(self.renderer, surface)
            sdl2.SDL_FreeSurface(surface)
            sdl2.SDL_SetTextureBlendMode(texture, sdl2.SDL_BLENDMODE_BLEND)
            self._corner_masks[radius] = texture
        return self._corner_masks[radius]

    def fill_round_rect(self, x: int, y: int, w: int, h: int, radius: int, color: tuple) -> None:
        """Fill a rectangle with anti-aliased rounded corners"""
        x, y, w, h = int(x), int(y), int(w), int(h)
        r = min(int(radius), w // 2, h // 2)
        if r < 1:
            self.fill_rect(x, y, w, h, color)
            return
        mask = self._corner_mask(r)
        sdl2.SDL_SetTextureColorMod(mask, *color[:3])
        for src_x, dst_x in ((0, x), (r, x + w - r)):
            for src_y, dst_y in ((0, y), (r, y + h - r)):
                sdl2.SDL_RenderCopy(self.renderer, mask,
                                    sdl2.SDL_Rect(src_x, src_y, r, r),
                                    sdl2.SDL_Rect(dst_x, dst_y, r, r))
        self.fill_rect(x + r, y, w - 2 * r, h, color)
        self.fill_rect(x, y + r, r, h - 2 * r, color)
        self.fill_rect(x + w - r, y + r, r, h - 2 * r, color)

    def render_card(self, x: int, y: int, w: int, h: int, selected: bool = False) -> None:
        """Render a card. The focused one gets a bright ring as well as a lighter fill."""
        radius = Config.u(12)
        if selected:
            ring = max(2, Config.u(3))
            self.fill_round_rect(x - ring, y - ring, w + ring * 2, h + ring * 2, radius + ring, Theme.RING)
        self.fill_round_rect(x, y, w, h, radius, Theme.CARD_SELECTED if selected else Theme.CARD)

    def render_progress_bar(self, x: int, y: int, w: int, h: int, fraction: float,
                            color: tuple = Theme.RING) -> None:
        """Render a progress bar filled to fraction (0 to 1)"""
        self.fill_round_rect(x, y, w, h, h // 2, Theme.TRACK)
        filled = int(w * min(1.0, max(0.0, fraction)))
        if filled > 0:
            self.fill_round_rect(x, y, filled, h, h // 2, color)

    def render_image(self, image_path: str, x: int, y: int, w: int, h: int) -> bool:
        """Render an image centred in a box, keeping its aspect ratio"""
        texture = self.get_texture(image_path)
        if not texture:
            return False
        img_w, img_h = ctypes.c_int(), ctypes.c_int()
        sdl2.SDL_QueryTexture(texture, None, None, ctypes.byref(img_w), ctypes.byref(img_h))
        scale = min(w / img_w.value, h / img_h.value)
        out_w, out_h = int(img_w.value * scale), int(img_h.value * scale)
        sdl2.SDL_RenderCopy(self.renderer, texture, None, sdl2.SDL_Rect(
            int(x + (w - out_w) // 2), int(y + (h - out_h) // 2), out_w, out_h))
        return True

    # --- Text -----------------------------------------------------------

    def _font(self, size: str, text: str = ""):
        """Get one of Config.FONT_SIZES at the current scale, in a font that can show the text"""
        return self._open_font(_font_name(text, i18n.language), max(12, Config.u(Config.FONT_SIZES[size])))

    @classmethod
    def _open_font(cls, name: str, points: int):
        """Get a font from the fonts folder"""
        if (name, points) not in cls._fonts:
            font = sdl2.sdlttf.TTF_OpenFont(os.path.join(Config.FONTS_DIR, name).encode('utf-8'), points)
            if not font:
                raise RuntimeError(sdl2.sdlttf.TTF_GetError().decode('utf-8'))
            cls._fonts[name, points] = font
        return cls._fonts[name, points]

    def line_height(self, size: str = 'body') -> int:
        """Height of a line of text in pixels"""
        return sdl2.sdlttf.TTF_FontHeight(self._font(size))

    def text_width(self, text: str, size: str = 'body') -> int:
        """Width of a text in pixels"""
        w = ctypes.c_int()
        text = i18n.visual(text)
        sdl2.sdlttf.TTF_SizeUTF8(self._font(size, text), text.encode('utf-8'), ctypes.byref(w), None)
        return w.value

    def render_text(self, text: str, x: int, y: int, color: tuple = Theme.TEXT_PRIMARY,
                    size: str = 'body', align: str = 'left',
                    max_width: Optional[int] = None, marquee: bool = False) -> None:
        """Render a line of text.

        Args:
            align: Which side of the text x refers to: 'left', 'center' or 'right'
            max_width: Text wider than this is cut with an ellipsis
            marquee: Scroll text wider than max_width instead of cutting it
        """
        text = str(text).replace('\ufeff', '')
        width = self.text_width(text, size)
        offset = 0
        if max_width is not None and width > max_width:
            if marquee:
                offset = self._marquee_offset(text, width - max_width)
                if i18n.is_rtl(text):  # start at the right end
                    offset = width - max_width - offset
            else:
                text = self._ellipsize(text, max_width, size)
                width = self.text_width(text, size)
        if not text:
            return

        text = i18n.visual(text)
        surface = sdl2.sdlttf.TTF_RenderUTF8_Blended(
            self._font(size, text), text.encode('utf-8'), sdl2.SDL_Color(*color[:3]))
        if not surface:
            return
        texture = sdl2.SDL_CreateTextureFromSurface(self.renderer, surface)
        height = surface.contents.h
        width = surface.contents.w
        sdl2.SDL_FreeSurface(surface)

        visible = width if max_width is None else min(width, max_width)
        if align == 'center':
            x -= visible // 2
        elif align == 'right':
            x -= visible
        sdl2.SDL_RenderCopy(self.renderer, texture,
                            sdl2.SDL_Rect(offset, 0, visible, height),
                            sdl2.SDL_Rect(int(x), int(y), visible, height))
        sdl2.SDL_DestroyTexture(texture)

    def _ellipsize(self, text: str, max_width: int, size: str) -> str:
        """Longest prefix of text that fits max_width with an ellipsis"""
        low, high = 0, len(text)
        while low < high:
            middle = (low + high + 1) // 2
            if self.text_width(text[:middle].rstrip() + '…', size) <= max_width:
                low = middle
            else:
                high = middle - 1
        return text[:low].rstrip() + '…' if low else ''

    def _marquee_offset(self, text: str, overflow: int) -> int:
        """Current scroll position of a text, moving back and forth over overflow pixels"""
        BaseView.animating = True
        now = time.monotonic()
        started, last_seen = self._marquees.get(text, (now, now))
        if now - last_seen > 0.5:  # it was off screen or not focused: start over
            started = now
        for stale in [key for key, (_, seen) in self._marquees.items() if now - seen > 0.5]:
            del self._marquees[stale]
        self._marquees[text] = (started, now)

        travel = overflow / max(1, Config.u(self.MARQUEE_SPEED))
        phase = (now - started) % (2 * (travel + self.MARQUEE_PAUSE))
        if phase > travel + self.MARQUEE_PAUSE:  # on the way back
            position = 1 - (phase - travel - 2 * self.MARQUEE_PAUSE) / travel
        else:
            position = (phase - self.MARQUEE_PAUSE) / travel
        return int(overflow * min(1.0, max(0.0, position)))

    # --- Page furniture -------------------------------------------------

    def content_rect(self) -> Tuple[int, int, int, int]:
        """Area between the header and the footer, inside the margins"""
        margin, gap = Config.u(self.MARGIN), Config.u(20)
        top = Config.u(self.HEADER_HEIGHT) + gap
        bottom = Config.SCREEN_HEIGHT - Config.u(self.FOOTER_HEIGHT) - gap
        return margin, top, Config.SCREEN_WIDTH - 2 * margin, bottom - top

    def _render_pill(self, text: str, right: int, center_y: int, color: tuple) -> int:
        """Render a small label ending at right. Returns its left edge."""
        height = Config.u(36)
        width = self.text_width(text, 'small') + Config.u(28)
        self.fill_round_rect(right - width, center_y - height // 2, width, height, height // 2, color)
        self.render_text(text, right - width // 2, center_y - self.line_height('small') // 2,
                         size='small', align='center')
        return right - width

    def render_header(self, title: str, subtitle: str = "", page: int = 0,
                      total_pages: int = 0, downloads: int = 0) -> None:
        """Render the bar at the top: where you are, page position and running downloads"""
        height, margin = Config.u(self.HEADER_HEIGHT), Config.u(self.MARGIN)
        self.fill_rect(0, 0, Config.SCREEN_WIDTH, height, Theme.BAR)

        right = Config.SCREEN_WIDTH - margin
        if total_pages > 1:
            right = self._render_pill(f"{page + 1} / {total_pages}", right, height // 2, Theme.TRACK) - Config.u(12)
        if downloads:
            label = tr("1 download") if downloads == 1 else tr("{count} downloads", count=downloads)
            right = self._render_pill(label, right, height // 2, Theme.PRIMARY) - Config.u(12)

        available = right - margin
        subtitle_width = self.text_width(subtitle, 'small') + Config.u(16) if subtitle else 0
        title_width = min(self.text_width(title, 'title'), max(available - subtitle_width, available // 2))
        self.render_text(title, margin, (height - self.line_height('title')) // 2,
                         size='title', max_width=title_width)
        if subtitle:
            x = margin + title_width + Config.u(16)
            self.render_text(subtitle, x, height // 2 - self.line_height('small') // 2 + Config.u(4),
                             color=Theme.TEXT_SECONDARY, size='small', max_width=max(0, right - x))

    def render_footer(self, hints: List[Hint]) -> None:
        """Render the bar at the bottom listing what each button does here"""
        height, margin = Config.u(self.FOOTER_HEIGHT), Config.u(self.MARGIN)
        top = Config.SCREEN_HEIGHT - height
        self.fill_rect(0, top, Config.SCREEN_WIDTH, height, Theme.BAR)

        glyph, inner, text_h = Config.u(32), Config.u(8), self.line_height('small')
        widths = []
        for button, action in hints:
            button_w = glyph if len(button) == 1 else self.text_width(button, 'small') + Config.u(20)
            widths.append((button_w, button_w + inner + self.text_width(action, 'small')))
        available, spaces = Config.SCREEN_WIDTH - 2 * margin, max(1, len(hints) - 1)
        used = sum(total for _, total in widths)
        overflow = used + spaces * Config.u(8) - available
        if overflow > 0:  # shorten every action a little rather than run off the screen
            actions = used - sum(button_w + inner for button_w, _ in widths)
            widths = [(button_w, total - math.ceil(overflow * (total - button_w - inner) / actions))
                      for button_w, total in widths]
            used = sum(total for _, total in widths)
        gap = min(Config.u(28), (available - used) // spaces)

        x = margin
        for (button, action), (button_w, total) in zip(hints, widths):
            self.fill_round_rect(x, top + (height - glyph) // 2, button_w, glyph, glyph // 2, Theme.PRIMARY)
            text_y = top + (height - text_h) // 2
            self.render_text(button, x + button_w // 2, text_y, size='small', align='center')
            self.render_text(action, x + button_w + inner, text_y, color=Theme.TEXT_SECONDARY, size='small',
                             max_width=total - button_w - inner)
            x += total + gap

    def render_empty(self, message: str, detail: str = "") -> None:
        """Render a message in place of missing content, and what to do about it"""
        y = Config.SCREEN_HEIGHT // 2 - self.line_height()
        width = Config.SCREEN_WIDTH - 2 * Config.u(self.MARGIN)
        self.render_text(message, Config.SCREEN_WIDTH // 2, y, align='center', max_width=width)
        self.render_text(detail, Config.SCREEN_WIDTH // 2, y + self.line_height() + Config.u(8),
                         color=Theme.TEXT_SECONDARY, size='small', align='center', max_width=width)

    def render_grid(self, items: List, page: int, selected: int,
                    render_item: Callable[..., None]) -> None:
        """Render one page of cards. render_item(item, x, y, w, h, is_selected) fills each card."""
        left, top, width, height = self.content_rect()
        columns = Config.CARDS_PER_ROW
        rows = Config.CARDS_PER_PAGE // columns
        gap = Config.u(16)
        card_w = (width - gap * (columns - 1)) // columns
        card_h = (height - gap * (rows - 1)) // rows

        start = page * Config.CARDS_PER_PAGE
        for i, item in enumerate(items[start:start + Config.CARDS_PER_PAGE]):
            x = left + (i % columns) * (card_w + gap)
            y = top + (i // columns) * (card_h + gap)
            is_selected = start + i == selected
            self.render_card(x, y, card_w, card_h, is_selected)
            render_item(item, x, y, card_w, card_h, is_selected)

    def render_dialog(self, message: str, info: Optional[List[Tuple[str, tuple]]],
                      buttons: List[str], focused: int) -> None:
        """Render a modal dialog sized to its content"""
        info = info or []
        self.fill_rect(0, 0, Config.SCREEN_WIDTH, Config.SCREEN_HEIGHT, Theme.OVERLAY)

        padding, line_gap = Config.u(36), Config.u(12)
        button_h, button_gap = Config.u(56), Config.u(16)
        width = min(Config.u(680), Config.SCREEN_WIDTH - 2 * Config.u(self.MARGIN))
        height = (padding * 2 + self.line_height('title') + line_gap
                  + len(info) * (self.line_height() + line_gap) + line_gap + button_h)
        x, y = (Config.SCREEN_WIDTH - width) // 2, (Config.SCREEN_HEIGHT - height) // 2
        self.fill_round_rect(x, y, width, height, Config.u(16), Theme.CARD)

        center, text_w = Config.SCREEN_WIDTH // 2, width - 2 * padding
        line_y = y + padding
        self.render_text(message, center, line_y, size='title', align='center', max_width=text_w, marquee=True)
        line_y += self.line_height('title') + line_gap
        for text, color in info:
            self.render_text(text, center, line_y, color=color, align='center', max_width=text_w, marquee=True)
            line_y += self.line_height() + line_gap

        button_w = (text_w - button_gap * (len(buttons) - 1)) // len(buttons)
        button_y = y + height - padding - button_h
        for i, label in enumerate(buttons):
            button_x = x + padding + i * (button_w + button_gap)
            is_focused = i == focused
            if is_focused:
                ring = max(2, Config.u(3))
                self.fill_round_rect(button_x - ring, button_y - ring, button_w + ring * 2,
                                     button_h + ring * 2, Config.u(12) + ring, Theme.RING)
            self.fill_round_rect(button_x, button_y, button_w, button_h, Config.u(12),
                                 Theme.PRIMARY if is_focused else Theme.TRACK)
            self.render_text(label, button_x + button_w // 2,
                             button_y + (button_h - self.line_height()) // 2,
                             color=Theme.TEXT_PRIMARY if is_focused else Theme.TEXT_SECONDARY, align='center',
                             max_width=button_w - Config.u(16))

    def render_toast(self, text: str) -> None:
        """Render a short confirmation just above the footer"""
        padding, height = Config.u(24), Config.u(52)
        max_text = Config.SCREEN_WIDTH - 2 * Config.u(self.MARGIN) - 2 * padding
        width = min(self.text_width(text), max_text) + 2 * padding
        x = (Config.SCREEN_WIDTH - width) // 2
        y = Config.SCREEN_HEIGHT - Config.u(self.FOOTER_HEIGHT) - height - Config.u(12)
        self.fill_round_rect(x, y, width, height, height // 2, Theme.PRIMARY)
        self.render_text(text, Config.SCREEN_WIDTH // 2, y + (height - self.line_height()) // 2,
                         align='center', max_width=max_text)
