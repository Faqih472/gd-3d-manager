"""Jendela utama Mahakarya3D."""
import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

from PySide6.QtCore import QUrl, Qt, QTimer
from PySide6.QtGui import QAction, QBrush, QColor, QDesktopServices, QPalette
from PySide6.QtWidgets import (
    QCheckBox, QFileDialog, QFrame, QHBoxLayout, QInputDialog, QLabel, QLineEdit, QMainWindow, QMenu,
    QMessageBox, QPushButton, QSizePolicy, QSplitter, QStackedWidget, QToolBar, QToolButton, QTreeWidget,
    QTreeWidgetItem, QVBoxLayout, QWidget,
)

from . import config, drive, loader, sync
from .bg import TRANSFER_POOL, run_bg
from .widgets import FileRow, FileTable, JobPanel, SettingsDialog, human_size

PLACEHOLDER = "…"
NO_GL = bool(os.environ.get("MAHAKARYA_NO_GL"))


class MainWindow(QMainWindow):
    def __init__(self, settings: config.Settings):
        super().__init__()
        self.s = settings
        self.client = None
        self.path = []               # [(id, nama), ...] dari folder utama sampai folder aktif
        self._nav_gen = 0
        self._pv_gen = 0
        self._sync_busy = False
        self._tree_nodes = {}        # folder id -> QTreeWidgetItem
        self._blender_procs = []
        self._last_sig = None
        self.setWindowTitle(f"{config.APP_NAME} — Gudang Aset 3D")
        self.resize(1480, 880)

        self.stack = QStackedWidget()
        self.setCentralWidget(self.stack)
        self.stack.addWidget(self._build_login())
        self.stack.addWidget(self._build_main())
        self.statusBar().showMessage("Siap")
        self.live_lbl = QLabel("⚪ Offline")
        self.live_lbl.setStyleSheet("padding:0 10px;")
        self.statusBar().addPermanentWidget(self.live_lbl)

        self.sync_timer = QTimer(self)          # backup/sinkron realtime folder kerja -> Drive
        self.sync_timer.timeout.connect(self._sync_tick)
        self.sync_timer.start(3000)
        self.live_timer = QTimer(self)          # segarkan daftar Drive otomatis
        self.live_timer.timeout.connect(self._live_refresh)
        self.live_timer.start(30000)
        self.blender_timer = QTimer(self)       # pantau proses Blender yang dibuka dari aplikasi
        self.blender_timer.timeout.connect(self._check_blender)
        self.blender_timer.start(2000)

        QTimer.singleShot(0, self._auto_login)

    # ================================================================ login
    def _build_login(self):
        page = QWidget()
        page.setObjectName("root")
        outer = QVBoxLayout(page)
        outer.addStretch()
        card = QFrame()
        card.setObjectName("card")
        card.setFixedWidth(560)
        lay = QVBoxLayout(card)
        lay.setContentsMargins(36, 34, 36, 34)
        lay.setSpacing(12)
        t = QLabel("🧊  Mahakarya3D")
        t.setObjectName("title")
        sub = QLabel("Gudang aset 3D profesional. Semua tersimpan di Google Drive kamu —\n"
                     "lihat, upload, dan download langsung dari sini.")
        sub.setObjectName("sub")
        lay.addWidget(t)
        lay.addWidget(sub)
        lay.addSpacing(8)
        self.step1 = QLabel()
        self.step1.setWordWrap(True)
        lay.addWidget(self.step1)
        self.btn_pick = QPushButton("1.  Pilih file credentials.json")
        self.btn_pick.clicked.connect(self.pick_credentials)
        lay.addWidget(self.btn_pick)
        self.btn_login = QPushButton("2.  Masuk dengan Google")
        self.btn_login.setObjectName("primary")
        self.btn_login.clicked.connect(self.do_login)
        lay.addWidget(self.btn_login)
        self.login_msg = QLabel("")
        self.login_msg.setObjectName("sub")
        self.login_msg.setWordWrap(True)
        lay.addWidget(self.login_msg)
        row = QHBoxLayout()
        row.addStretch()
        row.addWidget(card)
        row.addStretch()
        outer.addLayout(row)
        outer.addStretch()
        self._refresh_login_page()
        return page

    def _refresh_login_page(self):
        has = config.CLIENT_FILE.exists()
        self.step1.setText(
            "✔  credentials.json sudah terpasang." if has else
            "Belum ada <b>credentials.json</b> dari Google Cloud. Ikuti panduan di README "
            "(bagian <i>Setup Google Drive</i>), lalu pilih filenya di sini. Cukup sekali.")
        self.btn_login.setEnabled(has)

    def pick_credentials(self):
        p, _ = QFileDialog.getOpenFileName(self, "Pilih credentials.json", "", "JSON (*.json)")
        if not p:
            return
        try:
            data = json.loads(Path(p).read_text(encoding="utf-8"))
            if "installed" not in data:
                raise ValueError("Bukan kredensial tipe 'Desktop app'.")
        except Exception as e:
            QMessageBox.warning(self, "File tidak valid", f"{e}\n\nBuat OAuth client ID bertipe Desktop app.")
            return
        config.ensure_dirs()
        shutil.copyfile(p, config.CLIENT_FILE)
        self._refresh_login_page()

    def _auto_login(self):
        if config.adopt_bundled_credentials():
            self._refresh_login_page()
        creds = drive.load_credentials()
        if creds:
            self._connect(creds)

    def do_login(self):
        self.btn_login.setEnabled(False)
        self.login_msg.setText("Browser akan terbuka. Pilih akun Google, lalu izinkan akses…")
        email = self.s.get("email")
        run_bg(
            lambda rep: drive.login_interactive(email),
            on_done=self._connect,
            on_fail=self._login_failed,
        )

    def _login_failed(self, msg):
        self.btn_login.setEnabled(True)
        self.login_msg.setText(f"Login gagal: {msg}")

    def _connect(self, creds):
        self.client = drive.DriveClient(creds)
        self.stack.setCurrentIndex(1)
        run_bg(lambda rep: self.client.whoami(), on_done=lambda r: self.account_lbl.setText(f"👤 {r[0]}"),
               on_fail=lambda m: self.statusBar().showMessage(f"Gagal membaca akun: {m}"))
        self._reset_tree()
        self._set_live("online")
        self._ensure_workspace()
        self.statusBar().showMessage("Terhubung ke Google Drive")

    # ================================================================= main
    def _build_main(self):
        page = QWidget()
        page.setObjectName("root")
        v = QVBoxLayout(page)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(0)

        tb = QToolBar()
        tb.setMovable(False)
        tb.setToolButtonStyle(Qt.ToolButtonTextOnly)
        for text, fn in [
            ("⬆  Upload File", self.upload_files), ("📁  Upload Folder", self.upload_folder),
            ("⬇  Download", self.download_selected), ("＋  Folder Baru", self.new_folder),
            ("↻  Segarkan", self.refresh),
        ]:
            a = QAction(text, self)
            a.triggered.connect(fn)
            tb.addAction(a)
        tb.addSeparator()
        self.btn_blender = QToolButton()
        self.btn_blender.setText("🟠  Mulai Blender")
        self.btn_blender.setToolTip("Buka Blender. Setiap Ctrl+S di Blender otomatis terkirim ke Google Drive.")
        self.btn_blender.setPopupMode(QToolButton.MenuButtonPopup)
        bm = QMenu(self.btn_blender)
        bm.addAction("Buka Blender", self.start_blender)
        bm.addAction("＋  Project baru…", self.new_blender_project)
        bm.addAction("📂  Buka project dari workspace…", self.open_workspace_blend)
        bm.addAction("✏  Edit file .blend yang dipilih di daftar", self.edit_selected_in_blender)
        self.btn_blender.setMenu(bm)
        self.btn_blender.clicked.connect(lambda: self.start_blender())
        tb.addWidget(self.btn_blender)
        a = QAction("📂  Folder Kerja", self)
        a.triggered.connect(self.open_workspace_folder)
        tb.addAction(a)
        spacer = QWidget()
        spacer.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        tb.addWidget(spacer)
        self.search = QLineEdit()
        self.search.setPlaceholderText("🔍  Cari di Drive…  (Enter)")
        self.search.setFixedWidth(280)
        self.search.returnPressed.connect(self.do_search)
        tb.addWidget(self.search)
        self.account_lbl = QLabel("")
        self.account_lbl.setStyleSheet("color:#8a91a6;padding:0 10px;")
        tb.addWidget(self.account_lbl)
        a = QAction("⚙", self)
        a.triggered.connect(self.open_settings)
        tb.addAction(a)
        v.addWidget(tb)

        # kiri: pohon folder
        self.tree = QTreeWidget()
        self.tree.setHeaderHidden(True)
        self.tree.itemExpanded.connect(self._tree_expanded)
        self.tree.itemClicked.connect(self._tree_clicked)
        self.tree.setContextMenuPolicy(Qt.CustomContextMenu)
        self.tree.customContextMenuRequested.connect(self._tree_menu)
        self.chk_hidden = QCheckBox("Tampilkan folder tersembunyi")
        self.chk_hidden.toggled.connect(self._toggle_hidden_view)
        left = QWidget()
        ll = QVBoxLayout(left)
        ll.setContentsMargins(0, 0, 0, 0)
        ll.setSpacing(4)
        ll.addWidget(self.tree, 1)
        ll.addWidget(self.chk_hidden)

        # tengah: breadcrumb + tabel
        mid = QWidget()
        ml = QVBoxLayout(mid)
        ml.setContentsMargins(0, 0, 0, 0)
        self.crumbs = QLabel("")
        pal = self.crumbs.palette()
        pal.setColor(QPalette.Link, QColor("#9aa8ff"))
        pal.setColor(QPalette.LinkVisited, QColor("#9aa8ff"))
        self.crumbs.setPalette(pal)
        self.crumbs.setObjectName("crumbs")
        self.crumbs.linkActivated.connect(self._crumb_clicked)
        self.table = FileTable()
        self.table.itemClicked.connect(self._row_clicked)
        self.table.itemDoubleClicked.connect(self._row_double)
        self.table.paths_dropped.connect(self.upload_paths)
        self.table.setContextMenuPolicy(Qt.CustomContextMenu)
        self.table.customContextMenuRequested.connect(self._context_menu)
        ml.addWidget(self.crumbs)
        ml.addWidget(self.table)

        # kanan: viewer
        right = QWidget()
        rl = QVBoxLayout(right)
        rl.setContentsMargins(0, 0, 0, 0)
        bar = QHBoxLayout()
        self.chk_wire = QCheckBox("Wireframe")
        self.chk_grid = QCheckBox("Grid")
        self.chk_grid.setChecked(True)
        b_frame = QPushButton("Fokus (F)")
        b_reset = QPushButton("Reset kamera")
        b_tex = QPushButton("🖼  Load Texture")
        b_tex.setToolTip("Pasang gambar tekstur secara manual ke model yang sedang dipratinjau")
        b_tex.clicked.connect(self.load_texture)
        for b in (b_tex, b_frame, b_reset):
            b.setStyleSheet("padding:4px 12px;")
        bar.addWidget(self.chk_wire)
        bar.addWidget(self.chk_grid)
        bar.addStretch()
        bar.addWidget(b_tex)
        bar.addWidget(b_frame)
        bar.addWidget(b_reset)
        rl.addLayout(bar)
        if NO_GL:
            self.viewport = _FakeViewport()
        else:
            from .viewport import Viewport
            self.viewport = Viewport()
        self.viewport.setMinimumSize(400, 300)
        rl.addWidget(self.viewport, 1)
        self.chk_wire.toggled.connect(self.viewport.set_wireframe)
        self.chk_grid.toggled.connect(self.viewport.set_grid)
        b_frame.clicked.connect(self.viewport.frame_model)
        b_reset.clicked.connect(self.viewport.reset_camera)

        top = QSplitter(Qt.Horizontal)
        top.addWidget(left)
        top.addWidget(mid)
        top.addWidget(right)
        top.setSizes([240, 470, 770])
        top.setChildrenCollapsible(False)

        self.jobs = JobPanel()
        vs = QSplitter(Qt.Vertical)
        vs.addWidget(top)
        vs.addWidget(self.jobs)
        vs.setSizes([720, 110])
        wrap = QWidget()
        wl = QVBoxLayout(wrap)
        wl.setContentsMargins(10, 8, 10, 8)
        wl.addWidget(vs)
        v.addWidget(wrap, 1)
        return page

    # ============================================================ pohon folder
    def _reset_tree(self, navigate=True):
        self.tree.clear()
        self._tree_nodes.clear()
        rid, rname = self.s.get("root_id"), self.s.get("root_name")
        root = QTreeWidgetItem([f"☁  {rname}"])
        root.setData(0, Qt.UserRole, [(rid, rname)])
        root.addChild(QTreeWidgetItem([PLACEHOLDER]))
        self.tree.addTopLevelItem(root)
        self._tree_nodes[rid] = root
        root.setExpanded(True)
        self.tree.setCurrentItem(root)
        if navigate:
            self.navigate([(rid, rname)])

    def _tree_expanded(self, node):
        if node.childCount() == 1 and node.child(0).text(0) == PLACEHOLDER:
            self._load_tree_children(node)

    def _load_tree_children(self, node):
        path = node.data(0, Qt.UserRole)
        fid = path[-1][0]

        def done(items):
            if self._tree_nodes.get(fid) is not node:  # pohon sudah dibangun ulang -> abaikan hasil lama
                return
            node.takeChildren()
            hidden, show = self._hidden(), self.chk_hidden.isChecked()
            for it in items:
                is_h = it.id in hidden
                if is_h and not show:
                    continue
                child = QTreeWidgetItem([("🙈  " if is_h else "📁  ") + it.name])
                if is_h:
                    child.setForeground(0, QBrush(QColor("#6b7280")))
                child.setData(0, Qt.UserRole, path + [(it.id, it.name)])
                child.addChild(QTreeWidgetItem([PLACEHOLDER]))
                node.addChild(child)
                self._tree_nodes[it.id] = child

        run_bg(lambda rep: self.client.list_children(fid, folders_only=True), on_done=done,
               on_fail=lambda m: self.statusBar().showMessage(f"Gagal memuat folder: {m}"))

    def _tree_clicked(self, node, _col):
        path = node.data(0, Qt.UserRole)
        if path:
            self.navigate(path)

    def _tree_reload(self, folder_id):
        node = self._tree_nodes.get(folder_id)
        if node is not None and not (node.childCount() == 1 and node.child(0).text(0) == PLACEHOLDER):
            self._load_tree_children(node)

    # ================================================================ navigasi
    def navigate(self, path):
        self.path = list(path)
        self._render_crumbs()
        self._nav_gen += 1
        gen, fid = self._nav_gen, path[-1][0]
        self.statusBar().showMessage("Memuat folder…")

        def done(items):
            if gen == self._nav_gen:
                self._fill_table(items)
                self.statusBar().showMessage(f"{len(items)} item")

        run_bg(lambda rep: self.client.list_children(fid), on_done=done,
               on_fail=lambda m: self.statusBar().showMessage(f"Gagal memuat: {m}"))

    def refresh(self):
        if self.path:
            self.navigate(self.path)
            self._tree_reload(self.path[-1][0])

    def _render_crumbs(self):
        parts = []
        for i, (_id, name) in enumerate(self.path):
            parts.append(name if i == len(self.path) - 1 else f'<a href="{i}">{name}</a>')
        self.crumbs.setText("  ›  ".join(parts))

    def _crumb_clicked(self, href):
        self.navigate(self.path[: int(href) + 1])

    def _fill_table(self, items, title=None):
        if not title:  # bukan hasil pencarian -> sembunyikan folder yang disembunyikan
            hidden = self._hidden()
            if hidden and not self.chk_hidden.isChecked():
                items = [i for i in items if not (i.is_folder and i.id in hidden)]
            self._last_sig = self._sig(items)
        self.table.setSortingEnabled(False)
        self.table.clear()
        for it in items:
            self.table.addTopLevelItem(FileRow(it))
        self.table.setSortingEnabled(True)
        if title:
            self.crumbs.setText(title)

    # ================================================================ interaksi
    def _row_clicked(self, row, _col):
        sel = self.table.selected_items()
        if len(sel) == 1 and sel[0].ext in config.MODEL_EXT and not sel[0].is_folder:
            self.preview(sel[0], force=False)

    def _row_double(self, row, _col):
        it = row.item
        if it.is_folder:
            base = self.path if not self.crumbs.text().startswith("Hasil") else self.path[:1]
            self.search.clear()
            self.navigate(base + [(it.id, it.name)])
        elif it.ext in config.MODEL_EXT:
            self.preview(it, force=True)

    def _context_menu(self, pos):
        sel = self.table.selected_items()
        m = QMenu(self)
        if sel:
            it = sel[0]
            if it.is_folder:
                m.addAction("Buka", lambda: self._row_double(self.table.selectedItems()[0], 0))
                if self.path and not self.crumbs.text().startswith("Hasil"):
                    if it.id in self._hidden():
                        m.addAction("👁  Tampilkan kembali folder", lambda: self._set_hidden(it.id, it.name, False, self.path[-1][0]))
                    else:
                        m.addAction("🙈  Sembunyikan folder", lambda: self._set_hidden(it.id, it.name, True, self.path[-1][0]))
            elif it.ext in config.MODEL_EXT:
                m.addAction("Pratinjau 3D", lambda: self.preview(it, force=True))
                if it.ext == ".blend":
                    m.addAction("🟠  Edit di Blender", self.edit_selected_in_blender)
            m.addAction("⬇  Download…", self.download_selected)
            m.addSeparator()
            m.addAction("Ganti nama…", lambda: self.rename_item(it))
            m.addAction("Hapus (ke Sampah Drive)", lambda: self.delete_items(sel))
            if it.is_folder:
                m.addSeparator()
                m.addAction("Jadikan folder utama", lambda: self.set_root(it))
            m.addSeparator()
        m.addAction("＋  Folder baru…", self.new_folder)
        m.addAction("⬆  Upload file…", self.upload_files)
        m.exec(self.table.viewport().mapToGlobal(pos))

    def set_root(self, it):
        self.s.set(root_id=it.id, root_name=it.name)
        self._reset_tree()

    # ============================================================== pratinjau
    def preview(self, it, force):
        if it.ext in config.BLENDER_EXT:
            if not self._get_blender():
                self.viewport.set_message("Pratinjau .blend/.fbx butuh Blender.\nKlik file lagi lalu pilih blender.exe.")
                return
        if not force and it.size > config.AUTO_PREVIEW_MAX_MB * 1024 * 1024:
            self.viewport.set_message(f"File besar ({human_size(it.size)}). Klik dobel untuk pratinjau.")
            return
        self._pv_gen += 1
        gen = self._pv_gen
        self.viewport.set_message(f"Memuat {it.name}…")
        blender_exe = self.s.get("blender_path")
        client = self.client

        def work(report):
            path = client.fetch_for_preview(it, report)
            if it.ext in config.BLENDER_EXT:
                key = hashlib.md5(f"{it.id}{it.modified}".encode()).hexdigest()[:12]
                out = config.CACHE_DIR / "glb" / f"{key}.glb"
                if not out.exists():
                    loader.convert_with_blender(blender_exe, path, out)
                path = out
            return loader.load_model(path)

        def done(model):
            if gen == self._pv_gen:
                self.viewport.show_model(model)
                self.statusBar().showMessage(f"{model.name} dimuat")

        def fail(msg):
            if gen == self._pv_gen:
                self.viewport.show_model(None)
                self.viewport.set_message(f"Gagal memuat model:\n{msg[:300]}")

        def progress(f):
            if gen == self._pv_gen:
                self.viewport.set_message(f"Memuat {it.name}… {int(f * 100)}%")

        run_bg(work, on_done=done, on_fail=fail, on_progress=progress)

    def load_texture(self):
        model = getattr(self.viewport, "model", None)
        if model is None:
            QMessageBox.information(self, "Load Texture", "Pilih dan pratinjau model 3D dulu.")
            return
        paths, _ = QFileDialog.getOpenFileNames(
            self, "Pilih gambar tekstur (boleh lebih dari satu)", "",
            "Gambar (*.png *.jpg *.jpeg *.tga *.bmp *.webp *.tif *.tiff);;Semua file (*)")
        if not paths:
            return
        n, msg = loader.apply_textures(model, paths)
        self.statusBar().showMessage(msg)
        if n:
            self.viewport.refresh_model()
        else:
            QMessageBox.warning(self, "Load Texture", msg)

    # ========================================================== folder tersembunyi
    def _hidden(self):
        return dict(self.s.get("hidden_folders") or {})

    @staticmethod
    def _sig(items):
        return tuple((i.id, i.name, i.size, i.modified) for i in items)

    def _set_hidden(self, fid, name, hide, parent_id):
        h = self._hidden()
        if hide:
            h[fid] = name
        else:
            h.pop(fid, None)
        self.s.set(hidden_folders=h)
        self._tree_reload(parent_id)
        ids = [p[0] for p in self.path]
        if hide and fid in ids and not self.chk_hidden.isChecked():
            self.navigate(self.path[: ids.index(fid)] or self.path[:1])
        else:
            self.navigate(self.path)

    def _tree_menu(self, pos):
        node = self.tree.itemAt(pos)
        path = node.data(0, Qt.UserRole) if node else None
        if not path or len(path) < 2:  # folder utama tidak bisa disembunyikan
            return
        fid, name = path[-1]
        parent = path[-2][0]
        m = QMenu(self)
        if fid in self._hidden():
            m.addAction("👁  Tampilkan kembali folder ini", lambda: self._set_hidden(fid, name, False, parent))
        else:
            m.addAction("🙈  Sembunyikan folder ini", lambda: self._set_hidden(fid, name, True, parent))
        m.exec(self.tree.viewport().mapToGlobal(pos))

    def _toggle_hidden_view(self, _on):
        if not self.client:
            return
        self._reset_tree(navigate=False)
        if self.path:
            self.navigate(self.path)

    # ============================================================ blender penuh
    def _get_blender(self):
        exe = self.s.get("blender_path")
        if not exe or not os.path.exists(exe):
            exe = loader.find_blender()
        if not exe or not os.path.exists(exe):
            QMessageBox.information(
                self, "Blender belum diatur",
                "Butuh Blender terpasang di komputer.\n\n"
                "Klik OK, lalu pilih file blender.exe\n"
                "(biasanya di C:\\Program Files\\Blender Foundation\\Blender 4.x\\blender.exe).")
            exe, _ = QFileDialog.getOpenFileName(
                self, "Pilih blender.exe", r"C:\Program Files\Blender Foundation",
                "Blender (blender.exe);;Semua file (*)")
            if not exe:
                return ""
        self.s.set(blender_path=exe)
        return exe

    def _workspace(self):
        d = Path(self.s.get("sync_dir") or config.WORKSPACE_DIR)
        d.mkdir(parents=True, exist_ok=True)
        return d

    def _ensure_workspace(self):
        """Pertama kali login: buat folder kerja lokal + folder 'Mahakarya3D' di Drive, sinkron aktif otomatis."""
        if self.s.get("sync_dir") and self.s.get("sync_dest_id"):
            self.s.set(sync_enabled=True)
            return
        local = config.WORKSPACE_DIR
        local.mkdir(parents=True, exist_ok=True)
        client = self.client

        def done(folder):
            self.s.set(sync_enabled=True, sync_dir=str(local), sync_dest_id=folder.id, sync_dest_name=folder.name)
            self.statusBar().showMessage(f"Folder kerja siap: {local}  ⇄  Drive/{folder.name}")
            self.refresh()

        run_bg(lambda rep: client.ensure_folder(config.DRIVE_WORKSPACE_NAME, "root"), on_done=done,
               on_fail=lambda m: self.statusBar().showMessage(f"Gagal menyiapkan folder kerja: {m[:120]}"))

    def start_blender(self, blend=None, new_project=None):
        exe = self._get_blender()
        if not exe:
            return
        ws = self._workspace()
        script = str(loader.SCRIPT_LIVE)
        if new_project:
            cmd = [exe, "--python", script, "--", str(new_project)]
        elif blend:
            cmd = [exe, str(blend), "--python", script]
        else:
            cmd = [exe, "--python", script]
        env = dict(os.environ, MAHAKARYA_AUTOSAVE="30" if self.s.get("blender_autosave") else "0")
        try:
            proc = subprocess.Popen(cmd, cwd=str(ws), env=env)
        except OSError as e:
            QMessageBox.warning(self, "Blender gagal dibuka", str(e))
            return
        self._blender_procs.append(proc)
        self.statusBar().showMessage("Blender dibuka. Simpan (Ctrl+S) atau tunggu auto-save: otomatis terkirim ke Google Drive.")

    def new_blender_project(self):
        name, ok = QInputDialog.getText(self, "Project Blender baru", "Nama project:")
        safe = "".join(c for c in name if c not in '\\/:*?"<>|').strip() if ok else ""
        if not safe:
            return
        folder = self._workspace() / safe
        target = folder / f"{safe}.blend"
        folder.mkdir(parents=True, exist_ok=True)
        if target.exists():
            self.start_blender(blend=target)
        else:
            self.start_blender(new_project=target)

    def open_workspace_blend(self):
        p, _ = QFileDialog.getOpenFileName(self, "Pilih project .blend", str(self._workspace()), "Blender (*.blend)")
        if p:
            self.start_blender(blend=p)

    def edit_selected_in_blender(self):
        sel = self.table.selected_items()
        it = sel[0] if sel else None
        if not it or it.is_folder or it.ext != ".blend":
            QMessageBox.information(self, "Edit di Blender", "Klik satu file .blend di daftar dulu.")
            return
        ws, dest = self._workspace(), self.s.get("sync_dest_id")
        ids, names = [p[0] for p in self.path], [p[1] for p in self.path]
        if dest and dest in ids:
            local_dir = ws.joinpath(*names[ids.index(dest) + 1:])
        else:
            local_dir = ws / "Dari Drive"
        local_dir.mkdir(parents=True, exist_ok=True)
        target = local_dir / it.name
        client = self.client

        def work(report):
            if not target.exists():
                client.download_file(it, target, report)
                sync.mark_synced(ws, dest, target)
            return str(target)

        self.statusBar().showMessage(f"Menyiapkan {it.name}…")
        run_bg(work, on_done=lambda p: self.start_blender(blend=p),
               on_fail=lambda m: QMessageBox.warning(self, "Gagal", m))

    def open_workspace_folder(self):
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(self._workspace())))

    def _check_blender(self):
        alive = [p for p in self._blender_procs if p.poll() is None]
        if len(alive) != len(self._blender_procs):
            self._blender_procs = alive
            QTimer.singleShot(3000, self._sync_tick)  # Blender ditutup -> kirim sisa perubahan

    # ============================================================ status live
    def _set_live(self, state):
        self.live_lbl.setText({
            "online": "🟢 Online · sinkron realtime",
            "sync": "🔄 Menyinkronkan ke Drive…",
        }.get(state, "⚪ Offline"))

    def _live_refresh(self):
        """Segarkan daftar folder aktif bila ada perubahan di Drive (tanpa mengganggu pilihan)."""
        if not self.client or not self.path or self._sync_busy or self.crumbs.text().startswith("Hasil"):
            return
        fid, gen = self.path[-1][0], self._nav_gen

        def done(items):
            if gen != self._nav_gen:
                return
            hidden = self._hidden()
            if hidden and not self.chk_hidden.isChecked():
                items = [i for i in items if not (i.is_folder and i.id in hidden)]
            if self._sig(items) != self._last_sig:
                self._fill_table(items)
                self.statusBar().showMessage(f"Drive diperbarui · {len(items)} item")

        run_bg(lambda rep: self.client.list_children(fid), on_done=done, on_fail=lambda m: None)

    # ============================================================== transfer
    def submit_job(self, title, fn, on_done=None, on_fail=None):
        row = self.jobs.add(title)

        def ok(res):
            row.done()
            if on_done:
                on_done(res)

        def bad(msg):
            row.fail(msg)
            if on_fail:
                on_fail(msg)

        run_bg(fn, on_done=ok, on_fail=bad, on_progress=row.set_progress, pool=TRANSFER_POOL)

    def upload_files(self):
        paths, _ = QFileDialog.getOpenFileNames(self, "Pilih file untuk diupload")
        if paths:
            self.upload_paths(paths)

    def upload_folder(self):
        p = QFileDialog.getExistingDirectory(self, "Pilih folder untuk diupload")
        if p:
            self.upload_paths([p])

    def upload_paths(self, paths):
        if not self.client or not self.path:
            return
        dest_id = self.path[-1][0]
        client = self.client
        for p in paths:
            path = Path(p)
            if path.is_dir():
                fn = (lambda rep, path=path: client.upload_tree(path, dest_id, rep))
            else:
                fn = (lambda rep, path=path: client.upload_file(path, dest_id, rep))
            self.submit_job(f"⬆  {path.name}", fn, on_done=lambda _r: self._after_change(dest_id))

    def _after_change(self, folder_id):
        if self.path and self.path[-1][0] == folder_id:
            self.refresh()

    def download_selected(self):
        items = [i for i in self.table.selected_items() if not i.is_google_doc]
        if not items:
            self.statusBar().showMessage("Pilih file atau folder dulu")
            return
        dest = QFileDialog.getExistingDirectory(self, "Simpan ke folder…")
        if not dest:
            return
        client = self.client
        for it in items:
            if it.is_folder:
                fn = (lambda rep, it=it: client.download_tree(it, Path(dest), rep))
            else:
                fn = (lambda rep, it=it: client.download_file(it, Path(dest) / it.name, rep))
            self.submit_job(f"⬇  {it.name}", fn,
                            on_done=lambda _r: self.statusBar().showMessage(f"Tersimpan di {dest}"))

    # ============================================================== kelola file
    def new_folder(self):
        if not self.path:
            return
        name, ok = QInputDialog.getText(self, "Folder baru", "Nama folder:")
        name = name.strip()
        if not ok or not name:
            return
        parent = self.path[-1][0]
        run_bg(lambda rep: self.client.mkdir(name, parent),
               on_done=lambda _r: (self._after_change(parent), self._tree_reload(parent)),
               on_fail=lambda m: QMessageBox.warning(self, "Gagal", m))

    def rename_item(self, it):
        name, ok = QInputDialog.getText(self, "Ganti nama", "Nama baru:", text=it.name)
        name = name.strip()
        if not ok or not name or name == it.name:
            return
        run_bg(lambda rep: self.client.rename(it.id, name), on_done=lambda _r: self.refresh(),
               on_fail=lambda m: QMessageBox.warning(self, "Gagal", m))

    def delete_items(self, items):
        names = ", ".join(i.name for i in items[:3]) + ("…" if len(items) > 3 else "")
        if QMessageBox.question(self, "Hapus", f"Pindahkan ke Sampah Drive?\n\n{names}") != QMessageBox.Yes:
            return

        def work(rep):
            for i in items:
                self.client.trash(i.id)

        run_bg(work, on_done=lambda _r: self.refresh(), on_fail=lambda m: QMessageBox.warning(self, "Gagal", m))

    def do_search(self):
        text = self.search.text().strip()
        if not text:
            self.refresh()
            return
        gen = self._nav_gen = self._nav_gen + 1
        self.statusBar().showMessage("Mencari…")

        def done(items):
            if gen == self._nav_gen:
                self._fill_table(items, title=f"Hasil “{text}”: {len(items)} item")
                self.statusBar().showMessage(f"{len(items)} hasil")

        run_bg(lambda rep: self.client.search(text), on_done=done,
               on_fail=lambda m: self.statusBar().showMessage(f"Pencarian gagal: {m}"))

    # ============================================================ pengaturan
    def open_settings(self):
        cur = self.path[-1] if self.path else ("root", "My Drive")
        dlg = SettingsDialog(self.s, cur, self)
        if dlg.exec():
            if dlg.clear_cache_requested:
                drive.clear_cache()
            if dlg.root_reset:
                self._reset_tree()
            if dlg.logout_requested:
                drive.logout()
                self.client = None
                self.table.clear()
                self.tree.clear()
                self.stack.setCurrentIndex(0)
                self._set_live("offline")
                self._refresh_login_page()

    # ========================================================== auto-backup
    def _sync_tick(self):
        if not self.client or self._sync_busy or not self.s.get("sync_enabled"):
            return
        local, dest = self.s.get("sync_dir"), self.s.get("sync_dest_id")
        if not local or not dest:
            return
        self._sync_busy = True

        def after_scan(changes):
            if not changes:
                self._sync_busy = False
                return
            self._set_live("sync")
            client = self.client
            n = len(changes)
            self.submit_job(
                f"🔄  Backup otomatis ({n} file)",
                lambda rep: sync.push_changes(client, local, dest, changes, rep),
                on_done=lambda up: self._sync_done(f"Backup otomatis: {up} file terupload"),
                on_fail=lambda m: self._sync_done(f"Backup otomatis gagal: {m[:120]}"),
            )

        run_bg(lambda rep: sync.scan_changes(local, dest), on_done=after_scan,
               on_fail=lambda m: (setattr(self, "_sync_busy", False), self.statusBar().showMessage(m)))

    def _sync_done(self, msg):
        self._sync_busy = False
        self._set_live("online")
        self.statusBar().showMessage(msg)
        if self.path and self.path[-1][0] == self.s.get("sync_dest_id"):
            self.refresh()

    def closeEvent(self, e):
        self.sync_timer.stop()
        self.live_timer.stop()
        self.blender_timer.stop()
        super().closeEvent(e)


class _FakeViewport(QLabel):
    """Pengganti viewer untuk tes tanpa OpenGL."""

    def __init__(self):
        super().__init__("viewer (tes tanpa GL)")
        self.model = None

    def show_model(self, m):
        self.model = m
        self.setText("model dimuat" if m else "")

    def set_message(self, t):
        self.setText(t)

    def set_wireframe(self, v):
        pass

    def set_grid(self, v):
        pass

    def frame_model(self):
        pass

    def reset_camera(self):
        pass
