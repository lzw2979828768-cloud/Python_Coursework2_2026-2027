"""Record synthetic native-Qt motion frames in a new, caller-selected folder.

Run from the repository: .venv/Scripts/python scripts/preview_navigation_motion.py
Use a fresh --output directory for each run. No user data or desktop capture is
used: only this script's own QR application window is rendered. AI-assisted.
"""

import argparse
import json
import os
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "outputs/navigation-motion")
    parser.add_argument("--platform", choices=("windows", "offscreen"), default="windows")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    os.environ["QT_QPA_PLATFORM"] = args.platform
    from qr_app.presentation.qt_environment import configure_qt_environment
    configure_qt_environment()
    from PyQt5.QtCore import QCoreApplication, QElapsedTimer, QEvent, Qt, QT_VERSION_STR
    from PyQt5.QtTest import QTest
    from PyQt5.QtWidgets import QApplication
    from qr_app.presentation.main_window import MainWindow
    from qr_app.extensions.mask_selector import select_mask
    from qr_app.extensions.version_selector import select_version
    from qr_app.service import QRService

    QApplication.setAttribute(Qt.AA_EnableHighDpiScaling, True)
    QApplication.setAttribute(Qt.AA_UseHighDpiPixmaps, True)
    app = QApplication([])
    window = MainWindow(QRService(version_selector=select_version, mask_selector=select_mask))
    window.resize(1100, 740)
    window.show()
    window.activateWindow()
    QTest.qWait(150)
    panel = window.generation_panel
    panel.text_input.setPlainText("https://example.org")
    panel.generate_button.click()
    QTest.qWait(350)
    result = panel.last_result
    buttons = window.sidebar.buttons
    actions = [
        (400, lambda: QTest.mouseMove(buttons[1], buttons[1].rect().center())),
        (800, lambda: QTest.mouseClick(buttons[1], Qt.LeftButton)),
        (1450, lambda: QTest.mouseClick(buttons[2], Qt.LeftButton)),
        (2100, lambda: QTest.mouseClick(buttons[0], Qt.LeftButton)),
        (2700, lambda: QTest.mouseClick(buttons[2], Qt.LeftButton)),
        (2780, lambda: QTest.mouseClick(buttons[1], Qt.LeftButton)),
        (3400, window.toggle_navigation),
        (3950, window.toggle_navigation),
        (4500, lambda: QTest.mouseClick(buttons[0], Qt.LeftButton)),
    ]
    timings, captures, images = [], [], []
    clock = QElapsedTimer()
    clock.start()
    try:
        for frame in range(125):
            QTest.qWait(max(1, round(frame * 1000 / 24 - clock.elapsed())))
            while actions and clock.elapsed() >= actions[0][0]:
                scheduled, action = actions.pop(0)
                action()
                timings.append({"scheduled_ms": scheduled, "actual_ms": clock.elapsed()})
            app.processEvents()
            started = time.perf_counter()
            pixmap = window.grab()
            elapsed = clock.elapsed()
            # Encode PNGs after the event sequence, so disk/PNG work does not
            # stall animations at high DPR. Preview files use logical width.
            images.append(pixmap.toImage().scaledToWidth(window.width(), Qt.SmoothTransformation))
            captures.append({"frame": frame, "elapsed_ms": elapsed,
                             "capture_ms": round((time.perf_counter() - started) * 1000, 2)})
        assert panel.last_result is result and panel.save_button.isEnabled()
        assert window.tabs.currentIndex() == 0
        assert not window.tabs.overlay.isVisible()
        for frame, image in enumerate(images):
            image.save(str(args.output / f"frame_{frame:03d}.png"))
        report = {"platform": app.platformName(), "qt": QT_VERSION_STR,
                  "dpr": window.devicePixelRatioF(), "size": [window.width(), window.height()],
                  "input": "https://example.org", "result_preserved": True,
                  "actions": timings, "captures": captures}
        (args.output / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
        print(json.dumps({k: v for k, v in report.items() if k != "captures"}, indent=2))
    finally:
        window.close()
        window.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
        app.processEvents()


if __name__ == "__main__":
    main()
