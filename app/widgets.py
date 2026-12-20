"""Widget kecil: panel transfer, tabel file dengan drag-drop, dialog pengaturan."""

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox, QDialog, QFileDialog, QFormLayout, QHBoxLayout, QHeaderView, QLabel, QLineEdit, QListWidget,
    QListWidgetItem, QMessageBox, QProgressBar, QPushButton, QTreeWidget, QTreeWidgetItem, QVBoxLayout,
    QWidget,
)

from . import loader

ICONS = {
    ".glb": "🧊", ".gltf": "🧊", ".obj": "🧊", ".stl": "🧊", ".ply": "🧊", ".fbx": "🧱", ".dae": "🧊",
    ".blend": "🔶", ".png": "🖼️", ".jpg": "🖼️", ".jpeg": "🖼️", ".tga": "🖼️", ".exr": "🌅", ".hdr": "🌅",
    ".zip": "🗜️", ".rar": "🗜️", ".7z": "🗜️", ".psd": "🎨", ".spp": "🎨", ".mp4": "🎞️", ".txt": "📄", ".pdf": "📕",
}


def human_size(n):
    n = float(n)
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            return f"{n:.0f} {unit}" if unit == "B" else f"{n:.1f} {unit}"
        n /= 1024


def icon_for(item):
    if item.is_folder:
        return "📁"
    if item.is_google_doc:
        return "📝"
    return ICONS.get(item.ext, "📄")


def fmt_time(iso):
    return iso[:16].replace("T", "  ") if iso else ""


# ------------------------------------------------------------------ transfer
class JobRow(QWidget):
    def __init__(self, title):
        super().__init__()
        lay = QHBoxLayout(self)
        lay.setContentsMargins(8, 3, 8, 3)
        self.state = QLabel("⏳")
        self.state.setFixedWidth(22)
        self.lbl = QLabel(title)
        self.lbl.setMinimumWidth(240)
        self.bar = QProgressBar()
        self.bar.setRange(0, 1000)
        self.bar.setTextVisible(False)
        self.bar.setFixedHeight(8)
        lay.addWidget(self.state)
        lay.addWidget(self.lbl, 2)
        lay.addWidget(self.bar, 3)
        self.finished = False

    def set_progress(self, f):
        self.bar.setValue(int(max(0.0, min(1.0, f)) * 1000))

    def done(self):
        self.finished = True
        self.bar.setValue(1000)
        self.state.setText("✔")

    def fail(self, msg):
        self.finished = True
        self.state.setText("✘")
        self.lbl.setText(f"{self.lbl.text()} — {msg}")
        self.lbl.setToolTip(msg)
        self.lbl.setStyleSheet("color:#ff9a9a")


class JobPanel(QWidget):
    def __init__(self):
        super().__init__()
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        head = QHBoxLayout()
        t = QLabel("TRANSFER")
        t.setObjectName("section")
        self.clear_btn = QPushButton("Bersihkan yang selesai")
        self.clear_btn.setStyleSheet("padding:3px 10px;")
        self.clear_btn.clicked.connect(self.clear_finished)
        head.addWidget(t)
        head.addStretch()
        head.addWidget(self.clear_btn)
        lay.addLayout(head)
        self.list = QListWidget()
        lay.addWidget(self.list)
        self.rows = []

    def add(self, title) -> JobRow:
        row = JobRow(title)
        it = QListWidgetItem()
        it.setSizeHint(QSize(0, 34))
        self.list.insertItem(0, it)
        self.list.setItemWidget(it, row)
        self.rows.append((it, row))
        return row

    def clear_finished(self):
        keep = []
        for it, row in self.rows:
            if row.finished:
                self.list.takeItem(self.list.row(it))
            else:
                keep.append((it, row))
        self.rows = keep


# --------------------------------------------------------------- tabel file
class FileRow(QTreeWidgetItem):
    def __init__(self, item):
        size = "" if item.is_folder else human_size(item.size)
        super().__init__([f"{icon_for(item)}  {item.name}", size, fmt_time(item.modified)])
        self.item = item
        self.setTextAlignment(1, Qt.AlignRight | Qt.AlignVCenter)

    def __lt__(self, other):
        col = self.treeWidget().sortColumn()
        a, b = self.item, other.item
        if a.is_folder != b.is_folder:
            return a.is_folder
        if col == 1:
            return a.size < b.size
        if col == 2:
            return a.modified < b.modified
        return a.name.lower() < b.name.lower()


class FileTable(QTreeWidget):
    paths_dropped = Signal(list)

    def __init__(self):
        super().__init__()
        self.setHeaderLabels(["Nama", "Ukuran", "Diubah"])
        self.setRootIsDecorated(False)
        self.setSelectionMode(QTreeWidget.ExtendedSelection)
        self.setAcceptDrops(True)
        self.setSortingEnabled(True)
        self.sortByColumn(0, Qt.AscendingOrder)
        self.setUniformRowHeights(True)
        self.setAlternatingRowColors(True)
        h = self.header()
        h.setStretchLastSection(False)
        h.setSectionResizeMode(0, QHeaderView.Stretch)
        h.setSectionResizeMode(1, QHeaderView.Fixed)
        h.setSectionResizeMode(2, QHeaderView.Fixed)
        h.resizeSection(1, 84)
        h.resizeSection(2, 132)

    def selected_items(self):
        return [r.item for r in self.selectedItems() if isinstance(r, FileRow)]

    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls():
            e.acceptProposedAction()

    def dragMoveEvent(self, e):
        if e.mimeData().hasUrls():
            e.acceptProposedAction()

    def dropEvent(self, e):
        paths = [u.toLocalFile() for u in e.mimeData().urls() if u.isLocalFile()]
        if paths:
            e.acceptProposedAction()
            self.paths_dropped.emit(paths)


# ---------------------------------------------------------------- pengaturan
class SettingsDialog(QDialog):
    def __init__(self, settings, current_folder, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Pengaturan")
        self.setMinimumWidth(560)
        self.s = settings
        self.current_folder = current_folder  # (id, nama) folder Drive yang sedang dibuka
        self.logout_requested = False
        self.clear_cache_requested = False
        self.root_reset = False
        self.dest = (settings.get("sync_dest_id"), settings.get("sync_dest_name"))

        form = QFormLayout()
        self.email = QLineEdit(settings.get("email"))
        form.addRow("Akun Google (Gmail)", self.email)

        self.blender = QLineEdit(settings.get("blender_path"))
        b1 = QPushButton("Cari…")
        b1.clicked.connect(self._pick_blender)
        b2 = QPushButton("Deteksi otomatis")
        b2.clicked.connect(lambda: self.blender.setText(loader.find_blender()))
        row = QHBoxLayout()
        row.addWidget(self.blender, 1)
        row.addWidget(b1)
        row.addWidget(b2)
        form.addRow("Lokasi Blender (untuk .blend/.fbx)", row)
        self.autosave = QCheckBox("Auto-save Blender tiap 30 detik (supaya langsung terkirim ke Drive)")
        self.autosave.setChecked(bool(settings.get("blender_autosave")))
        form.addRow(self.autosave)

        self.sync_on = QCheckBox("Aktifkan backup otomatis folder lokal ke Google Drive")
        self.sync_on.setChecked(bool(settings.get("sync_enabled")))
        form.addRow(self.sync_on)
        self.sync_dir = QLineEdit(settings.get("sync_dir"))
        b3 = QPushButton("Pilih folder…")
        b3.clicked.connect(self._pick_sync_dir)
        row2 = QHBoxLayout()
        row2.addWidget(self.sync_dir, 1)
        row2.addWidget(b3)
        form.addRow("Folder lokal dipantau", row2)
        self.dest_lbl = QLabel(self._dest_text())
        b4 = QPushButton("Pakai folder Drive yang sedang dibuka")
        b4.clicked.connect(self._use_current)
        row3 = QHBoxLayout()
        row3.addWidget(self.dest_lbl, 1)
        row3.addWidget(b4)
        form.addRow("Tujuan di Drive", row3)

        self.root_lbl = QLabel(f"{settings.get('root_name')}")
        b5 = QPushButton("Kembalikan ke My Drive")
        b5.clicked.connect(self._reset_root)
        row4 = QHBoxLayout()
        row4.addWidget(self.root_lbl, 1)
        row4.addWidget(b5)
        form.addRow("Folder utama", row4)

        b6 = QPushButton("Hapus cache pratinjau")
        b6.clicked.connect(self._clear_cache)
        b7 = QPushButton("Keluar dari akun Google")
        b7.clicked.connect(self._logout)
        row5 = QHBoxLayout()
        row5.addWidget(b6)
        row5.addWidget(b7)
        row5.addStretch()
        form.addRow("Lainnya", row5)

        ok = QPushButton("Simpan")
        ok.setObjectName("primary")
        ok.clicked.connect(self._save)
        cancel = QPushButton("Batal")
        cancel.clicked.connect(self.reject)
        btns = QHBoxLayout()
        btns.addStretch()
        btns.addWidget(cancel)
        btns.addWidget(ok)

        lay = QVBoxLayout(self)
        lay.addLayout(form)
        lay.addSpacing(10)
        lay.addLayout(btns)

    def _dest_text(self):
        return self.dest[1] or "(belum dipilih)"

    def _pick_blender(self):
        p, _ = QFileDialog.getOpenFileName(self, "Pilih blender.exe", "", "Blender (blender*);;Semua file (*)")
        if p:
            self.blender.setText(p)

    def _pick_sync_dir(self):
        p = QFileDialog.getExistingDirectory(self, "Pilih folder kerja Blender", self.sync_dir.text())
        if p:
            self.sync_dir.setText(p)

    def _use_current(self):
        self.dest = self.current_folder
        self.dest_lbl.setText(self._dest_text())

    def _reset_root(self):
        self.root_reset = True
        self.root_lbl.setText("My Drive")

    def _clear_cache(self):
        self.clear_cache_requested = True
        QMessageBox.information(self, "Cache", "Cache akan dihapus saat pengaturan disimpan.")

    def _logout(self):
        if QMessageBox.question(self, "Keluar", "Keluar dari akun Google?") == QMessageBox.Yes:
            self.logout_requested = True
            self._save()

    def _save(self):
        if self.sync_on.isChecked() and not (self.sync_dir.text().strip() and self.dest[0]):
            QMessageBox.warning(self, "Backup otomatis", "Pilih folder lokal dan tujuan Drive dulu.")
            return
        self.s.set(
            email=self.email.text().strip(), blender_path=self.blender.text().strip(),
            blender_autosave=self.autosave.isChecked(),
            sync_enabled=self.sync_on.isChecked(), sync_dir=self.sync_dir.text().strip(),
            sync_dest_id=self.dest[0] or "", sync_dest_name=self.dest[1] or "",
        )
        if self.root_reset:
            self.s.set(root_id="root", root_name="My Drive")
        self.accept()
