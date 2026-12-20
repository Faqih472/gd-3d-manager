"""Menjalankan pekerjaan di thread latar belakang tanpa membekukan UI."""
from PySide6.QtCore import QObject, QRunnable, QThreadPool, Signal, Slot

UI_POOL = QThreadPool()
UI_POOL.setMaxThreadCount(6)
TRANSFER_POOL = QThreadPool()
TRANSFER_POOL.setMaxThreadCount(3)

_alive = set()


class _Signals(QObject):
    progress = Signal(float)
    done = Signal(object)
    fail = Signal(str)


class _Worker(QRunnable):
    def __init__(self, fn):
        super().__init__()
        self.fn = fn
        self.sig = _Signals()
        self.setAutoDelete(False)

    def run(self):
        try:
            res = self.fn(self.sig.progress.emit)
        except Exception as e:  # noqa
            self.sig.fail.emit(f"{type(e).__name__}: {e}")
        else:
            self.sig.done.emit(res)


class _Job(QObject):
    """Penerima sinyal; hidup di thread UI sehingga callback selalu jalan di thread UI."""

    def __init__(self, fn, on_done, on_fail, on_progress):
        super().__init__()
        self._cb = (on_done, on_fail, on_progress)
        self.worker = _Worker(fn)
        self.worker.sig.progress.connect(self._progress)
        self.worker.sig.done.connect(self._done)
        self.worker.sig.fail.connect(self._fail)

    @Slot(float)
    def _progress(self, f):
        if self._cb[2]:
            self._cb[2](f)

    @Slot(object)
    def _done(self, res):
        _alive.discard(self)
        if self._cb[0]:
            self._cb[0](res)

    @Slot(str)
    def _fail(self, msg):
        _alive.discard(self)
        if self._cb[1]:
            self._cb[1](msg)


def run_bg(fn, on_done=None, on_fail=None, on_progress=None, pool=None):
    """fn(report_progress) dijalankan di thread lain; callback dipanggil di thread UI."""
    job = _Job(fn, on_done, on_fail, on_progress)
    _alive.add(job)
    (pool or UI_POOL).start(job.worker)
    return job
