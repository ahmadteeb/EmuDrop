"""
View class for rendering the on-screen keyboard for search functionality.
"""
from typing import Tuple
import sdl2
from utils.theme import Theme
from utils.config import Config
from utils.i18n import tr
from utils.logger import logger
from .base_view import BaseView

class KeyboardView(BaseView):
    """View class for rendering the on-screen keyboard"""

    KEY_LABELS = {'Return': 'Done', '<': 'Delete'}

    def __init__(self, renderer):
        """Initialize the keyboard view with layout"""
        super().__init__(renderer)
        self.keyboard_layout = [
            ['1', '2', '3', '4', '5', '6', '7', '8', '9', '0', '@'],
            ['Q', 'W', 'E', 'R', 'T', 'Y', 'U', 'I', 'O', 'P', '#'],
            ['A', 'S', 'D', 'F', 'G', 'H', 'J', 'K', 'L', '"', '/'],
            ['Z', 'X', 'C', 'V', 'B', 'N', 'M', '-', '_', '?', '!'],
            ['Clear', 'Space', 'Return', '<']
        ]
        self.cursor_blink_rate = 530  # Blink rate in milliseconds

    def panel_height(self) -> int:
        """Height of the keyboard including its search box"""
        rows = len(self.keyboard_layout)
        return Config.u(20) * 3 + Config.u(48) + rows * Config.u(42) + (rows - 1) * Config.u(6)

    def top(self) -> int:
        """Where the keyboard starts; everything below is covered"""
        return Config.SCREEN_HEIGHT - Config.u(self.FOOTER_HEIGHT) - self.panel_height() - Config.u(12)

    def render(self, selected_key: int, search_text: str) -> None:
        """Render the keyboard over the bottom of the games list, leaving the first results visible"""
        try:
            margin, padding, gap = Config.u(self.MARGIN), Config.u(20), Config.u(6)
            key_h, box_h = Config.u(42), Config.u(48)
            panel_w = min(Config.u(900), Config.SCREEN_WIDTH - 2 * margin)
            panel_h = self.panel_height()
            x = (Config.SCREEN_WIDTH - panel_w) // 2
            y = self.top() + Config.u(12)

            self.fill_rect(0, self.top(), Config.SCREEN_WIDTH, Config.SCREEN_HEIGHT - self.top(), Theme.BG)
            self.fill_round_rect(x, y, panel_w, panel_h, Config.u(16), Theme.CARD)
            inner_x, inner_w = x + padding, panel_w - padding * 2
            self._render_search_box(search_text, inner_x, y + padding, inner_w, box_h)

            keys_y = y + padding * 2 + box_h
            index = 0
            for row_number, row in enumerate(self.keyboard_layout):
                key_w = (inner_w - gap * (len(row) - 1)) / len(row)
                key_y = keys_y + row_number * (key_h + gap)
                for i, key in enumerate(row):
                    is_selected = index == selected_key
                    key_x = int(inner_x + i * (key_w + gap))
                    self.fill_round_rect(key_x, key_y, int(key_w), key_h, Config.u(8),
                                         Theme.PRIMARY if is_selected else Theme.TRACK)
                    self.render_text(tr(self.KEY_LABELS.get(key, key)), key_x + int(key_w) // 2,
                                     key_y + (key_h - self.line_height()) // 2, align='center',
                                     max_width=int(key_w))
                    index += 1
            self.render_footer([("A", tr("Type")), ("Y", tr("Delete")), ("B", tr("Done"))])
        except Exception as e:
            logger.error(f"Error rendering keyboard: {e}", exc_info=True)

    def _render_search_box(self, search_text: str, x: int, y: int, w: int, h: int) -> None:
        """Render the typed text with a blinking cursor"""
        padding = Config.u(14)
        text_y = y + (h - self.line_height()) // 2
        self.fill_round_rect(x, y, w, h, Config.u(10), Theme.BG)

        # Keep the end of a long search visible
        while self.text_width(search_text) > w - padding * 2:
            search_text = search_text[1:]
        if search_text:
            self.render_text(search_text, x + padding, text_y)
        else:
            self.render_text(tr("Type to search games…"), x + padding * 2, text_y, color=Theme.TEXT_SECONDARY)

        BaseView.animating = True
        if (sdl2.SDL_GetTicks() // self.cursor_blink_rate) % 2 == 0:
            cursor_x = x + padding + self.text_width(search_text) + Config.u(2)
            self.fill_rect(cursor_x, text_y, max(2, Config.u(2)), self.line_height(), Theme.RING)

    def get_key_index(self, row_index: int, position: int) -> int:
        """Get the absolute key index from row and position."""
        total = 0
        for i in range(row_index):
            total += len(self.keyboard_layout[i])
        return total + position
        
    def get_keyboard_position(self, selected_key: int) -> Tuple[int, int]:
        """Get the row and position for a key index."""
        current_index = 0
        for row_index, row in enumerate(self.keyboard_layout):
            row_length = len(row)
            if current_index + row_length > selected_key:
                return row_index, selected_key - current_index
            current_index += row_length
        return len(self.keyboard_layout) - 1, len(self.keyboard_layout[-1]) - 1
