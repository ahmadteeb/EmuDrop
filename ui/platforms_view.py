"""
View class for rendering game platforms.
"""
import math
import os
from typing import List, Dict
from utils.theme import Theme
from utils.config import Config
from utils.i18n import tr
from utils.logger import logger
from .base_view import BaseView

class platformsView(BaseView):
    """View class for rendering game platforms"""

    def render(self, current_page: int, selected_platform: int, platforms: List[Dict],
               active_downloads_count: int = 0, library_name: str = "", other_library: str = "") -> None:
        """Render platforms as a grid of console logos

        Args:
            library_name: Name of the library being browsed, when there is more than one
            other_library: Name of the library START switches to, if any
        """
        try:
            self.render_header(tr("Platforms"), library_name, current_page,
                               math.ceil(len(platforms) / Config.CARDS_PER_PAGE), active_downloads_count)
            hints = [("A", tr("Open")), ("B", tr("Exit")), ("X", tr("Downloads")), ("L/R", tr("Page")),
                     ("SELECT", tr("Language"))]
            if other_library:
                hints.append(("START", other_library))
            self.render_footer(hints)

            if not platforms:
                self.render_empty(tr("No platforms available"),
                                  tr("Connect to Wi-Fi and restart EmuDrop to download the catalog"))
                return
            self.render_grid(platforms, current_page, selected_platform, self._render_platform)
        except Exception as e:
            logger.error(f"Error rendering platforms: {e}", exc_info=True)

    def _render_platform(self, platform: Dict, x: int, y: int, w: int, h: int, is_selected: bool) -> None:
        """Render the logo and name inside a card"""
        padding, name_h = Config.u(16), self.line_height()
        self.render_image(os.path.join(Config.IMAGES_CONSOLES_DIR, platform['image']),
                          x + padding, y + padding, w - padding * 2, h - name_h - padding * 2 - Config.u(8))
        self.render_text(platform['name'], x + w // 2, y + h - name_h - Config.u(12),
                         color=Theme.TEXT_PRIMARY if is_selected else Theme.TEXT_SECONDARY,
                         align='center', max_width=w - padding * 2)
