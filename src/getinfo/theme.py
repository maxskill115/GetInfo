"""Bảng màu, stylesheet và bộ icon SVG cho giao diện GetInfo."""

from __future__ import annotations

from PySide6.QtCore import QByteArray, QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QLinearGradient, QPainter, QPen, QPixmap
from PySide6.QtSvg import QSvgRenderer

# ---------------------------------------------------------------------------
# Màu sắc
# ---------------------------------------------------------------------------
BG = "#0B1220"
SIDEBAR = "#0C1526"
CARD = "#111C2F"
CARD_HOVER = "#14233A"
BORDER = "#1E2E47"
BORDER_HOVER = "#2B6485"
TEXT = "#F1F5F9"
TEXT_SECONDARY = "#A9BACE"
TEXT_MUTED = "#7F95B0"
ACCENT = "#22D3EE"
ACCENT_BRIGHT = "#67E8F9"
ACCENT_DIM = "#0E7490"
BLUE = "#60A5FA"
VIOLET = "#A78BFA"
GREEN = "#34D399"
AMBER = "#FBBF24"
RED = "#F87171"
PINK = "#F472B6"

# (màu icon/chữ, màu nền)
TONES: dict[str, tuple[str, str]] = {
    "cyan": ("#22D3EE", "#0E2C3E"),
    "blue": ("#60A5FA", "#15294A"),
    "violet": ("#A78BFA", "#231F45"),
    "green": ("#34D399", "#0E2F2B"),
    "amber": ("#FBBF24", "#332B14"),
    "pink": ("#F472B6", "#351B33"),
    "red": ("#F87171", "#3A1C22"),
    "slate": ("#9FB3CB", "#1A273C"),
    "hero": ("#A5F3FC", "#143B58"),
}

# Màu cho Badge: (chữ, nền, viền)
BADGE_TONES: dict[str, tuple[str, str, str]] = {
    "accent": ("#A5F3FC", "#0E2F40", "#1C5368"),
    "green": ("#86EFAC", "#0F2E26", "#1D5A45"),
    "amber": ("#FDE68A", "#33280F", "#614B1C"),
    "violet": ("#DDD6FE", "#241F48", "#443A80"),
    "blue": ("#BFDBFE", "#14294A", "#2A4D80"),
    "red": ("#FECACA", "#3A1A1F", "#6B2B33"),
    "slate": ("#CBD5E1", "#1A283D", "#2E415C"),
    "pink": ("#FBCFE8", "#371C34", "#66305D"),
    "hero": ("#CFFAFE", "#12405F", "#2A6C8F"),
}


def usage_color(percent: float) -> str:
    """Màu thanh tiến trình theo mức sử dụng."""
    try:
        p = float(percent)
    except (TypeError, ValueError):
        p = 0.0
    if p >= 85:
        return RED
    if p >= 70:
        return AMBER
    if p >= 50:
        return BLUE
    return ACCENT


# ---------------------------------------------------------------------------
# Icon SVG (dạng nét, 24x24)
# ---------------------------------------------------------------------------
_ICON_BODIES: dict[str, str] = {
    "overview": (
        '<rect x="3" y="3" width="7.5" height="7.5" rx="1.8"/>'
        '<rect x="13.5" y="3" width="7.5" height="7.5" rx="1.8"/>'
        '<rect x="3" y="13.5" width="7.5" height="7.5" rx="1.8"/>'
        '<rect x="13.5" y="13.5" width="7.5" height="7.5" rx="1.8"/>'
    ),
    "cpu": (
        '<rect x="6.5" y="6.5" width="11" height="11" rx="2"/>'
        '<rect x="10" y="10" width="4" height="4" rx="0.8"/>'
        '<path d="M9 3v3.5M12 3v3.5M15 3v3.5M9 17.5V21M12 17.5V21M15 17.5V21M3 9h3.5M3 12h3.5M3 15h3.5M17.5 9H21M17.5 12H21M17.5 15H21"/>'
    ),
    "board": (
        '<rect x="3" y="3" width="18" height="18" rx="2.5"/>'
        '<rect x="6.5" y="6.5" width="6.5" height="6.5" rx="1"/>'
        '<path d="M16.5 7h1M16.5 10.5h1M16.5 14h1M7 16.5h10M7 19h6"/>'
        '<circle cx="18" cy="17" r="1.2"/>'
    ),
    "ram": (
        '<rect x="2.5" y="7" width="19" height="10" rx="2"/>'
        '<path d="M6 10v4M9 10v4M12 10v4M15 10v4M18 10v4M5 17v2.5M9 17v2.5M15 17v2.5M19 17v2.5"/>'
    ),
    "gpu": (
        '<rect x="2" y="6" width="20" height="12" rx="2"/>'
        '<circle cx="8" cy="12" r="2.7"/>'
        '<path d="M13.5 10h5.5M13.5 14h4M5 18v2.5M9 18v2.5"/>'
    ),
    "storage": (
        '<rect x="3" y="4" width="18" height="16" rx="2.5"/>'
        '<path d="M3 11.5h18"/>'
        '<circle cx="7" cy="16" r="1"/>'
        '<path d="M12 16h5.5M7 7.8h7"/>'
    ),
    "os": (
        '<rect x="3" y="4" width="18" height="13" rx="2"/>'
        '<path d="M8 21h8M12 17v4M3 9h18"/>'
    ),
    "refresh": (
        '<path d="M20.5 12a8.5 8.5 0 1 1-2.5-6"/>'
        '<path d="M20.5 3.5V9H15"/>'
    ),
    "copy": (
        '<rect x="8.5" y="8.5" width="12" height="12" rx="2"/>'
        '<path d="M16 8.5V6a2 2 0 0 0-2-2H5.5a2 2 0 0 0-2 2V14a2 2 0 0 0 2 2h2.5"/>'
    ),
    "file_text": (
        '<path d="M14 2.5H6.5a2 2 0 0 0-2 2v15a2 2 0 0 0 2 2h11a2 2 0 0 0 2-2V8z"/>'
        '<path d="M14 2.5V8h5.5M8 13h8M8 16.5h8M8 9.5h2.5"/>'
    ),
    "braces": (
        '<path d="M8.5 3H7a2 2 0 0 0-2 2v4a2 2 0 0 1-2 2 2 2 0 0 1 2 2v4a2 2 0 0 0 2 2h1.5"/>'
        '<path d="M15.5 3H17a2 2 0 0 1 2 2v4a2 2 0 0 0 2 2 2 2 0 0 0-2 2v4a2 2 0 0 1-2 2h-1.5"/>'
        '<path d="M13 8.5 11 15.5"/>'
    ),
    "arrow_right": '<path d="M4.5 12h15M13.5 6l6 6-6 6"/>',
    "check": '<path d="M20 6.5 9.5 17 4 11.5"/>',
    "alert": (
        '<path d="M12 9v4.5M12 17.2h.01"/>'
        '<path d="M10.3 3.9 1.9 18a2 2 0 0 0 1.7 3h16.8a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0z"/>'
    ),
    "info": '<circle cx="12" cy="12" r="9.5"/><path d="M12 16.5V11M12 7.7h.01"/>',
    "clock": '<circle cx="12" cy="12" r="9"/><path d="M12 7v5.3l3.5 2"/>',
    "layers": '<path d="m12 2.5 9 4.8-9 4.8-9-4.8 9-4.8zM3 12.2l9 4.8 9-4.8M3 16.9l9 4.8 9-4.8"/>',
    "zap": '<path d="M13 2 4.5 13.5H11L10 22l8.5-11.5H12z"/>',
    "shield": '<path d="M12 22s8-4 8-10V5.2L12 2.2 4 5.2V12c0 6 8 10 8 10z"/><path d="m9 12 2.2 2.2L15.2 10"/>',
    "desktop": '<rect x="2.5" y="3.5" width="19" height="13" rx="2"/><path d="M8 20.5h8M12 16.5v4"/>',
    "windows": (
        '<path d="M3.5 5.5 10.5 4.5v7H3.5zM12 4.2l8.5-1.2v8.5H12zM3.5 12.5h7v7l-7-1zM12 12.5h8.5V21L12 19.8z"/>'
    ),
    "download": '<path d="M12 3v12M7 10l5 5 5-5M4 20h16"/>',
    "image": (
        '<rect x="3" y="4" width="18" height="16" rx="2.5"/>'
        '<circle cx="8.5" cy="9.5" r="1.6"/>'
        '<path d="m4 17 5-5 4 4 3-3 4 4"/>'
    ),
    "folder": '<path d="M3 6.5a2 2 0 0 1 2-2h4.2l2 2.3H19a2 2 0 0 1 2 2v8.7a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/>',
    "dot": '<circle cx="12" cy="12" r="4" fill="currentColor" stroke="none"/>',
}

_SVG_WRAPPER = (
    '<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" '
    'fill="none" stroke="{color}" stroke-width="1.8" stroke-linecap="round" '
    'stroke-linejoin="round">{body}</svg>'
)


def icon_pixmap(name: str, color: str = TEXT_SECONDARY, size: int = 18, dpr: float = 2.0) -> QPixmap:
    """Render icon SVG thành QPixmap sắc nét (hỗ trợ HiDPI)."""
    body = _ICON_BODIES.get(name, _ICON_BODIES["info"])
    if 'fill="currentColor"' in body:
        body = body.replace("currentColor", color)
    svg = _SVG_WRAPPER.format(color=color, body=body)
    renderer = QSvgRenderer(QByteArray(svg.encode("utf-8")))
    px_size = max(1, int(round(size * dpr)))
    pixmap = QPixmap(px_size, px_size)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    renderer.render(painter, QRectF(0, 0, px_size, px_size))
    painter.end()
    pixmap.setDevicePixelRatio(dpr)
    return pixmap


def icon(name: str, color: str = TEXT_SECONDARY, size: int = 18) -> QIcon:
    return QIcon(icon_pixmap(name, color, size))


# ---------------------------------------------------------------------------
# Logo ứng dụng (vẽ bằng QPainter)
# ---------------------------------------------------------------------------
def paint_logo(painter: QPainter, size: float) -> None:
    """Vẽ logo GetInfo: ô vuông bo góc gradient + biểu tượng chip."""
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    s = size
    rect = QRectF(0, 0, s, s)
    grad = QLinearGradient(0, 0, s, s)
    grad.setColorAt(0.0, QColor("#22D3EE"))
    grad.setColorAt(0.55, QColor("#3B82F6"))
    grad.setColorAt(1.0, QColor("#6366F1"))
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(grad)
    painter.drawRoundedRect(rect, s * 0.26, s * 0.26)

    # Ánh sáng nhẹ ở góc trên
    glow = QLinearGradient(0, 0, 0, s * 0.6)
    glow.setColorAt(0.0, QColor(255, 255, 255, 46))
    glow.setColorAt(1.0, QColor(255, 255, 255, 0))
    painter.setBrush(glow)
    painter.drawRoundedRect(rect, s * 0.26, s * 0.26)

    ink = QColor("#06202B")
    cx, cy = s / 2.0, s / 2.0
    outer = s * 0.44
    inner = s * 0.20
    pen = QPen(ink)
    pen.setWidthF(max(1.6, s * 0.065))
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    painter.setPen(pen)
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.drawRoundedRect(QRectF(cx - outer / 2, cy - outer / 2, outer, outer), s * 0.07, s * 0.07)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(ink)
    painter.drawRoundedRect(QRectF(cx - inner / 2, cy - inner / 2, inner, inner), s * 0.045, s * 0.045)

    # Chân chip
    painter.setPen(pen)
    pin_end = s * 0.12
    for offset, count in ((0.0, 3),):
        for i in range(count):
            t = (-0.11 + i * 0.11) * s
            # trên / dưới
            painter.drawLine(int(cx + t), int(cy - outer / 2), int(cx + t), int(cy - outer / 2 - pin_end))
            painter.drawLine(int(cx + t), int(cy + outer / 2), int(cx + t), int(cy + outer / 2 + pin_end))
            # trái / phải
            painter.drawLine(int(cx - outer / 2), int(cy + t), int(cx - outer / 2 - pin_end), int(cy + t))
            painter.drawLine(int(cx + outer / 2), int(cy + t), int(cx + outer / 2 + pin_end), int(cy + t))


def make_app_icon(size: int = 256) -> QIcon:
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    paint_logo(painter, size)
    painter.end()
    return QIcon(pixmap)


# ---------------------------------------------------------------------------
# Stylesheet toàn cục
# ---------------------------------------------------------------------------
def build_stylesheet() -> str:
    return f"""
QWidget {{
    color: #E2E8F0;
    font-family: "Segoe UI";
    font-size: 10pt;
}}
QMainWindow, QWidget#root {{
    background-color: {BG};
}}
QWidget#mainArea, QStackedWidget {{
    background: transparent;
}}
QWidget#pageContent {{
    background: transparent;
}}
QWidget#sidebar {{
    background-color: {SIDEBAR};
    border-right: 1px solid #17263D;
}}
QLabel#brandName {{
    font-size: 18pt;
    font-weight: 700;
    color: #F8FAFC;
}}
QLabel#brandSub {{
    font-size: 8pt;
    font-weight: 600;
    color: #6F86A3;
}}
QLabel#navSection {{
    font-size: 8pt;
    font-weight: 700;
    color: #5E7592;
    padding-left: 12px;
}}
QPushButton#navButton {{
    text-align: left;
    padding-left: 14px;
    border: none;
    border-radius: 10px;
    background: transparent;
    color: #94A9C4;
    font-size: 10.5pt;
    font-weight: 500;
}}
QPushButton#navButton:hover {{
    background-color: #122138;
    color: #E7F1FC;
}}
QPushButton#navButton:checked {{
    background-color: #112A3C;
    color: #EAFBFF;
    font-weight: 600;
}}
QFrame#statusBox {{
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #13233B, stop:1 #0E1A2C);
    border: 1px solid #22385A;
    border-radius: 12px;
}}
QFrame#statusDivider {{
    background-color: #1E3250;
    border: none;
}}
QLabel#statusTitle {{
    font-size: 9.5pt;
    font-weight: 700;
    color: #F1F7FE;
}}
QLabel#statusKey {{
    font-size: 8pt;
    font-weight: 600;
    color: #6F86A3;
}}
QLabel#statusValue {{
    font-size: 8.5pt;
    font-weight: 600;
    color: #DCE8F5;
}}
QLabel#statusDetail {{
    font-size: 8.5pt;
    color: #8AA0BC;
}}
QPushButton#statusAction {{
    background-color: #0E3346;
    color: #A5F3FC;
    border: 1px solid #1F5C74;
    border-radius: 8px;
    font-size: 8.5pt;
    font-weight: 600;
    padding: 0 10px;
    text-align: left;
}}
QPushButton#statusAction:hover {{
    background-color: #124258;
    border-color: #2A7691;
    color: #CFFAFE;
}}
QPushButton#statusAction:pressed {{
    background-color: #0B2A3A;
}}
QLabel#brandVersion {{
    font-size: 8.5pt;
    color: #5E7592;
}}
QLabel#pageTitle {{
    font-size: 21pt;
    font-weight: 700;
    color: #F8FAFC;
}}
QLabel#pageSubtitle {{
    font-size: 10pt;
    color: #8EA3BE;
}}
QLabel#sectionTitle {{
    font-size: 13pt;
    font-weight: 600;
    color: #F1F5F9;
}}
QLabel#sectionHint {{
    font-size: 9.5pt;
    color: #7F95B0;
}}
QLabel#cardTitle {{
    font-size: 12pt;
    font-weight: 600;
    color: #F1F5F9;
}}
QLabel#cardSubtitle {{
    font-size: 9.5pt;
    color: #8EA3BE;
}}
QLabel#fieldLabel {{
    font-size: 8.5pt;
    font-weight: 600;
    color: #7F95B0;
}}
QLabel#fieldValue {{
    font-size: 10.5pt;
    font-weight: 500;
    color: #E8EFF8;
}}
QLabel#fieldValueMuted {{
    font-size: 10.5pt;
    font-weight: 500;
    color: #8EA3BE;
}}
QLabel#monoValue {{
    font-family: "Cascadia Mono", "Consolas", monospace;
    font-size: 10pt;
    color: #CFE0F2;
}}
QLabel#infoText {{
    font-size: 9.5pt;
    color: #B6D8E8;
}}
QLabel#warnText {{
    font-size: 9.5pt;
    color: #F5D58A;
}}
QLabel#emptyTitle {{
    font-size: 11pt;
    font-weight: 600;
    color: #B9C9DC;
}}
QLabel#emptyText {{
    font-size: 9.5pt;
    color: #7F95B0;
}}
QLabel#heroEyebrow {{
    font-size: 8.5pt;
    font-weight: 700;
    color: #7DD3FC;
}}
QLabel#heroTitle {{
    font-size: 23pt;
    font-weight: 700;
    color: #FFFFFF;
}}
QLabel#heroSubtitle {{
    font-size: 10.5pt;
    color: #C9E0F4;
}}
QLabel#heroMeta {{
    font-size: 9.5pt;
    color: #A9CAE7;
}}
QLabel#osHeroName {{
    font-size: 20pt;
    font-weight: 700;
    color: #FFFFFF;
}}
QLabel#bigValue {{
    font-size: 17pt;
    font-weight: 700;
    color: #F8FAFC;
}}
QLabel#bigValueAccent {{
    font-size: 17pt;
    font-weight: 700;
    color: #A5F3FC;
}}
QFrame#card {{
    background-color: {CARD};
    border: 1px solid {BORDER};
    border-radius: 16px;
}}
QFrame#summaryCard {{
    background-color: {CARD};
    border: 1px solid {BORDER};
    border-radius: 16px;
}}
QFrame#summaryCard:hover {{
    background-color: {CARD_HOVER};
    border-color: {BORDER_HOVER};
}}
QFrame#emptySlot {{
    background-color: #0E1829;
    border: 1px dashed #2B405E;
    border-radius: 16px;
}}
QFrame#stateCard {{
    background-color: #101B2D;
    border: 1px solid #22344D;
    border-radius: 20px;
}}
QLabel#stateText {{
    font-size: 10.5pt;
    color: #C3D3E6;
}}
QLabel#stateHint {{
    font-size: 9.5pt;
    color: #7F95B0;
}}
QFrame#heroCard {{
    background-color: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #0B3B5C, stop:0.5 #12325B, stop:1 #241F55);
    border: 1px solid #2A5A82;
    border-radius: 18px;
}}
QFrame#osHeroCard {{
    background-color: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #0D334F, stop:0.55 #14305A, stop:1 #2A2158);
    border: 1px solid #2A557C;
    border-radius: 18px;
}}
QFrame#infoBanner {{
    background-color: #0E2435;
    border: 1px solid #1C4158;
    border-radius: 12px;
}}
QFrame#warnBanner {{
    background-color: #29220F;
    border: 1px solid #5A481D;
    border-radius: 12px;
}}
QFrame#divider {{
    background-color: #1D2D45;
    border: none;
    min-height: 1px;
    max-height: 1px;
}}
QPushButton#primaryButton {{
    background-color: {ACCENT};
    color: #05242E;
    border: none;
    border-radius: 10px;
    padding: 0 15px;
    font-size: 10pt;
    font-weight: 700;
    min-height: 38px;
}}
QPushButton#primaryButton:hover {{
    background-color: {ACCENT_BRIGHT};
}}
QPushButton#primaryButton:pressed {{
    background-color: #06B6D4;
}}
QPushButton#primaryButton:disabled {{
    background-color: #164653;
    color: #78A9B5;
}}
QPushButton#copyButton {{
    background-color: #0E2C3D;
    color: #A5F3FC;
    border: 1px solid #1C5268;
    border-radius: 10px;
    padding: 0 14px;
    font-size: 10pt;
    font-weight: 600;
    min-height: 38px;
}}
QPushButton#copyButton:hover {{
    background-color: #133B50;
    border-color: #2A728E;
}}
QPushButton#copyButton:pressed {{
    background-color: #0B2432;
}}
QPushButton#copyButton:disabled {{
    color: #5F8798;
    border-color: #173747;
    background-color: #0C2130;
}}
QPushButton#secondaryButton {{
    background-color: #132137;
    color: #D9E5F4;
    border: 1px solid #263A56;
    border-radius: 10px;
    padding: 0 14px;
    font-size: 10pt;
    font-weight: 600;
    min-height: 38px;
}}
QPushButton#secondaryButton:hover {{
    background-color: #1A2C45;
    border-color: #385274;
}}
QPushButton#secondaryButton:pressed {{
    background-color: #0F1B2E;
}}
QPushButton#secondaryButton:disabled {{
    color: #607690;
    border-color: #1B2B42;
    background-color: #101A2B;
}}
QFrame#toast {{
    background-color: #0F2F3F;
    border: 1px solid #1E5D75;
    border-radius: 12px;
}}
QFrame#toast QLabel#toastText {{
    color: #D5F8FF;
    font-size: 10pt;
    font-weight: 600;
}}
QFrame#toastError {{
    background-color: #35191E;
    border: 1px solid #6B2B33;
    border-radius: 12px;
}}
QFrame#toastError QLabel#toastText {{
    color: #FECACA;
    font-size: 10pt;
    font-weight: 600;
}}
QPushButton#toastAction {{
    background-color: #0E3346;
    color: #A5F3FC;
    border: 1px solid #1F5C74;
    border-radius: 8px;
    padding: 0 10px;
    font-size: 9pt;
    font-weight: 700;
}}
QPushButton#toastAction:hover {{
    background-color: #12475F;
    border-color: #2B7C9B;
    color: #E0FBFF;
}}
QPushButton#toastAction:pressed {{
    background-color: #0A2A3A;
}}
QScrollArea {{
    background: transparent;
    border: none;
}}
QScrollArea > QWidget > QWidget {{
    background: transparent;
}}
QScrollBar:vertical {{
    background: transparent;
    width: 8px;
    margin: 0;
}}
QScrollBar::handle:vertical {{
    background: #243753;
    min-height: 40px;
    border-radius: 4px;
}}
QScrollBar::handle:vertical:hover {{
    background: #38557A;
}}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
    height: 0;
    background: transparent;
}}
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{
    background: transparent;
}}
QScrollBar:horizontal {{
    height: 0;
}}
QToolTip {{
    background-color: #16243A;
    color: #E2E8F0;
    border: 1px solid #2B4160;
    padding: 6px 8px;
    font-size: 9pt;
}}
QProgressBar {{
    background-color: #132137;
    border: 1px solid #263A56;
    border-radius: 4px;
    height: 6px;
    text-align: center;
    color: transparent;
}}
QProgressBar::chunk {{
    background-color: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #0E7490, stop:0.5 #22D3EE, stop:1 #67E8F9);
    border-radius: 3px;
}}
QMenu {{
    background-color: #132137;
    border: 1px solid #2B4160;
    border-radius: 8px;
    padding: 6px;
    color: #E2E8F0;
}}
QMenu::item {{
    padding: 7px 22px 7px 12px;
    border-radius: 6px;
}}
QMenu::item:selected {{
    background-color: #1B3550;
    color: #EAFBFF;
}}
QMenu::item:disabled {{
    color: #607690;
}}
QMenu::separator {{
    height: 1px;
    background: #243753;
    margin: 5px 8px;
}}
"""
