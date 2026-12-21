"""Shared desktop and rich-text tokens; importing this file does not load Qt."""

from string import Template
from types import MappingProxyType
from pathlib import Path

# PCL-inspired adaptation, not official PCL parameters. December 2026.
TOKENS = MappingProxyType({
    "page": "#F4F6FA", "surface": "#FFFFFF", "surface_soft": "#F4F6FA",
    "subtle": "#EDF2FA", "hover": "#E8F0FF", "border": "#DCE3EE",
    "input_border": "#8491A5", "selection": "#E8F0FF", "pressed": "#D9E5FB",
    "text": "#26334D", "secondary": "#59677D", "disabled": "#66748A",
    "focus": "#3567CE", "action": "#3567CE", "action_hover": "#2C58B4",
    "mint": "#E5F4EB", "mint_ink": "#237A49", "peach": "#FFF3D9",
    "peach_ink": "#875B0A", "error": "#B83737", "error_soft": "#FCEBEC",
    "radius_control": 8, "radius_card": 14, "radius_panel": 14,
    "space_small": 8, "space_medium": 16, "space_card": 20, "space_page": 24,
})


def application_stylesheet():
    return Template("""
QMainWindow, QWidget#appShell { background: $page; }
QWidget { color: $text; font-family: "Segoe UI", "Microsoft YaHei UI"; font-size: 14px; }
QLabel { background: transparent; border: none; }
QFrame#appHeader { background: $action; border: none; }
QLabel#appTitle { color: white; font-size: 20px; font-weight: 600; }
QLabel#appHeaderNote { color: white; font-size: 12px; }
QFrame#appSidebar { background: $surface; border: none; border-right: 1px solid $border; }
QFrame#workspaceSurface { background: $page; border: none; }
QWidget#generationPanel, QWidget#informationPanel, QWidget#maskAnalysisPanel, QTabWidget::pane,
QScrollArea, QWidget#qt_scrollarea_viewport { background: $surface_soft; border: none; }
QLabel#brandMark { color: white; background: $action; border-radius: 12px; font-size: 22px; font-weight: 600; }
QLabel#brandTitle { color: $text; font-size: 13px; font-weight: 600; }
QLabel#brandSubtitle, QLabel#navigationCaption, QLabel#sidebarFootnote { color: $secondary; font-size: 12px; }
QLabel#sidebarBadge { color: $secondary; background: $hover; border-radius: 10px; padding: 7px; font-size: 12px; }
QToolButton[nav="true"] { background: transparent; border: 1px solid transparent; border-radius: 10px; text-align: left; padding: 0 10px; font-weight: 400; }
QToolButton[nav="true"]:hover { background: $hover; }
QToolButton[nav="true"]:checked { color: $action; background: $selection; font-weight: 600; }
QToolButton[nav="true"]:focus { border: 2px solid $focus; }
QLabel#pageTitle { font-size: 24px; font-weight: 600; color: $text; }
QLabel#sectionTitle { font-size: 16px; font-weight: 600; }
QLabel#subtitle, QLabel#privacyNote, QLabel#fieldHint { color: $secondary; }
QLabel#privacyNote, QLabel#resultDetails, QLabel#exportStatus { font-size: 12px; }
QLabel#modeBadge { color: $action; background: $selection; border-radius: 10px; padding: 7px 10px; font-size: 12px; }
QLabel#stateLabel { font-weight: 600; }
QLabel#placeholder { color: $secondary; background: $surface_soft; border-radius: 16px; }
QFrame#statCard { background: $surface; border: 1px solid $border; border-radius: ${radius_card}px; }
QLabel#statValue { font-size: 24px; font-weight: 600; color: $text; }
QLabel#statCaption, QLabel#chartCaption { color: $secondary; font-size: 11px; }
QWidget#statsPanel { background: $surface_soft; }
QTableWidget#recentGenerations { background: $surface; border: none; gridline-color: $subtle; font-size: 12px; }
QTableWidget#recentGenerations::item { padding: 2px 6px; }
QTableWidget#recentGenerations QHeaderView::section { background: $subtle; color: $secondary; border: none; padding: 6px 8px; font-size: 11px; font-weight: 600; }
QPushButton#refreshStatsButton { background: $subtle; color: $text; font-weight: 600; }
QPushButton#refreshStatsButton:hover { background: $hover; }
QPushButton#refreshStatsButton:focus { border: 2px solid $focus; }
QFrame#inputCard, QFrame#resultCard { background: $surface; border: 1px solid $border; border-radius: ${radius_card}px; }
QWidget#readPanel { background: $surface_soft; }
QLabel#dropZone { color: $secondary; background: $surface_soft; border: 2px dashed #D8DBE1; border-radius: 16px; padding: 12px; }
QLabel#dropZone[hasImage="true"] { background: $surface; border-style: solid; border-color: $border; padding: 6px; }
QLabel#dropZone[dragActive="true"] { border-color: $focus; background: #EDF3FB; }
QPlainTextEdit#decodedText { font-family: "Consolas"; }
QFrame#inputGuide { background: $surface_soft; border: none; border-radius: 14px; }
QLabel#guideTitle { font-weight: 600; }
QPlainTextEdit { background: $surface; color: $text; border: 1px solid $input_border; border-radius: ${radius_control}px; padding: 12px; selection-background-color: #DCE8F8; }
QPlainTextEdit:focus { border: 2px solid $focus; }
QSplitter, QSplitter::handle { background: transparent; border: none; }
QScrollBar:vertical { background: transparent; width: 12px; margin: 4px 2px; border: none; }
QScrollBar::handle:vertical { background: #C6CAD0; min-height: 36px; border-radius: 4px; }
QScrollBar::handle:vertical:hover { background: #A8AEB7; }
QScrollBar::handle:vertical:pressed { background: $secondary; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0px; border: none; background: transparent; }
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { background: transparent; }
QScrollBar:horizontal { background: transparent; height: 12px; margin: 2px 4px; border: none; }
QScrollBar::handle:horizontal { background: #C6CAD0; min-width: 36px; border-radius: 4px; }
QScrollBar::handle:horizontal:hover { background: #A8AEB7; }
QScrollBar::handle:horizontal:pressed { background: $secondary; }
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal { width: 0px; border: none; background: transparent; }
QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal { background: transparent; }
QPushButton { min-height: 30px; background: $surface; color: $action; border: 1px solid $input_border; border-radius: ${radius_control}px; padding: 5px 14px; font-weight: 400; }
QPushButton:hover { background: $hover; }
QPushButton:pressed { background: #D9E5FB; }
QPushButton:focus { border: 2px solid $focus; }
QMessageBox QPushButton { min-width: 44px; min-height: 22px; padding: 2px 12px; border-radius: 8px; }
QPushButton#generateButton { background: $action; color: white; border-color: $action; font-weight: 600; }
QPushButton#generateButton:hover { background: $action_hover; }
QPushButton#generateButton:pressed { background: #244A98; }
QPushButton#generateButton:focus { border: 2px solid $focus; }
QPushButton#clearButton, QPushButton#inputRulesButton { background: transparent; border-color: transparent; }
QPushButton#clearButton:hover, QPushButton#inputRulesButton:hover { background: $subtle; }
QPushButton#clearButton:focus, QPushButton#inputRulesButton:focus { border: 2px solid $focus; }
QPushButton#saveButton { background: $surface; color: $action; font-weight: 600; }
QPushButton#readButton { background: $action; color: white; border-color: $action; font-weight: 600; }
QPushButton#readButton:hover { background: $action_hover; }
QPushButton#readButton:pressed { background: #244A98; }
QPushButton#readButton:focus { border: 2px solid $focus; }
QPushButton#copyButton { background: $surface; color: $action; font-weight: 600; }
QPushButton#clearReadButton, QPushButton#readRulesButton { background: transparent; border-color: transparent; }
QPushButton#clearReadButton:hover, QPushButton#readRulesButton:hover { background: $subtle; }
QPushButton#clearReadButton:focus, QPushButton#readRulesButton:focus { border: 2px solid $focus; }
QPushButton:disabled, QPushButton#generateButton:disabled, QPushButton#saveButton:disabled,
QPushButton#readButton:disabled, QPushButton#copyButton:disabled, QPushButton#clearReadButton:disabled {
    color: $disabled; background: $subtle; border-color: $border; }
QComboBox { min-height: 28px; background: $surface; border: 1px solid $input_border; border-radius: ${radius_control}px; padding: 5px 40px 5px 12px; }
QComboBox:hover { border-color: $action; }
QComboBox:disabled { color: $disabled; background: $subtle; border-color: $border; }
QComboBox:focus { border: 2px solid $focus; }
QComboBox::drop-down { subcontrol-origin: padding; subcontrol-position: top right; width: 36px; background: transparent; border: none; }
QComboBox::down-arrow { image: url("$dropdown_arrow"); width: 18px; height: 18px; }
QFrame#informationPopup { background: transparent; border: none; }
QComboBox QAbstractItemView { background: $surface; color: $text; selection-color: $text; selection-background-color: $hover; border: 1px solid $border; border-radius: 12px; padding: 6px; outline: 0; }
QComboBox QAbstractItemView::item { min-height: 30px; padding: 4px 10px; border: none; border-radius: 7px; }
QComboBox QAbstractItemView::item:selected { background: $hover; color: $text; }
QTextBrowser#informationContent { background: $surface; color: $text; border: 1px solid $border; border-radius: ${radius_card}px; padding: 18px; }
QTextBrowser#informationContent:focus { border-color: $focus; }
QLabel#maskSummary { background: $selection; color: $action; padding: 16px; border-radius: 14px; font-weight: 600; }
QFrame#maskCandidate { background: $surface; border: 1px solid $border; border-radius: 14px; }
QFrame#maskCandidate[recommended="true"] { border: 2px solid $action; }
QTableWidget { background: $surface; alternate-background-color: $subtle; border: 1px solid $border; border-radius: 8px; gridline-color: $border; }
QHeaderView::section { background: $subtle; color: $secondary; padding: 6px; border: none; }
QToolTip { background: $surface; color: $text; border: 1px solid $border; padding: 6px; }
""").substitute(TOKENS, dropdown_arrow=(Path(__file__).parent / "assets/chevron-down.svg").as_posix())


def information_stylesheet():
    return Template("""
body { color: $text; font-family: 'Segoe UI', 'Microsoft YaHei UI'; font-size: 14px; }
h2 { color: $text; font-size: 19px; font-weight: 600; margin-top: 24px; margin-bottom: 12px; }
p, li { margin-top: 8px; margin-bottom: 8px; }
th { background-color: $subtle; color: $text; }
td, th { border-color: $border; }
code { font-family: 'Consolas'; color: $text; }
a { color: #365D8F; }
""").substitute(TOKENS)


def tone_stylesheet(tone, *, badge=False):
    colors = {"muted": TOKENS["secondary"], "success": TOKENS["mint_ink"],
              "warning": TOKENS["peach_ink"], "error": TOKENS["error"]}
    surfaces = {"muted": TOKENS["subtle"], "success": TOKENS["mint"],
                "warning": TOKENS["peach"], "error": TOKENS["error_soft"]}
    if badge:
        return (f"color: {colors[tone]}; background: {surfaces[tone]}; border: none; "
                "border-radius: 8px; padding: 5px 9px; font-weight: 600;")
    return f"color: {colors[tone]}; background: transparent; border: none;"
