"""
View class for rendering confirmation dialogs.
"""
from typing import Optional, Tuple, List
from utils.i18n import tr
from utils.logger import logger
from .base_view import BaseView

class ConfirmationDialog(BaseView):
    """View class for rendering confirmation dialogs"""

    def render(self, message: str, confirmation_selected: bool,
               button_texts: Tuple[str, str] = ("Yes", "No"),
               additional_info: Optional[List[Tuple[str, Tuple[int, int, int]]]] = None) -> None:
        """Render the confirmation dialog

        Args:
            message: Main message to display in the dialog
            confirmation_selected: Whether the first button is selected
            button_texts: Tuple of (confirm_text, dismiss_text)
            additional_info: List of tuples containing (text, color) for additional information lines
        """
        try:
            self.render_dialog(message, additional_info, list(button_texts), 0 if confirmation_selected else 1)
            self.render_footer([("A", tr("Select")), ("B", tr("Close"))])
        except Exception as e:
            logger.error(f"Error rendering confirmation dialog: {e}", exc_info=True)
