"""Titik masuk Mahakarya3D."""
import os
import sys

if sys.stdout is None:  # mode .exe tanpa konsol
    sys.stdout = open(os.devnull, "w")
if sys.stderr is None:
    sys.stderr = open(os.devnull, "w")

from PySide6.QtGui import QIcon, QSurfaceFormat  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from app import config  # noqa: E402
from app.theme import apply_theme  # noqa: E402
from app.ui import MainWindow  # noqa: E402


def main():
    fmt = QSurfaceFormat()
    fmt.setVersion(3, 3)
    fmt.setProfile(QSurfaceFormat.CoreProfile)
    fmt.setDepthBufferSize(24)
    fmt.setSamples(4)
    fmt.setSwapInterval(1)
    QSurfaceFormat.setDefaultFormat(fmt)  # harus sebelum QApplication dibuat

    app = QApplication(sys.argv)
    app.setApplicationName(config.APP_NAME)
    icon = config.resource_dir() / "assets" / "icon.ico"
    if icon.exists():
        app.setWindowIcon(QIcon(str(icon)))
    apply_theme(app)
    config.ensure_dirs()
    win = MainWindow(config.Settings())
    win.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
