"""Read-only guidance for the features actually provided by this application."""

# E01 integration/help updates: December 2026.

from PyQt5.QtCore import QSize, Qt, pyqtSignal
from PyQt5.QtWidgets import QBoxLayout, QComboBox, QHBoxLayout, QLabel, QPushButton, QTextBrowser, QVBoxLayout, QWidget

from .theme import TOKENS, information_stylesheet
from .controls import RoundedComboBox


SECTIONS = (
    ("start", "Quick start"),
    ("reading", "Reading a QR image"),
    ("statistics", "Generation history and statistics"),
    ("model", "How information is represented"),
    ("input", "Input rules and capacity"),
    ("integrity", "Data integrity and error handling"),
    ("privacy", "Privacy and security"),
    ("saving", "Saving and scanning"),
)

_CONTENT = r"""
<h2 id="start"><a name="start"></a>Quick start</h2>
<p>This application creates a basic black-and-white QR code locally. The current
extended settings support <b>Versions 1 and 2, error correction L/M/Q/H and Byte mode</b> when enabled.
Auto chooses the lowest fitting ECC (L, M, Q, H), then the smallest version.
Manual version and ECC choices stay fixed. Baseline remains V1/L/Mask 0.
Baseline uses Mask 0. With mask selection enabled, Auto evaluates all eight masks
and chooses the lowest total penalty; ties use the lowest mask number.
You can also select Mask 0 through Mask 7 manually.</p>
<ol>
<li>Open <b>Generate QR</b> and enter a short message or URL.</li>
<li>Check the byte count, version, ECC and available mask setting, then click <b>Generate</b>.</li>
<li>Check the submitted text and result before clicking <b>Save PNG</b>.</li>
<li>Open <b>Read QR</b> to import an existing image and read the text it contains.</li>
<li>Open <b>Statistics</b> to review the local history and its charts.</li>
</ol>
<p>The mask table shows N1 (same-colour runs), N2 (same-colour 2 × 2 blocks),
N3 (finder-like run ratios, including light borders), N4 (dark/light balance), and their total. Lower is better.
An asterisk marks the selected mask. Manual selection also shows all eight scores.</p>
<p>Typing, changing version, ECC, mode or mask, clearing input, saving, and switching pages do not submit a new generation request.</p>

<h2 id="reading"><a name="reading"></a>Reading a QR image</h2>
<p><b>Read QR</b> imports an existing image, locates a QR code inside it and displays
the text that the code contains. The image is decoded locally: nothing is uploaded,
the image file itself is never modified, and a decoded link is never opened automatically.</p>
<ol>
<li>Open <b>Read QR</b> and click <b>Choose image…</b>, or drop a PNG, JPG or BMP file
onto the image area.</li>
<li>The image appears with its detected corners outlined, and the decoded content is
shown as plain, selectable text.</li>
<li>Use <b>Copy text</b> to place the content on the clipboard, or <b>Clear</b> to remove
the image and the content.</li>
</ol>
<table width="100%" cellspacing="0" cellpadding="7" border="1">
<tr><th align="left">Result</th><th align="left">Meaning</th></tr>
<tr><td>Read</td><td>A QR code was found and decoded. The file name, image size,
character and byte counts and the error correction level are listed; when several
codes are present, the first one is displayed.</td></tr>
<tr><td>No QR</td><td>The file is an image, but no QR code was detected in it.
A sharper, straight-on and uncropped picture usually helps.</td></tr>
<tr><td>Error</td><td>The file could not be opened as an image, or the bundled reader
component is missing from this installation.</td></tr>
</table>
<p>Reading is separate from generating. An imported image is never re-encoded, and the
Read QR page does not change the text or the saved PNG on Generate QR. The reader also
searches rotated and inverted images, but heavy blur, glare or a cropped border can still
prevent a match.</p>
<p><b>A decoded QR code is not trustworthy by itself.</b> Anyone can print a code that
points anywhere, so inspect a link and its domain before opening it.</p>

<h2 id="statistics"><a name="statistics"></a>Generation history and statistics</h2>
<p>Every desktop <b>Generate</b> attempt, successful or not, is appended to one local CSV file
and summarized on the <b>Statistics</b> page. The file is written and read with
<b>pandas</b>; it never leaves this computer and is never uploaded.</p>
<table width="100%" cellspacing="0" cellpadding="7" border="1">
<tr><th align="left">Field</th><th align="left">Stored value</th></tr>
<tr><td>Time and request</td><td>The UTC time of the request and its unique request ID.
A repeated request ID is not stored twice.</td></tr>
<tr><td>Input</td><td>The submitted text, its character count and its ISO-8859-1 byte count.</td></tr>
<tr><td>Outcome</td><td>Success or failure, the error code, version and level, the selected mask
and the total penalty score.</td></tr>
</table>
<p>The Statistics page shows the number of submissions, the success rate, the average byte
length, the most frequent mask, a bar chart of the last 14 days, the mask distribution and the
most recent attempts. It only reads the file; <b>Refresh</b> reloads it, and the page also
reloads whenever you open it.</p>
<p><b>The log contains your text.</b> It is stored at
<code>data/usage/generations.csv</code> beside the application code and is excluded from version
control. Delete that file to clear the history; the next generation recreates it. The
command-line interface does not write this log.</p>

<h2 id="model"><a name="model"></a>How information is represented</h2>
<p><b>Text → bytes → bits → error correction → matrix → image</b></p>
<table width="100%" cellspacing="0" cellpadding="7" border="1">
<tr><th align="left">Representation</th><th align="left">What happens</th></tr>
<tr><td>Text and bytes</td><td>The submitted text is converted strictly to ISO-8859-1.
Each supported character occupies one byte.</td></tr>
<tr><td>Byte-mode bitstream</td><td>A 0100 mode indicator, an 8-bit byte count,
and the text bytes are followed by terminator and padding bits/codewords.</td></tr>
<tr><td>Data and correction</td><td>V1/L contains 19 data codewords and 7 Reed–Solomon
error correction codewords: 26 bytes, or 208 bits, in total. Other ECC levels allocate
these codewords differently. V2 has 44 total codewords plus 7 remainder bits.
All supported V1/V2 combinations use one correction block.</td></tr>
<tr><td>Matrix and format</td><td>The bits are placed in a 21 × 21 (V1) or 25 × 25 (V2) matrix around
the reserved patterns. The selected mask (Mask 0 in baseline) is applied to the data area; BCH-protected format
information records the error correction level and mask. V1 has no alignment pattern; V2 adds one at row/column 18 (zero-based).</td></tr>
<tr><td>Image</td><td>0 is white and 1 is black. The image keeps square modules
and a white quiet zone of at least four modules on every side.</td></tr>
</table>

<h2 id="input"><a name="input"></a>Input rules and capacity</h2>
<ul>
<li>Baseline V1/L fits <b>at most 17 bytes</b>. Extended capacity depends on version and ECC; see below.</li>
<li>ASCII and Latin-1 characters such as ¡ and ñ are supported. Chinese text,
emoji and other unsupported characters are rejected; they are not silently replaced.</li>
<li>The application does not trim spaces or truncate a long input. Supported spaces,
tabs and non-breaking spaces are preserved. GUI paragraph breaks are submitted as LF.</li>
<li>Empty input is rejected by this application. Whitespace-only input is allowed
with a warning, because a scanner may display it inconspicuously.</li>
<li>The live byte hint is guidance; the generation service performs the final check.</li>
</ul>
<table width="100%" cellspacing="0" cellpadding="7" border="1">
<tr><th>Version</th><th>L</th><th>M</th><th>Q</th><th>H</th></tr>
<tr><td>V1</td><td>17</td><td>14</td><td>11</td><td>7</td></tr>
<tr><td>V2</td><td>32</td><td>26</td><td>20</td><td>14</td></tr>
</table>
<p>Capacities are input bytes. Higher ECC generally leaves less space for text; it is not a scanning guarantee.
With version and ECC both Auto, 18 bytes uses V2/L. Fixed V1/L rejects 18 bytes;
fixed H rejects 15 bytes even with version Auto. Change the controls yourself to relax a constraint.</p>
<p><b>A line break is different from a space:</b></p>
<table width="100%" cellspacing="0" cellpadding="7" border="1">
<tr><th align="left">Input shown with escapes</th><th align="left">Actual hexadecimal bytes</th></tr>
<tr><td><code>A\nB</code> — press Enter between A and B</td><td><code>41 0A 42</code></td></tr>
<tr><td><code>A B</code> — type an ordinary space</td><td><code>41 20 42</code></td></tr>
</table>
<p>Here <code>\n</code> is notation for an actual LF line break, not instructions
to type a backslash and n. Both examples use three bytes but encode different data.
Automatic visual line wrapping does not insert a line-break byte. A scanner may
display line breaks differently; its display does not redefine the encoded bytes.</p>
<p>The application never switches to UTF-8 or overrides a manual selection.
Only an Auto version may move from V1 to V2 when needed. Versions above 2 are not supported.</p>

<h2 id="integrity"><a name="integrity"></a>Data integrity and error handling</h2>
<ul>
<li>Each Generate action submits a distinct request. The result identifies the
submitted text, request ID, actual settings and completed steps.</li>
<li>Editing creates a draft. An older result is marked <b>Not updated</b>, and saving
is disabled until the draft matches a valid submitted result or is generated again.</li>
<li>Controls are locked while generating. Saving exports the existing image
without generating again.</li>
<li>A failed generation removes the old QR image and disables saving. Input remains
available to correct and retry. Only steps actually completed are reported.</li>
<li>A character-conversion failure has zero completed steps; a capacity failure
after conversion retains its completed byte-conversion step.</li>
<li>A rendering, save, or usage-log error is handled separately from the truth of
whether QR generation succeeded. Internal exception details are not shown in the interface.</li>
</ul>
<p>Input is treated as data, not executed as code. User text is displayed as plain
text rather than interpreted as HTML. Validation reports unsupported data instead
of deleting characters to make an invalid input appear valid.</p>

<h2 id="privacy"><a name="privacy"></a>Privacy and security</h2>
<ul>
<li><b>A QR code is not encryption.</b> Anyone who can view a saved or shared QR
may recover its text. Use non-sensitive content and protect exported files.</li>
<li>Reed–Solomon error correction helps recover data from limited damage. It does
not encrypt the message, authenticate its author or prove that a destination is safe.</li>
<li>Text is processed locally. This application does not automatically open submitted
URLs or check whether the destination is trustworthy.</li>
<li><b>Beware of phishing.</b> Inspect a decoded link and its domain before opening it;
a successfully decoded QR can still point to an unsafe site.</li>
<li>The desktop app records each Generate attempt in
<code>data/usage/generations.csv</code>: time, request ID, submitted text, byte count,
settings and outcome. The file stays local and can be deleted at any time. The command-line
interface does not write this log.</li>
<li>Because the log contains the submitted text, treat it like the QR image itself. Explicit
PNG exports also contain the encoded content.</li>
<li>An imported image is decoded locally and is not copied or uploaded. Decoded
content is displayed as plain text, is never interpreted as HTML, and decoded
links are not opened.</li>
<li>Clear input only clears the draft. It does not delete PNG files already saved;
delete those files yourself when you no longer need them.</li>
</ul>

<h2 id="saving"><a name="saving"></a>Saving and scanning</h2>
<ul>
<li>Save PNG writes a PNG image to a selected, existing folder. The file contains
the QR image, not the surrounding buttons or result labels.</li>
<li>An existing file requires explicit overwrite confirmation. Cancelling is a
normal operation; the current QR remains available.</li>
<li>The full image is staged before publication. A normal encoding or replacement
failure preserves the old destination and lets you retry with the current QR.</li>
<li>Export dimensions can follow the window size. Keep the square modules and
white quiet zone intact; avoid cropping, blurring or stretching the image.</li>
<li>Check the decoded content from both the screen and a saved copy with your phone.
Small images, poor contrast or altered borders can reduce scan reliability.</li>
<li>To confirm what a saved file contains, open it with <b>Read QR</b>; the decoded
text should match the submitted text.</li>
</ul>
<p><a href="#start">Back to the quick start</a></p>
"""


# Keep the existing internal name for callers and tests.
_SectionSelector = RoundedComboBox


class _InformationBrowser(QTextBrowser):
    def loadResource(self, resource_type, name):
        # This document uses inline text/styles only. Never fetch URL or file
        # resources when displaying help, including if content changes later.
        return None


class InformationPanel(QWidget):
    back_to_generate = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("informationPanel")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setMinimumSize(260, 340)
        layout = QVBoxLayout(self)
        margin = TOKENS["space_page"]
        layout.setContentsMargins(margin, margin, margin, 24)
        layout.setSpacing(16)
        header = QBoxLayout(QBoxLayout.LeftToRight)
        self._header = header
        title = QLabel("Information")
        title.setObjectName("pageTitle")
        title.setWordWrap(True)
        header.addWidget(title, stretch=1)
        self.back_button = QPushButton("Back to Generate")
        self.back_button.setObjectName("backToGenerateButton")
        self.back_button.clicked.connect(lambda: self.back_to_generate.emit())
        header.addWidget(self.back_button)
        layout.addLayout(header)
        subtitle = QLabel("How this app handles your text, QR data and saved files.")
        subtitle.setObjectName("subtitle")
        subtitle.setWordWrap(True)
        layout.addWidget(subtitle)
        navigation = QHBoxLayout()
        navigation.addWidget(QLabel("Jump to section"))
        self.section_selector = _SectionSelector()
        self.section_selector.setObjectName("informationSection")
        self.section_selector.setAccessibleName("Information section")
        self.section_selector.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.section_selector.setMinimumContentsLength(10)
        self.section_selector.setToolTip("Choose a section to read")
        for anchor, text in SECTIONS:
            self.section_selector.addItem(text, anchor)
        navigation.addWidget(self.section_selector, stretch=1)
        layout.addLayout(navigation)
        self.browser = _InformationBrowser()
        self.browser.setObjectName("informationContent")
        self.browser.setAccessibleName("Application information")
        self.browser.setReadOnly(True)
        self.browser.setAcceptDrops(False)
        self.browser.setOpenLinks(False)
        self.browser.setOpenExternalLinks(False)
        self.browser.document().setDefaultStyleSheet(information_stylesheet())
        self.browser.setHtml(_CONTENT)
        layout.addWidget(self.browser, stretch=1)
        self.section_selector.currentIndexChanged.connect(self._jump_to_section)
        self.browser.anchorClicked.connect(self._follow_internal_link)

    def minimumSizeHint(self):
        return QSize(260, 340)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, "_header"):
            self._header.setDirection(QBoxLayout.TopToBottom if self.width() < 600 else QBoxLayout.LeftToRight)

    def _jump_to_section(self, index):
        anchor = self.section_selector.itemData(index)
        if anchor in {key for key, _ in SECTIONS}:
            if anchor == "start":
                self.browser.verticalScrollBar().setValue(0)
            else:
                self.browser.scrollToAnchor(anchor)

    def _follow_internal_link(self, url):
        if not url.scheme() and not url.authority() and not url.path() and not url.query():
            anchor = url.fragment()
            index = self.section_selector.findData(anchor)
            if index >= 0:
                self.section_selector.setCurrentIndex(index)
                self._jump_to_section(index)
