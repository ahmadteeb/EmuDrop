"""
Games view class that handles rendering the games list for a platform.
"""
import math
from typing import Dict
from utils.theme import Theme
from utils.config import Config
from utils.i18n import tr
from utils.logger import logger
from .base_view import BaseView

class GamesView(BaseView):
    """View class for displaying games in a platform"""

    def render(self, current_page: int, total_games: int, selected_game: int,
               show_image: bool = False, search_text: str = "", games: list = None,
               active_downloads_count: int = 0, platform_name: str = "",
               keyboard_top: int = None) -> None:
        """Render the games list next to details of the selected game

        Args:
            show_image: Whether the cover may load yet; it waits until scrolling stops
            search_text: Text the list is filtered by
            games: Games on the current page
            platform_name: Platform being browsed, used as the page title
            keyboard_top: Where the on-screen keyboard starts, if it is open
        """
        try:
            title = f"“{search_text}”" if search_text else platform_name
            count = tr("1 game") if total_games == 1 else tr("{count} games", count=f"{total_games:,}")
            subtitle = tr("{games} in {platform}", games=count, platform=platform_name) if search_text else count
            self.render_header(title, subtitle, current_page,
                               math.ceil(total_games / Config.GAMES_PER_PAGE), active_downloads_count)
            self.render_footer([("A", tr("Download")), ("B", tr("Back")), ("Y", tr("Search")), ("X", tr("Downloads")),
                                ("SELECT", tr("Sources")), ("L/R", tr("Page"))])
            if not games:
                self.render_empty(tr("No games found"),
                                  tr("Press Y to change the search or SELECT to change the source"))
                return

            left, top, width, height = self.content_rect()
            gap = Config.u(24)
            panel_w = min(Config.u(420), int(width * 0.38))
            self._render_list(games, selected_game, left, top, width - panel_w - gap, height)
            if keyboard_top is not None:
                height = keyboard_top - top
            if 0 <= selected_game < len(games):
                self._render_details(games[selected_game], show_image,
                                     left + width - panel_w, top, panel_w, height,
                                     cover_only=keyboard_top is not None)
        except Exception as e:
            logger.error(f"Error rendering games: {e}", exc_info=True)

    def _render_list(self, games: list, selected: int, x: int, y: int, w: int, h: int) -> None:
        """Render one row per game"""
        gap, padding = Config.u(6), Config.u(16)
        row_h = min(Config.u(64), (h - gap * (Config.GAMES_PER_PAGE - 1)) // Config.GAMES_PER_PAGE)
        for i, game in enumerate(games):
            row_y = y + i * (row_h + gap)
            is_selected = i == selected
            self.render_card(x, row_y, w, row_h, is_selected)
            self.render_text(game['name'], x + padding, row_y + (row_h - self.line_height()) // 2,
                             color=Theme.TEXT_PRIMARY if is_selected else Theme.TEXT_SECONDARY,
                             max_width=w - padding * 2, marquee=is_selected)

    def _render_details(self, game: Dict, show_image: bool, x: int, y: int, w: int, h: int,
                        cover_only: bool = False) -> None:
        """Render the cover, platform and source of the selected game"""
        padding, line = Config.u(20), self.line_height('small') + Config.u(6)
        self.render_card(x, y, w, h)
        cover_h = h - padding * 2 if cover_only else h - padding * 3 - line * 2
        if not (show_image and self.render_image(game['image_url'], x + padding, y + padding,
                                                 w - padding * 2, cover_h)):
            self.render_text(tr("Loading cover…"), x + w // 2, y + padding + (cover_h - line) // 2,
                             color=Theme.TEXT_SECONDARY, size='small', align='center')

        if cover_only:
            return
        text_y = y + h - padding - line * 2
        for label, value in ((tr("Platform"), game['platform_name']), (tr("Source"), game['source_name'])):
            self.render_text(label, x + padding, text_y, color=Theme.TEXT_SECONDARY, size='small')
            self.render_text(value, x + w - padding, text_y, size='small', align='right',
                             max_width=w - padding * 3 - self.text_width(label, 'small'))
            text_y += line
