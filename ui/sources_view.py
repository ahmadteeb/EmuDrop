"""
View class for rendering game sources.
"""
import math
from typing import List, Dict
from utils.theme import Theme
from utils.config import Config
from utils.i18n import tr
from utils.logger import logger
from .base_view import BaseView

class SourcesView(BaseView):
    """View class for choosing which source to list games from, or the language"""

    def render(self, current_page: int, selected_source: int, sources: List[Dict],
               active_source, platform_name: str = "", title: str = "Sources") -> None:
        """Render sources as a grid, marking the one in use"""
        try:
            self.render_header(tr(title), platform_name, current_page,
                               math.ceil(len(sources) / Config.CARDS_PER_PAGE))
            self.render_footer([("A", tr("Select")), ("B", tr("Back")), ("L/R", tr("Page"))])
            if not sources:
                self.render_empty(tr("No sources available"))
                return

            def render_source(source, x, y, w, h, is_selected):
                name_y = y + (h - self.line_height()) // 2
                self.render_text(source['source_name'], x + w // 2, name_y,
                                 color=Theme.TEXT_PRIMARY if is_selected else Theme.TEXT_SECONDARY,
                                 align='center', max_width=w - Config.u(32))
                if source['id'] == active_source:
                    self.render_text(tr("In use"), x + w // 2, name_y + self.line_height() + Config.u(4),
                                     color=Theme.SUCCESS, size='small', align='center')

            self.render_grid(sources, current_page, selected_source, render_source)
        except Exception as e:
            logger.error(f"Error rendering sources: {e}", exc_info=True)
