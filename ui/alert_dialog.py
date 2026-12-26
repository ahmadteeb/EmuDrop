"""
View class for rendering alert dialogs.
"""
from typing import Optional, List, Tuple
from utils.i18n import tr
from utils.logger import logger
from .base_view import BaseView

class AlertDialog(BaseView):
    """View class for rendering alert dialogs with a single OK button"""

    def render(self, message: str,
               additional_info: Optional[List[Tuple[str, Tuple[int, int, int]]]] = None) -> None:
        """Render the alert dialog"""
        try:
            self.render_dialog(message, additional_info, [tr("OK")], 0)
            self.render_footer([("A", tr("OK"))])
        except Exception as e:
            logger.error(f"Error rendering alert dialog: {e}", exc_info=True)
