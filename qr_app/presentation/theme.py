"""Shared desktop and rich-text tokens; importing this file does not load Qt."""

from string import Template
from types import MappingProxyType
from pathlib import Path

TOKENS = MappingProxyType({
    "page": "#F2F7FC", "surface": "#FFFFFF", "surface_soft": "#F2F7FC",
    "subtle": "#EAF2F9", "hover": "#F3F9FF", "border": "#D7E5F2",
    "input_border": "#7991A9", "selection": "#E3F1FF", "pressed": "#D3E9FF",
    "text": "#172F49", "secondary": "#506781", "disabled": "#576D82",
    "focus": "#1370CA", "action": "#1065BD", "action_hover": "#0956A6",
    "action_pressed": "#084788", "action_soft": "#82BEF3",
    "rail": "#FFFFFF", "rail_text": "#314B67", "rail_muted": "#58728B",
    "rail_hover": "#F0F7FF", "rail_selected": "#DFEFFF", "rail_pressed": "#CCE6FF",
    "rail_marker": "#1671CF", "rail_active": "#095BAE",
    "preview_back": "#B9DCFF", "preview_front": "#CEEFFF",
    "primary_fill": "qlineargradient(x1:0, y1:0, x2:1, y2:0, "
                    "stop:0 #1763D3, stop:1 #0079B6)",
    "brand_fill": "qlineargradient(x1:0, y1:0, x2:1, y2:1, "
                  "stop:0 #41B8F7, stop:1 #1261D6)",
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
QFrame#appHeader { border: none; padding-bottom: 10px; }
QLabel#brandMark { background: $brand_fill; border-radius: 11px; }
QLabel#appTitle { color: $text; font-size: 18px; font-weight: 600; }
QFrame#appSidebar { background: $rail; border: none; border-right: 1px solid $border; }
QFrame#credits QLabel { color: $rail_text; font-weight: 600; }
QPushButton#quickSwitch { background: $rail_hover; color: $rail_text; border: 1px solid $border; padding: 4px 8px; margin: 0 4px; text-align: left; font-size: 13px; }
QLabel#shortcut { color: $rail_active; background: $surface; border: 1px solid $border; padding: 2px 5px; border-radius: 5px; font-size: 12px; }
QPushButton#dismissSwitch { font-size: 22px; color: $secondary; padding: 6px 11px; border-color: transparent; }
QPushButton#dismissSwitch:focus { border-color: $focus; }
QPushButton#quickSwitch:hover, QPushButton#quickSwitch:focus { border-color: $rail_marker; background: $rail_selected; }
QFrame#switchPanel { background: $surface; border: 1px solid $input_border; border-radius: 16px; }
QLineEdit#switchSearch { background: $hover; border: 1px solid $focus; border-radius: 9px; padding: 10px; font-size: 16px; }
QListWidget#switchPages { background: $surface; border: none; outline: 0; }
QListWidget#switchPages::item { padding: 0 10px; border-radius: 8px; }
QListWidget#switchPages::item:selected:focus { border: 1px solid $focus; }
QListWidget#switchPages::item:hover { background: $hover; }
QListWidget#switchPages::item:selected { background: $selection; color: $action; }
QFrame#workspaceSurface { background: $page; border: none; }
QWidget#stepsPanel, QWidget#appearancePanel, QWidget#generationPanel, QWidget#informationPanel, QWidget#maskAnalysisPanel, QTabWidget::pane,
QScrollArea, QWidget#qt_scrollarea_viewport { background: $surface_soft; border: none; }
QLabel#navigationCaption { color: $rail_muted; font-size: 12px; font-weight: 600; }
QLabel#sidebarFootnote { color: $rail_muted; font-size: 12px; padding-left: 10px; }
QToolButton[nav="true"] { background: transparent; border: 1px solid transparent; border-radius: 10px; text-align: left; padding: 0 10px; font-weight: 400; }
QToolButton[nav="true"]:hover { background: $hover; }
QToolButton[nav="true"]:checked { color: $action; background: $selection; font-weight: 600; }
QLabel#pageTitle { font-size: 28px; font-weight: 600; color: $text; }
QLabel#sectionTitle { color: $text; font-size: 17px; font-weight: 600; }
QLabel#sectionMark { background: $selection; border-radius: 9px; }
QLabel#fieldLabel { font-weight: 600; font-size: 13px; }
QLabel#byteHint { font-size: 13px; }
QLabel#resultDetails { font-size: 13px; background: $hover; color: $secondary; padding: 10px 12px; border-radius: 9px; }
QLabel#stepPhase { font-size: 14px; font-weight: 600; padding: 6px 10px; border-radius: 8px; }
QLabel#stepTitle { font-size: 14px; font-weight: 400; }
QLabel#subtitle, QLabel#privacyNote, QLabel#fieldHint { color: $secondary; }
QLabel#privacyNote, QLabel#exportStatus { font-size: 12px; }
QLabel#modeBadge { color: $action; background: $selection; border-radius: 10px; padding: 7px 10px; font-size: 12px; }
QLabel#stateLabel { font-weight: 600; }
QLabel#placeholder, QLabel#emptyPreview { color: $secondary; background: $hover; border: 1px solid $border; border-radius: 10px; padding: 20px; }
QFrame#statCard { background: $surface; border: 1px solid $border; border-radius: ${radius_card}px; }
QLabel#statValue { font-size: 27px; font-weight: 600; color: $action; }
QLabel#statCaption, QLabel#chartCaption { color: $secondary; font-size: 12px; }
QWidget#statsPanel { background: $surface_soft; }
QTableWidget#recentGenerations { background: $surface; border: none; gridline-color: $subtle; font-size: 12px; }
QTableWidget#recentGenerations::item { padding: 2px 6px; }
QTableWidget#recentGenerations QHeaderView::section { background: $subtle; color: $secondary; border: none; padding: 6px 8px; font-size: 12px; font-weight: 600; }
QPushButton#refreshStatsButton { background: $subtle; color: $text; font-weight: 600; }
QPushButton#refreshStatsButton:hover { background: $hover; }
QPushButton#refreshStatsButton:focus { border: 2px solid $focus; }
QFrame#inputCard, QFrame#resultCard { background: $surface; border: 1px solid $border; border-radius: ${radius_card}px; }
QWidget#readPanel { background: $surface_soft; }
QLabel#dropZone { color: $secondary; background: $hover; border: 1px dashed $input_border; border-radius: 10px; padding: 12px; }
QLabel#dropZone[hasImage="false"], QLabel#emptyPreview { padding: 112px 12px 12px; }
QLabel#emptyPreview { background: qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 #E5F3FF,stop:0.55 #F7FCFF,stop:1 #E5F8FB); border: none; border-radius: 12px; }
QLabel#dropZone[hasImage="true"] { background: $surface; border-style: solid; border-color: $border; padding: 6px; }
QLabel#dropZone[dragActive="true"] { border-color: $focus; background: $selection; }
QPlainTextEdit#decodedText { font-family: "Consolas"; }
QFrame#inputGuide { background: $hover; border: none; border-radius: 14px; }
QListWidget#stepList { background: $surface; border: 1px solid $border; border-radius: 10px; padding: 4px; outline: 0; }
QListWidget#stepList:focus { border-color: $focus; }
QListWidget#stepList::item { padding: 5px 4px; border-radius: 8px; }
QListWidget#stepList::item:hover:enabled { background: $hover; }
QListWidget#stepList::item:selected { color: $action_hover; background: $selection; }
QProgressBar#stepProgress { background: $subtle; border: none; border-radius: 3px; }
QProgressBar#stepProgress::chunk { background: $action; border-radius: 3px; }
QLabel#guideTitle { font-weight: 600; }
QPlainTextEdit { background: $surface; color: $text; border: 1px solid $input_border; border-radius: ${radius_control}px; padding: 12px; selection-background-color: $selection; }
QPlainTextEdit:focus { border: 2px solid $focus; padding: 11px; }
QPlainTextEdit#textInput, QPlainTextEdit#decodedText { font-size: 16px; }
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
QPushButton { min-height: 26px; background: $surface; color: $action; border: 1px solid $input_border; border-radius: ${radius_control}px; padding: 5px 14px; font-weight: 400; }
QPushButton:hover { border-color: $action; background: $hover; }
QPushButton:pressed { background: $pressed; }
QPushButton:focus { border: 2px solid $focus; }
QMessageBox QPushButton { min-width: 44px; min-height: 22px; padding: 2px 12px; border-radius: 8px; }
QPushButton#generateButton { background: $primary_fill; color: white; border-color: transparent; min-height: 32px; font-weight: 600; }
QPushButton#generateButton:hover { background: $action_hover; }
QPushButton#generateButton:pressed { background: $action_pressed; }
QPushButton#generateButton:focus { border: 2px solid $action_pressed; }
QPushButton#saveButton, QPushButton#appearanceSave, QPushButton#stepSaveButton {
    background: $selection; color: $action; border-color: $action_soft; min-height: 32px; font-weight: 600; }
QPushButton#saveButton:hover, QPushButton#appearanceSave:hover, QPushButton#stepSaveButton:hover { background: $pressed; border-color: $action; }
QPushButton#editorMode { background: $hover; color: $secondary; border: 1px solid $border; padding: 5px; }
QPushButton#editorMode:hover { background: $selection; }
QPushButton#editorMode:checked { background: $selection; color: $action; border-color: $action_soft; font-weight: 600; }
QPushButton#editorMode:focus { border: 2px solid $focus; }
QPushButton#presetCard { background: $surface_soft; color: $text; border: 1px solid $border; border-radius: 10px; padding: 6px 6px; text-align: left; font-size: 14px; min-height: 52px; }
QPushButton#presetCard:hover { background: $hover; border: 1px solid $action_soft; }
QPushButton#presetCard:checked { background: $selection; border: 3px solid $action; }
QPushButton#presetCard:focus:!checked { border: 2px solid $focus; }
QPushButton#readButton { background: $primary_fill; color: white; border-color: transparent; min-height: 32px; font-weight: 600; }
QPushButton#readButton:hover { background: $action_hover; }
QPushButton#readButton:pressed { background: $action_pressed; }
QPushButton#readButton:focus { border: 2px solid $action_pressed; }
QPushButton#copyButton { background: $surface; color: $action; font-weight: 600; }
/* Zhang Yuehan (2026-12-26): link-style buttons follow the original
   transparent, borderless style with a light blue hover highlight. Clear
   buttons keep the shared bordered secondary-button style. */
QPushButton#appearanceRulesButton, QPushButton#inputRulesButton, QPushButton#readRulesButton { padding: 0 6px; font-size: 13px; }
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
QComboBox { min-height: 26px; background: $surface; border: 1px solid $input_border; border-radius: ${radius_control}px; padding: 5px 30px 5px 12px; }
QComboBox:hover { border-color: $action; }
QComboBox:disabled { color: $disabled; background: $subtle; border-color: $border; }
QComboBox:focus { border: 2px solid $focus; padding: 4px 29px 4px 11px; }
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
QLabel#maskSummary { background: $selection; color: $action_hover; font-size: 13px; padding: 10px 16px; border-radius: 10px; font-weight: 600; }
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
