"""Tema gelap modern (QSS)."""
from PySide6.QtGui import QColor, QFont, QPalette

ACCENT = "#7c5cff"
ACCENT2 = "#22d3ee"

QSS = f"""
* {{ font-family: 'Segoe UI', 'Inter', 'Noto Sans', sans-serif; font-size: 13px; color: #e8eaf1; }}
QMainWindow, QDialog, QWidget#root {{ background: #0c0e13; }}
QWidget {{ background: transparent; }}
QToolBar {{ background: #11141b; border: 0; border-bottom: 1px solid #232838; padding: 6px 8px; spacing: 6px; }}
QToolBar QToolButton {{ background: #1a1e2b; border: 1px solid #272d3f; border-radius: 9px; padding: 7px 12px; }}
QToolBar QToolButton:hover {{ border-color: {ACCENT}; background: #20263a; }}
QToolBar QToolButton:pressed {{ background: #272d45; }}
QLineEdit, QComboBox {{ background: #141824; border: 1px solid #272d3f; border-radius: 9px; padding: 7px 11px; selection-background-color: {ACCENT}; }}
QLineEdit:focus {{ border-color: {ACCENT}; }}
QPushButton {{ background: #1a1e2b; border: 1px solid #272d3f; border-radius: 9px; padding: 8px 16px; }}
QPushButton:hover {{ border-color: {ACCENT}; }}
QPushButton:disabled {{ color: #5d6479; }}
QPushButton#primary {{ background: qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 {ACCENT}, stop:1 {ACCENT2}); border: 0; color: white; font-weight: 600; padding: 10px 22px; }}
QPushButton#primary:hover {{ background: qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 #8d70ff, stop:1 #4fe0f5); }}
QTreeWidget, QListWidget {{ background: #10131b; border: 1px solid #1f2433; border-radius: 12px; outline: 0; padding: 4px; alternate-background-color: #12161f; }}
QTreeWidget::item, QListWidget::item {{ padding: 5px 4px; border-radius: 7px; }}
QTreeWidget::item:hover, QListWidget::item:hover {{ background: #1a1f2e; }}
QTreeWidget::item:selected, QListWidget::item:selected {{ background: #2a2550; color: white; }}
QHeaderView::section {{ background: #10131b; color: #8a91a6; border: 0; border-bottom: 1px solid #1f2433; padding: 6px 8px; }}
QSplitter::handle {{ background: #0c0e13; }}
QSplitter::handle:horizontal {{ width: 6px; }}
QSplitter::handle:vertical {{ height: 6px; }}
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
QScrollBar::handle:vertical {{ background: #2a3047; border-radius: 4px; min-height: 30px; }}
QScrollBar::handle:vertical:hover {{ background: #3a4263; }}
QScrollBar:horizontal {{ background: transparent; height: 10px; margin: 2px; }}
QScrollBar::handle:horizontal {{ background: #2a3047; border-radius: 4px; min-width: 30px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ width: 0; height: 0; }}
QProgressBar {{ background: #1a1f2e; border: 0; border-radius: 4px; }}
QProgressBar::chunk {{ border-radius: 4px; background: qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 {ACCENT}, stop:1 {ACCENT2}); }}
QStatusBar {{ background: #0f1219; border-top: 1px solid #1c2130; color: #8a91a6; }}
QMenu {{ background: #161a26; border: 1px solid #2a3047; border-radius: 10px; padding: 6px; }}
QMenu::item {{ padding: 7px 22px; border-radius: 6px; }}
QMenu::item:selected {{ background: #2a2550; }}
QMenu::separator {{ height: 1px; background: #2a3047; margin: 5px 8px; }}
QCheckBox {{ spacing: 7px; }}
QCheckBox::indicator {{ width: 16px; height: 16px; border-radius: 5px; border: 1px solid #3a4263; background: #141824; }}
QCheckBox::indicator:checked {{ background: {ACCENT}; border-color: {ACCENT}; }}
QToolTip {{ background: #161a26; border: 1px solid #2a3047; color: #e8eaf1; padding: 5px; }}
QLabel#title {{ font-size: 30px; font-weight: 700; }}
QLabel#sub {{ color: #8a91a6; font-size: 14px; }}
QLabel#crumbs {{ color: #8a91a6; padding: 4px 6px; }}
QLabel#crumbs a {{ color: {ACCENT2}; text-decoration: none; }}
QLabel#section {{ color: #8a91a6; font-size: 11px; font-weight: 600; padding: 2px 6px; }}
QLabel#hud {{ background: rgba(12,14,19,175); border: 1px solid #272d3f; border-radius: 9px; padding: 7px 11px; }}
QLabel#hint {{ background: rgba(12,14,19,175); border: 1px solid #272d3f; border-radius: 12px; padding: 6px 14px; color: #8a91a6; }}
QLabel#viewmsg {{ color: #8a91a6; font-size: 15px; background: transparent; }}
QFrame#card {{ background: #11141b; border: 1px solid #232838; border-radius: 18px; }}
"""


def apply_theme(app):
    app.setStyle("Fusion")
    pal = QPalette()
    pal.setColor(QPalette.Window, QColor("#0c0e13"))
    pal.setColor(QPalette.WindowText, QColor("#e8eaf1"))
    pal.setColor(QPalette.Base, QColor("#10131b"))
    pal.setColor(QPalette.Text, QColor("#e8eaf1"))
    pal.setColor(QPalette.Button, QColor("#1a1e2b"))
    pal.setColor(QPalette.ButtonText, QColor("#e8eaf1"))
    pal.setColor(QPalette.Highlight, QColor(ACCENT))
    pal.setColor(QPalette.HighlightedText, QColor("white"))
    app.setPalette(pal)
    f = QFont("Segoe UI", 10)
    app.setFont(f)
    app.setStyleSheet(QSS)
