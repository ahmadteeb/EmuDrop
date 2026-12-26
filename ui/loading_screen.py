"""
View class for the loading screen.
"""
import sdl2
from ui.base_view import BaseView
from utils.config import Config
from utils.logger import logger
from utils.theme import Theme

class LoadingScreen(BaseView):
    """Shows the app name, a progress bar and what is being loaded"""

    def render(self, progress: float, status_text: str = "Loading…") -> None:
        """Render the loading screen and present it immediately"""
        try:
            self.fill_rect(0, 0, Config.SCREEN_WIDTH, Config.SCREEN_HEIGHT, Theme.BG)
            center_x, center_y = Config.SCREEN_WIDTH // 2, Config.SCREEN_HEIGHT // 2
            bar_w, bar_h = Config.u(420), max(4, Config.u(8))
            self.render_text(Config.APP_NAME, center_x, center_y - self.line_height('title') - Config.u(24),
                             size='title', align='center')
            self.render_progress_bar(center_x - bar_w // 2, center_y, bar_w, bar_h, progress)
            self.render_text(status_text, center_x, center_y + Config.u(28),
                             color=Theme.TEXT_SECONDARY, size='small', align='center')
            sdl2.SDL_RenderPresent(self.renderer)
        except Exception as e:
            logger.error(f"Loading screen rendering error: {e}")
