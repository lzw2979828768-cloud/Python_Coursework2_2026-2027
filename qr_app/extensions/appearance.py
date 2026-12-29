"""Accessible appearance presets and risk-aware QR presentation.

This module is presentation-only. It never mutates the binary QR matrix and
keeps the standard four-module quiet zone by default. Scannability checks are
heuristic design guidance, not a guarantee that every scanner will succeed.
"""

from dataclasses import dataclass
from enum import StrEnum
import re

from matplotlib.figure import Figure
from matplotlib.patches import Circle, FancyBboxPatch, Rectangle
import numpy as np
from PIL import Image, ImageOps


_HEX = re.compile(r"^#[0-9A-Fa-f]{6}$")
_SHAPES = ("square", "rounded", "circle")
_FILTERS = ("none", "grayscale", "sharpen", "contrast", "invert")
_PRESETS = {
    "standard": ("#000000", "#FFFFFF", "square", 4, 10, False),
    "high_contrast": ("#000000", "#FFFFFF", "square", 6, 12, False),
    "colorblind_safe": ("#0B2545", "#FFFFFF", "square", 4, 10, False),
    "low_glare": ("#243746", "#F4F7FB", "square", 4, 10, False),
    "print_safe": ("#111111", "#FFFFFF", "square", 6, 12, False),
}

# Zhang Yuehan (2026-12-26): explicit mapping from the five user conditions
# named in the E04 brief to the presets that address them.
USER_CONDITIONS = (
    "colour vision deficiency",
    "poor eyesight",
    "low screen brightness",
    "older devices",
    "poor QR scanners",
)

PRESET_SCENARIOS = {
    "standard": ("baseline", "older devices", "poor QR scanners"),
    "high_contrast": ("poor eyesight", "low screen brightness", "older devices"),
    "colorblind_safe": ("colour vision deficiency",),
    "low_glare": ("strong ambient light", "reflective screens"),
    "print_safe": ("poor QR scanners", "printing and imperfect cutting"),
    "custom": (),
}


class RiskLevel(StrEnum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"


_RISK_ORDER = {RiskLevel.LOW: 0, RiskLevel.MEDIUM: 1, RiskLevel.HIGH: 2}


@dataclass(frozen=True)
class RiskFinding:
    """One heuristic risk, its effect and a concrete correction."""

    level: RiskLevel
    problem: str
    impact: str
    fix: str


@dataclass(frozen=True)
class RiskAssessment:
    """Structured risk report for one appearance configuration."""

    level: RiskLevel
    findings: tuple[RiskFinding, ...]
    contrast: float
    is_heuristic: bool = True

    @property
    def safe(self) -> bool:
        return not self.findings

    @property
    def problems(self) -> tuple[str, ...]:
        return tuple(finding.problem for finding in self.findings)


def _relative_luminance(color: str) -> float:
    channels = []
    for index in (1, 3, 5):
        value = int(color[index:index + 2], 16) / 255.0
        channels.append(value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4)
    return 0.2126 * channels[0] + 0.7152 * channels[1] + 0.0722 * channels[2]


def contrast_ratio(first: str, second: str) -> float:
    light, dark = sorted((_relative_luminance(first), _relative_luminance(second)), reverse=True)
    return (light + 0.05) / (dark + 0.05)


@dataclass(frozen=True)
class AppearanceOptions:
    """Display settings that can be saved as a styled PNG."""

    preset: str = "standard"
    dark_color: str = "#000000"
    light_color: str = "#FFFFFF"
    module_shape: str = "square"
    quiet_zone_modules: int = 4
    module_pixels: int = 10
    frame: bool = False
    image_filter: str = "none"
    # Zhang Yuehan (2026-12-26): optional local picture placed behind the QR
    # modules. The quiet zone stays solid and a white wash protects contrast.
    background_image: str | None = None
    # Zhang Yuehan (2026-12-26): optional local picture used as a decorative
    # border outside the solid quiet zone when frame is enabled.
    frame_image: str | None = None
    # Zhang Yuehan (2026-12-26): width of that decorative border in modules.
    # A wider border reduces the QR's share of the exported card.
    frame_width_modules: int = 5

    def __post_init__(self):
        if self.preset not in (*_PRESETS, "custom"):
            raise ValueError("Unknown appearance preset")
        for name in ("dark_color", "light_color"):
            value = getattr(self, name)
            if not isinstance(value, str) or not _HEX.match(value):
                raise ValueError(f"{name} must be a #RRGGBB color")
        if self.module_shape not in _SHAPES:
            raise ValueError("Unknown module_shape")
        if self.image_filter not in _FILTERS:
            raise ValueError("Unknown image_filter")
        for name in ("quiet_zone_modules", "module_pixels", "frame_width_modules"):
            value = getattr(self, name)
            if type(value) is not int:
                raise TypeError(f"{name} must be an integer")
        if self.quiet_zone_modules < 4:
            raise ValueError("quiet_zone_modules must be at least 4")
        if not 4 <= self.module_pixels <= 32:
            raise ValueError("module_pixels must be between 4 and 32")
        if not 3 <= self.frame_width_modules <= 9:
            raise ValueError("frame_width_modules must be between 3 and 9")
        if type(self.frame) is not bool:
            raise TypeError("frame must be a bool")
        for name in ("background_image", "frame_image"):
            value = getattr(self, name)
            if value is not None and not isinstance(value, str):
                raise TypeError(f"{name} must be a path string or None")


PRESET_TITLES = {
    "standard": "Standard",
    "high_contrast": "High contrast",
    "colorblind_safe": "Color-blind safe",
    "low_glare": "Low glare",
    "print_safe": "Print safe",
    "custom": "Custom",
}

PRESET_DESCRIPTIONS = {
    "standard": "Classic black modules on white with a 4-module quiet zone. "
                "Best for clean screens and everyday use.",
    "high_contrast": "Pure black on white (21:1 contrast), wider quiet zone and larger modules. "
                     "Intended for poor eyesight, low screen brightness and older screens.",
    "colorblind_safe": "Deep navy on white (15.4:1). Avoids red/green distinctions so "
                       "colour-vision deficiency does not affect recognition.",
    "low_glare": "Soft dark slate on off-white (11.4:1). Reduces glare from strong ambient "
                 "light and reflective screens. For low screen brightness, choose High contrast.",
    "print_safe": "Near-black on white with a 6-module quiet zone and 12 px modules. "
                  "Leaves extra margin for printing, imperfect cutting and poor QR scanners.",
    "custom": "Custom configuration that differs from the selected preset. "
              "Check the contrast and scan with a real phone before sharing.",
}


def preset_description(name: str) -> str:
    """Return a plain-text explanation of who a preset is designed for."""
    if name not in PRESET_DESCRIPTIONS:
        raise ValueError("Unknown appearance preset")
    return PRESET_DESCRIPTIONS[name]


def preset_scenarios(name: str) -> str:
    """Return the user conditions addressed by a preset as plain text."""
    if name not in PRESET_SCENARIOS:
        raise ValueError("Unknown appearance preset")
    conditions = PRESET_SCENARIOS[name]
    return "Designed for: " + ", ".join(conditions) + "." if conditions else ""


def preset_options(name: str) -> AppearanceOptions:
    if name not in _PRESETS:
        raise ValueError("Unknown appearance preset")
    dark, light, shape, quiet, pixels, frame = _PRESETS[name]
    return AppearanceOptions(name, dark, light, shape, quiet, pixels, frame)


def options_with_preset(options: AppearanceOptions, name: str) -> AppearanceOptions:
    base = preset_options(name)
    if name == "custom":
        return options
    return base


def _validate_matrix(matrix: np.ndarray) -> np.ndarray:
    if not isinstance(matrix, np.ndarray):
        raise TypeError("matrix must be a numpy array")
    if matrix.ndim != 2 or matrix.shape[0] == 0 or matrix.shape[0] != matrix.shape[1]:
        raise ValueError("matrix must be a nonempty square array")
    if not (np.issubdtype(matrix.dtype, np.integer) or matrix.dtype == np.bool_):
        raise TypeError("matrix must contain integer or boolean modules")
    if not np.isin(matrix, (0, 1)).all():
        raise ValueError("matrix must contain only 0 and 1")
    return matrix


# Zhang Yuehan (2026-12-26): 7:1 is a conservative WCAG AAA-inspired design
# target, not a QR standard threshold. 4.5:1 separates high from medium risk.
_FILTER_RISKS = {
    "grayscale": (RiskLevel.LOW, "Grayscale filter is applied.",
                  "It has little effect on black and white codes and removes colour cues.",
                  "Use no filter for the widest scanner compatibility."),
    "sharpen": (RiskLevel.MEDIUM, "Sharpen filter is applied.",
                "Sharpening can create edge artifacts around module boundaries.",
                "Use no filter for the widest scanner compatibility."),
    "contrast": (RiskLevel.MEDIUM, "Contrast enhancement filter is applied.",
                 "Contrast clipping can merge dark or light modules.",
                 "Use no filter for the widest scanner compatibility."),
    "invert": (RiskLevel.HIGH, "Colour inversion filter is applied.",
               "Inverted QR codes are not supported by all older scanners.",
               "Use no filter and keep dark modules on a light background."),
}


def assess_risk(options: AppearanceOptions) -> RiskAssessment:
    """Return a structured heuristic risk report with a fix for every finding."""
    if not isinstance(options, AppearanceOptions):
        raise TypeError("options must be AppearanceOptions")
    findings: list[RiskFinding] = []
    ratio = contrast_ratio(options.dark_color, options.light_color)
    if ratio < 4.5:
        findings.append(RiskFinding(
            RiskLevel.HIGH,
            "Contrast is below 4.5:1.",
            "Dark and light areas may merge on low-brightness screens or weaker scanners.",
            "Use black modules on a white background."))
    elif ratio < 7.0:
        findings.append(RiskFinding(
            RiskLevel.MEDIUM,
            "Contrast is below the 7:1 design target.",
            "Reading may be harder in bright light or on older screens.",
            "Use black modules on a white background for a 21:1 ratio."))
    if _relative_luminance(options.dark_color) >= _relative_luminance(options.light_color):
        findings.append(RiskFinding(
            RiskLevel.HIGH,
            "Inverted colours are selected.",
            "Light modules on a dark background are not supported by all older scanners.",
            "Restore dark modules on a light background."))
    if options.module_shape != "square":
        findings.append(RiskFinding(
            RiskLevel.MEDIUM,
            "Rounded or circular modules can reduce scan reliability.",
            "Curved edges blur module boundaries on low-resolution cameras.",
            "Use square modules for the widest scanner compatibility."))
    if options.module_pixels < 8:
        findings.append(RiskFinding(
            RiskLevel.HIGH if options.module_pixels < 6 else RiskLevel.MEDIUM,
            "Small module size may fail on low-resolution screens or printers.",
            "Each module has too few pixels for older cameras to resolve.",
            "Increase module size to at least 8 px, or 12 px for print."))
    if options.frame:
        findings.append(RiskFinding(
            RiskLevel.MEDIUM,
            "The frame is drawn outside the quiet zone.",
            "Nearby text or borders can be mistaken for QR modules.",
            "Clear the frame option or keep other content away from the QR code."))
    if options.image_filter != "none":
        level, problem, impact, fix = _FILTER_RISKS[options.image_filter]
        findings.append(RiskFinding(level, problem, impact, fix))
    if options.background_image is not None:
        findings.append(RiskFinding(
            RiskLevel.MEDIUM,
            "A background picture is applied behind the modules.",
            "Dark or busy areas in the picture can reduce local contrast. The quiet zone stays solid.",
            "Use a light picture, clear the background, or scan the saved PNG with a phone before sharing."))
    if options.frame_image is not None:
        findings.append(RiskFinding(
            RiskLevel.MEDIUM,
            "A custom border picture surrounds the quiet zone.",
            "A busy border can distract scanners near the QR code. The quiet zone stays solid.",
            "Use a light border, clear the border image, or scan the saved PNG with a phone."))
    level = max((f.level for f in findings), key=lambda item: _RISK_ORDER[item], default=RiskLevel.LOW)
    return RiskAssessment(level, tuple(findings), ratio)


def assess_scannability(options: AppearanceOptions) -> tuple[bool, tuple[str, ...]]:
    """Return a conservative human-readable risk assessment."""
    report = assess_risk(options)
    return (report.safe, report.problems)


_BACKGROUND_WASH = 0.55
# Zhang Yuehan (2026-12-26): the decorative border is drawn at full clarity.
# Only the background behind the modules is washed for contrast.
_FRAME_WASH = 0.0


def load_picture_array(path: str, size: int, light_color: str,
                       wash: float = _BACKGROUND_WASH) -> np.ndarray:
    """Return a square RGB array fitted from a local picture, optionally washed."""
    with Image.open(path) as source:
        fitted = ImageOps.fit(source.convert("RGB"), (size, size),
                              method=Image.Resampling.LANCZOS)
    matte = Image.new("RGB", (size, size), light_color)
    washed = Image.blend(fitted, matte, wash)
    return np.asarray(washed, dtype=np.float32) / 255.0


def load_background_array(path: str, size: int, light_color: str) -> np.ndarray:
    """Return a light-washed RGB array for the central QR region of a picture.

    The quiet zone is never painted with the picture, so finder and timing
    patterns keep a solid margin. The wash preserves local module contrast.
    """
    return load_picture_array(path, size, light_color, _BACKGROUND_WASH)


def frame_margin_modules(options: AppearanceOptions) -> int:
    """Return the extra outer margin used for a frame or custom border picture."""
    if not options.frame:
        return 0
    return options.frame_width_modules if options.frame_image is not None else 1


def draw_appearance(axes, matrix: np.ndarray, options: AppearanceOptions | None = None) -> None:
    """Replace only the supplied Axes with a styled, quiet-zoned QR preview."""
    if options is None:
        options = preset_options("standard")
    if not isinstance(options, AppearanceOptions):
        raise TypeError("options must be AppearanceOptions or None")
    modules = _validate_matrix(matrix)
    size = modules.shape[0]
    quiet = options.quiet_zone_modules
    frame_margin = frame_margin_modules(options)
    offset = quiet + frame_margin
    side = size + 2 * offset
    # Zhang Yuehan (2026-12-26): fit uploaded pictures at the exported pixel
    # resolution, not at side x side module cells. Resampling a picture down to
    # ~39 px and upscaling with nearest-neighbour produced coarse pixel blocks.
    image_pixels = side * options.module_pixels
    axes.clear()
    axes.set_facecolor(options.light_color)
    axes.add_patch(Rectangle((-0.5, -0.5), side, side,
                             facecolor=options.light_color, edgecolor="none", zorder=0))
    if options.frame and options.frame_image is not None:
        # Zhang Yuehan (2026-12-26): the uploaded picture fills only the outer
        # band. A solid quiet-zone rectangle is drawn over the centre so no
        # data or finder pattern is ever covered by the border artwork.
        border = load_picture_array(options.frame_image, image_pixels,
                                    options.light_color, _FRAME_WASH)
        axes.imshow(border, extent=(-0.5, side - 0.5, -0.5, side - 0.5),
                    origin="lower", interpolation="lanczos", zorder=0)
        axes.add_patch(Rectangle(
            (frame_margin - 0.5, frame_margin - 0.5), size + 2 * quiet, size + 2 * quiet,
            facecolor=options.light_color, edgecolor="none", zorder=1))
    if options.background_image is not None:
        backdrop = load_background_array(options.background_image, image_pixels,
                                         options.light_color)
        axes.imshow(backdrop,
                    extent=(offset - 0.5, offset + size - 0.5,
                            offset - 0.5, offset + size - 0.5),
                    origin="lower", interpolation="lanczos", zorder=1)
    for row in range(size):
        for col in range(size):
            if not modules[row, col]:
                continue
            if options.module_shape == "square":
                patch = Rectangle((col + offset - 0.5, row + offset - 0.5), 1.0, 1.0,
                                  facecolor=options.dark_color, edgecolor="none", zorder=2)
            else:
                x = col + offset - 0.45
                y = row + offset - 0.45
                if options.module_shape == "rounded":
                    patch = FancyBboxPatch((x, y), 0.9, 0.9,
                                           boxstyle="round,pad=0,rounding_size=0.18",
                                           facecolor=options.dark_color, edgecolor="none", zorder=2)
                else:
                    patch = Circle((x + 0.45, y + 0.45), 0.45,
                                   facecolor=options.dark_color, edgecolor="none", zorder=2)
            axes.add_patch(patch)
    if options.frame and options.frame_image is None:
        # Zhang Yuehan (2026-12-27): the axes span (-0.5, side - 0.5) on both
        # axes. Anchoring the outline at -0.5 + inset keeps the same gap on all
        # four sides. With inset = 1.0 the stroke sits exactly on the outer edge
        # of the quiet zone, so the frame wraps the QR symmetrically before and
        # after the colour-inversion filter is applied to the exported PNG.
        # Border width also controls the stroke thickness of this built-in
        # outline, capped so it never reaches into the quiet zone.
        inset = 1.0
        origin = -0.5 + inset
        span = side - 2 * inset
        stroke_modules = min(0.9, 0.1 * options.frame_width_modules)
        stroke_points = stroke_modules * options.module_pixels * 72.0 / 128.0
        if options.background_image is not None:
            axes.add_patch(FancyBboxPatch(
                (origin, origin), span, span,
                boxstyle="round,pad=0,rounding_size=1.2", fill=False,
                edgecolor="#D4A72C", linewidth=max(2.0, stroke_points),
                zorder=3))
        else:
            axes.add_patch(Rectangle((origin, origin), span, span,
                                     fill=False, edgecolor=options.dark_color,
                                     linewidth=max(1.0, stroke_points),
                                     zorder=3))
    axes.set_xlim(-0.5, side - 0.5)
    axes.set_ylim(side - 0.5, -0.5)
    axes.set_aspect("equal", adjustable="box")
    axes.set_anchor("C")
    axes.set_axis_off()


def render_appearance(matrix: np.ndarray, options: AppearanceOptions | None = None) -> Figure:
    """Create a styled Figure without changing the binary matrix."""
    if options is None:
        options = preset_options("standard")
    if not isinstance(options, AppearanceOptions):
        raise TypeError("options must be AppearanceOptions or None")
    modules = _validate_matrix(matrix)
    size = modules.shape[0]
    frame_margin = frame_margin_modules(options)
    side = size + 2 * (options.quiet_zone_modules + frame_margin)
    dpi = 128
    pixel_side = side * options.module_pixels
    figure = Figure(figsize=(pixel_side / dpi, pixel_side / dpi), dpi=dpi,
                    facecolor=options.light_color, edgecolor=options.light_color, frameon=True, layout="none")
    axes = figure.add_axes((0, 0, 1, 1))
    draw_appearance(axes, modules, options)
    return figure


def appearance_summary(options: AppearanceOptions) -> str:
    """Return a compact plain-text summary including the heuristic risk level."""
    report = assess_risk(options)
    title = PRESET_TITLES.get(options.preset, options.preset.capitalize())
    summary = (f"{title} preset. Contrast {report.contrast:.1f}:1.\n"
               f"Risk level: {report.level.value}.")
    if options.frame and options.frame_image is not None:
        summary += f"\nBorder band: {options.frame_width_modules} modules wide."
    return summary
