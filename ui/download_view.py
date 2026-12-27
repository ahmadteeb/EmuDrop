"""
View class for rendering download status and progress indicators.
"""
from typing import Dict, Optional, Tuple
from utils.theme import Theme
from utils.config import Config
from utils.i18n import tr
from utils.logger import logger
from .base_view import BaseView

class DownloadView(BaseView):
    """View class for rendering download status and progress indicators"""

    def render(self, active_downloads: Dict[str, Dict], selected_download: Optional[str] = None,
               scroll_offset: int = 0) -> None:
        """Render the download status page

        Args:
            active_downloads: Dictionary of active downloads with game names as keys and download info as values
            selected_download: Name of the currently selected download, if any
            scroll_offset: Number of items to skip from the top when rendering
        """
        try:
            total = len(active_downloads)
            self.render_header(tr("Downloads"), tr("{count} in progress", count=total) if total else "")
            if not total:
                self.render_footer([("B", tr("Back"))])
                self.render_empty(tr("No active downloads"), tr("Pick a game and press A to download it"))
                return
            self.render_footer([("A", tr("Pause / Resume")), ("X", tr("Stop download")), ("B", tr("Back"))])

            left, top, width, height = self.content_rect()
            gap = Config.u(12)
            if total > Config.VISIBLE_DOWNLOADS:
                self._render_scroll_bar(total, scroll_offset, left + width - Config.u(8), top, height)
                width -= Config.u(24)
            row_h = min(Config.u(120), (height - gap * (Config.VISIBLE_DOWNLOADS - 1)) // Config.VISIBLE_DOWNLOADS)
            visible = list(active_downloads.items())[scroll_offset:scroll_offset + Config.VISIBLE_DOWNLOADS]
            for i, (name, info) in enumerate(visible):
                self._render_item(name, info['manager'].status, left, top + i * (row_h + gap),
                                  width, row_h, name == selected_download)
        except Exception as e:
            logger.error(f"Download status rendering error: {e}", exc_info=True)

    def _render_item(self, name: str, status: Dict, x: int, y: int, w: int, h: int, is_selected: bool) -> None:
        """Render a single download"""
        padding = Config.u(20)
        self.render_card(x, y, w, h, is_selected)
        label, color, detail = self._describe(status)

        text_y = y + Config.u(10)
        label_w = self.text_width(label)
        self.render_text(label, x + w - padding, text_y, color=color, align='right')
        self.render_text(name, x + padding, text_y, max_width=w - padding * 3 - label_w, marquee=is_selected)
        self.render_text(detail, x + padding, text_y + self.line_height() + Config.u(4),
                         color=Theme.TEXT_SECONDARY, size='small', max_width=w - padding * 2, marquee=is_selected)

        if status["state"] in ("downloading", "processing"):
            bar_h = max(4, Config.u(8))
            self.render_progress_bar(x + padding, y + h - bar_h - Config.u(12), w - padding * 2, bar_h,
                                     status["progress"] / 100, color)

    def _describe(self, status: Dict) -> Tuple[str, tuple, str]:
        """Get the state label, its colour and the detail line of a download"""
        state = status["state"]
        if state == "downloading":
            current, total = status["current_size"], status["total_size"]
            size = f"{self._format_size(current)} / {self._format_size(total)}" if total else self._format_size(current)
            label = f"{status['progress']:.0f}%" if total else tr("Downloading")
            if status["is_paused"]:
                return f"{tr('Paused')} {label}" if total else tr("Paused"), Theme.WARNING, size
            speed = status["download_speed"]
            detail = f"{size}   ·   {self._format_size(speed)}/s"
            if speed > 0 and total:
                detail += f"   ·   {tr('{time} left', time=self._format_time((total - current) / speed))}"
            return label, Theme.TEXT_ACCENT, detail
        if state == "queued":
            return (tr("Queued #{position}", position=status['queue_position']), Theme.TEXT_SECONDARY,
                    tr("Waiting for other downloads to finish"))
        if state == "processing":
            return tr("Processing"), Theme.SUCCESS, status["current_operation"] or tr("Preparing files")
        if state == "scraping":
            return tr("Finishing"), Theme.SUCCESS, tr("Getting the cover image")
        if state == "error":
            return tr("Failed"), Theme.ERROR, " ".join(tr(status["error_message"]).split())
        return state.capitalize(), Theme.TEXT_SECONDARY, ""

    def _format_size(self, size_bytes: float) -> str:
        """Format size in bytes to human readable format"""
        for unit in ['B', 'KB', 'MB', 'GB']:
            if size_bytes < 1024.0:
                return f"{size_bytes:.1f} {unit}"
            size_bytes /= 1024.0
        return f"{size_bytes:.1f} TB"

    def _format_time(self, seconds: float) -> str:
        """Format time in seconds to human readable format"""
        minutes, seconds = divmod(int(seconds), 60)
        hours, minutes = divmod(minutes, 60)
        if hours:
            return f"{hours}h {minutes}m"
        return f"{minutes}m {seconds}s" if minutes else f"{seconds}s"

    def _render_scroll_bar(self, total: int, scroll_offset: int, x: int, y: int, h: int) -> None:
        """Render a scroll bar for the download list"""
        w = Config.u(8)
        thumb_h = max(Config.u(40), h * Config.VISIBLE_DOWNLOADS // total)
        thumb_y = y + (h - thumb_h) * scroll_offset // (total - Config.VISIBLE_DOWNLOADS)
        self.fill_round_rect(x, y, w, h, w // 2, Theme.TRACK)
        self.fill_round_rect(x, thumb_y, w, thumb_h, w // 2, Theme.RING)
