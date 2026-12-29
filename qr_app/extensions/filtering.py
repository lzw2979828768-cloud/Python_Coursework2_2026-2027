"""Optional image filters applied to a rendered PNG copy.

Zhang Yuehan (2026-12-26). Filters operate only on the final raster image and
never touch the binary QR matrix. The default is no filter so the exported PNG
keeps exact module boundaries.
"""

from dataclasses import dataclass
import io

from matplotlib.figure import Figure
from PIL import Image, ImageEnhance, ImageFilter, ImageOps

from .appearance import AppearanceOptions, render_appearance


FILTER_NAMES = ("none", "grayscale", "sharpen", "contrast", "invert")

FILTER_TITLES = {
    "none": "No filter",
    "grayscale": "Grayscale",
    "sharpen": "Sharpen",
    "contrast": "Contrast enhancement",
    "invert": "Colour inversion",
}

FILTER_DESCRIPTIONS = {
    "none": "Keeps exact module edges for the widest scanner compatibility.",
    "grayscale": "Removes colour. Has little effect on black and white codes.",
    "sharpen": "Sharpens edges. Can introduce artifacts around module boundaries.",
    "contrast": "Increases contrast. Can clip already dark or light modules.",
    "invert": "Swaps dark and light areas. Older scanners may not read inverted codes.",
}


@dataclass(frozen=True)
class FilteredImage:
    """A rendered, optionally filtered RGB copy of a styled QR."""

    image: Image.Image
    name: str

    @property
    def size(self) -> tuple[int, int]:
        return self.image.size


def apply_image_filter(image: Image.Image, name: str = "none") -> Image.Image:
    """Return a new RGB image with the requested filter applied."""
    if not isinstance(image, Image.Image):
        raise TypeError("image must be a PIL Image")
    if name not in FILTER_NAMES:
        raise ValueError("Unknown image filter")
    rgb = image.convert("RGB")
    if name == "none":
        return rgb
    if name == "grayscale":
        return ImageOps.grayscale(rgb).convert("RGB")
    if name == "sharpen":
        return rgb.filter(ImageFilter.UnsharpMask(radius=1.0, percent=180, threshold=2))
    if name == "contrast":
        return ImageEnhance.Contrast(rgb).enhance(1.6)
    return ImageOps.invert(rgb)


def render_filtered_image(matrix, options: AppearanceOptions | None = None) -> FilteredImage:
    """Render a styled PNG copy and apply its configured filter."""
    base = render_appearance(matrix, options)
    try:
        buffer = io.BytesIO()
        base.savefig(buffer, format="png", dpi=base.dpi,
                     facecolor=base.get_facecolor(), edgecolor=base.get_edgecolor())
        buffer.seek(0)
        with Image.open(buffer) as source:
            source.load()
            image = apply_image_filter(source, options.image_filter if options else "none")
        return FilteredImage(image, options.image_filter if options else "none")
    finally:
        base.clear()


def render_filtered_figure(matrix, options: AppearanceOptions | None = None) -> Figure:
    """Wrap a filtered image in a Figure for the existing PNG save dialog."""
    rendered = render_filtered_image(matrix, options)
    dpi = 128
    figure = Figure(figsize=(rendered.size[0] / dpi, rendered.size[1] / dpi), dpi=dpi,
                    facecolor="white", edgecolor="white", frameon=True, layout="none")
    axes = figure.add_axes((0, 0, 1, 1))
    axes.imshow(rendered.image)
    axes.set_axis_off()
    return figure
