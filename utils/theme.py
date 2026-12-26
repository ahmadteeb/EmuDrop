class Theme:
    """Colour tokens shared by every view.

    Text tokens keep at least a 4.5:1 contrast ratio on BG, BAR and CARD.
    """

    # Surfaces
    BG = (15, 15, 35)
    BAR = (22, 21, 46)
    CARD = (30, 28, 53)
    CARD_SELECTED = (56, 44, 104)
    TRACK = (48, 46, 76)
    OVERLAY = (5, 5, 15, 190)

    # Accents
    PRIMARY = (124, 58, 237)
    RING = (167, 139, 250)

    # Text
    TEXT_PRIMARY = (241, 245, 249)
    TEXT_SECONDARY = (160, 174, 196)
    TEXT_ACCENT = (190, 170, 255)

    # Status
    SUCCESS = (74, 222, 128)
    ERROR = (252, 129, 129)
    WARNING = (251, 191, 36)
    INFO = TEXT_ACCENT
