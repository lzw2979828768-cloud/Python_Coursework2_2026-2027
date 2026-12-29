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
    # Zhang Yuehan (2026-12-26): one blue ramp across the whole application.
    # Navy header/watermark, theme action blue, and two pale tints only.
    "navy_deep": "#0E1E3A", "navy_mid": "#1C3F7A",
    "focus": "#2456B0", "action": "#2456B0", "action_hover": "#1C448F",
    "action_pressed": "#193A78", "action_soft": "#8FB0E4",
    "header_gradient": "qlineargradient(x1:0, y1:0, x2:1, y2:1, "
                       "stop:0 rgba(14, 30, 58, 248), "
                       "stop:0.55 rgba(28, 63, 122, 235), "
                       "stop:1 rgba(36, 86, 176, 218))",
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
QFrame#appHeader { background: $header_gradient; border: none; }
QLabel#appTitle { color: white; font-size: 20px; font-weight: 600; }
QLabel#headerLogo { background: transparent; border: none; margin-left: 6px; }
QFrame#appSidebar { background: $surface; border: none; border-right: 1px solid $border; }
QFrame#workspaceSurface { background: $page; border: none; }
QWidget#generationPanel, QWidget#informationPanel, QWidget#maskAnalysisPanel, QTabWidget::pane,
QScrollArea, QWidget#qt_scrollarea_viewport { background: $surface_soft; border: none; }
QLabel#brandMark { color: white; background: $action; border-radius: 12px; font-size: 24px; font-weight: 600; }
QLabel#brandTitle { color: $text; font-size: 14px; font-weight: 600; }
QLabel#brandSubtitle, QLabel#navigationCaption, QLabel#sidebarFootnote { color: $secondary; font-size: 12px; }
QLabel#sidebarFootnote { color: white; }
QLabel#sidebarBadge { color: $secondary; background: $hover; border-radius: 10px; padding: 7px; font-size: 12px; }
QToolButton[nav="true"] { background: transparent; border: 1px solid transparent; border-radius: 10px; text-align: left; padding: 0 10px; font-weight: 400; }
QToolButton[nav="true"]:hover { background: $hover; }
QToolButton[nav="true"]:checked { color: $action; background: $selection; font-weight: 600; }
QLabel#pageTitle { font-size: 24px; font-weight: 600; color: $text; }
QLabel#sectionTitle { font-size: 16px; font-weight: 600; }
QLabel#stepPhase { font-size: 14px; font-weight: 600; padding: 6px 10px; border-radius: 8px; }
QLabel#stepTitle { font-size: 14px; font-weight: 400; }
QLabel#subtitle, QLabel#privacyNote, QLabel#fieldHint { color: $secondary; }
QLabel#privacyNote, QLabel#resultDetails, QLabel#exportStatus { font-size: 12px; }
QLabel#modeBadge { color: $action; background: $selection; border-radius: 10px; padding: 7px 10px; font-size: 12px; }
QLabel#stateLabel { font-weight: 600; }
QLabel#placeholder { color: $secondary; background: $subtle; border: 2px dashed $border; border-radius: 16px; padding: 20px; }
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
QLabel#dropZone[dragActive="true"] { border-color: $focus; background: $selection; }
QPlainTextEdit#decodedText { font-family: "Consolas"; }
QFrame#inputGuide { background: $surface_soft; border: none; border-radius: 14px; }
QProgressBar#stepProgress { background: $subtle; border: none; border-radius: 3px; }
QProgressBar#stepProgress::chunk { background: $action; border-radius: 3px; }
QLabel#guideTitle { font-weight: 600; }
QPlainTextEdit { background: $surface; color: $text; border: 1px solid $input_border; border-radius: ${radius_control}px; padding: 12px; selection-background-color: $selection; }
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
/* Zhang Yuehan (2026-12-26): three-tier button hierarchy shared by every
   page. Primary actions (Generate, Choose image...) are solid theme blue.
   Secondary actions (Save, colour pickers, file pickers, Clear buttons) share
   the same bordered white style, hover, pressed and focus feedback. Rules
   links are transparent with a light blue hover. Preset cards form their own
   blue selection group. */
QPushButton { min-height: 30px; background: $surface; color: $action; border: 1px solid $input_border; border-radius: ${radius_control}px; padding: 5px 14px; font-weight: 400; }
QPushButton:hover { background: $hover; }
QPushButton:pressed { background: $pressed; }
QPushButton:focus { border: 2px solid $focus; }
QMessageBox QPushButton { min-width: 44px; min-height: 22px; padding: 2px 12px; border-radius: 8px; }
QPushButton#generateButton { background: $action; color: white; border-color: $action; font-weight: 600; }
QPushButton#generateButton:hover { background: $action_hover; }
QPushButton#generateButton:pressed { background: $action_pressed; }
QPushButton#generateButton:focus { border: 2px solid $focus; }
QPushButton#saveButton, QPushButton#appearanceSave, QPushButton#stepSaveButton {
    background: $surface; color: $action; font-weight: 600; }
/* Zhang Yuehan (2026-12-26): all six preset cards share the same pale blue
   fill and two-line text. Only the border deepens on the active card, so the
   interior colour and swatch never change. */
QPushButton#presetCard { background: $selection; color: $text; border: 1px solid $border; border-radius: 10px; padding: 6px 6px; text-align: left; font-size: 14px; min-height: 52px; }
QPushButton#presetCard:hover { background: $selection; border: 1.5px solid $action_soft; }
QPushButton#presetCard:checked { background: $selection; border: 3px solid $action; }
QPushButton#presetCard:focus:!checked { border: 2px solid $focus; }
QPushButton#readButton { background: $action; color: white; border-color: $action; font-weight: 600; }
QPushButton#readButton:hover { background: $action_hover; }
QPushButton#readButton:pressed { background: $action_pressed; }
QPushButton#readButton:focus { border: 2px solid $focus; }
QPushButton#copyButton { background: $surface; color: $action; font-weight: 600; }
/* Zhang Yuehan (2026-12-26): link-style buttons follow the original
   transparent, borderless style with a light blue hover highlight. Clear
   buttons keep the shared bordered secondary-button style. */
QPushButton#readRulesButton, QPushButton#inputRulesButton,
QPushButton#stepsRulesButton, QPushButton#appearanceRulesButton {
    background: transparent; border-color: transparent; color: $action; }
QPushButton#readRulesButton:hover, QPushButton#inputRulesButton:hover,
QPushButton#stepsRulesButton:hover, QPushButton#appearanceRulesButton:hover { background: $subtle; }
QPushButton#readRulesButton:focus, QPushButton#inputRulesButton:focus,
QPushButton#stepsRulesButton:focus, QPushButton#appearanceRulesButton:focus { border: 2px solid $focus; }
QPushButton:disabled, QPushButton#generateButton:disabled, QPushButton#saveButton:disabled,
QPushButton#appearanceSave:disabled, QPushButton#stepSaveButton:disabled,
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
QFrame#informationNav { background: $surface; border: 1px solid $border; border-radius: ${radius_card}px; }
QLabel#infoTocTitle { color: $secondary; font-size: 12px; font-weight: 600; padding: 4px 8px 8px; }
QToolButton#infoTocButton { background: transparent; border: none; border-radius: 8px; color: $text; text-align: left; padding: 7px 8px; font-size: 12px; }
QToolButton#infoTocButton:hover { background: $hover; }
QToolButton#infoTocButton:checked { color: $action; background: $selection; font-weight: 600; }
QToolButton#infoTocButton:focus { border: 2px solid $focus; }
QTextBrowser#informationContent { background: $surface; color: $text; border: 1px solid $border; border-radius: ${radius_card}px; padding: 18px; }
QTextBrowser#informationContent:focus { border-color: $focus; }
QLabel#maskSummary { background: $selection; color: $action; padding: 16px; border-radius: 14px; font-weight: 600; }
QFrame#presetDescription { color: $secondary; background: $surface_soft; padding: 10px 12px; border-radius: 8px; }
QLabel#appearanceSummary, QLabel#exportStatus, QLabel#presetDetail,
QLabel#resultWarnings, QLabel#fixAdvice { color: $secondary; font-size: 12px; }
QLabel#fixAdvice { color: $peach_ink; }
QLabel#presetScenarios { color: $action; font-size: 12px; font-weight: 600; }
QFrame#maskCandidate { background: $surface; border: 1px solid $border; border-radius: 14px; }
QFrame#maskCandidate[recommended="true"] { border: 2px solid $action; }
QTableWidget { background: $surface; alternate-background-color: $subtle; border: 1px solid $border; border-radius: 8px; gridline-color: $border; }
QHeaderView::section { background: $subtle; color: $secondary; padding: 6px; border: none; }
QToolTip { background: $surface; color: $text; border: 1px solid $border; padding: 6px; }
""").substitute(TOKENS, dropdown_arrow=(Path(__file__).parent / "assets/chevron-down.svg").as_posix())


def information_stylesheet():
    return Template("""
body { color: $text; font-family: 'Segoe UI', 'Microsoft YaHei UI'; font-size: 14px; }
h2 { color: $action; font-size: 17px; font-weight: 600; margin-top: 22px; margin-bottom: 10px;
     padding: 0; background-color: transparent; border: none; }
p, li { margin-top: 6px; margin-bottom: 6px; line-height: 150%; }
ol, ul { margin-top: 4px; margin-bottom: 10px; }
table { margin-top: 10px; margin-bottom: 10px; }
th { background-color: $subtle; color: $text; padding: 6px; }
td, th { border-color: $border; padding: 6px; }
code { font-family: 'Consolas'; color: $text; }
a { color: $action; background-color: transparent; border: none; border-radius: 8px;
    padding: 4px 10px; text-decoration: none; }
a:hover { background-color: $subtle; }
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
