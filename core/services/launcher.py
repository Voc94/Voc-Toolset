# core/services/launcher.py
import sys
from typing import Dict, Optional

from PySide6.QtCore import QObject, Signal, QProcess
from core.model.ScriptEntry import ScriptEntry


class Launcher(QObject):
    """
    Starts scripts without blocking the UI.
    Signals:
      - started(ScriptEntry)
      - finished(ScriptEntry, exit_code: int, status: QProcess.ExitStatus)
      - error(ScriptEntry, message: str)
      - output(ScriptEntry, text: str)   # optional live stdout/stderr
    """
    started = Signal(ScriptEntry)
    finished = Signal(ScriptEntry, int, QProcess.ExitStatus)
    error = Signal(ScriptEntry, str)
    output = Signal(ScriptEntry, str)

    def __init__(self, parent: Optional[QObject] = None) -> None:
        super().__init__(parent)
        self._procs: Dict[str, QProcess] = {}  # one process per entry.id

    def run(self, entry: ScriptEntry) -> None:
        # Basic validation
        if not entry or not entry.path:
            self.error.emit(entry, "Missing entry or path.")
            return
        if not entry.path.exists():
            self.error.emit(entry, f"Path does not exist: {entry.path}")
            return
        if entry.id in self._procs and self._procs[entry.id].state() != QProcess.NotRunning:
            self.error.emit(entry, "Process already running.")
            return

        # Decide how to launch
        is_py = entry.path.suffix.lower() == ".py"
        program = sys.executable if is_py else str(entry.path)
        args = [str(entry.path), *entry.args] if is_py else list(entry.args)

        # Setup process
        proc = QProcess(self)
        proc.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        if entry.working_dir:
            proc.setWorkingDirectory(str(entry.working_dir))
        if entry.env:
            env = proc.processEnvironment()
            for k, v in entry.env.items():
                env.insert(str(k), str(v))
            proc.setProcessEnvironment(env)

        # Wire signals
        proc.started.connect(lambda: self.started.emit(entry))
        proc.readyRead.connect(lambda p=proc: self._on_ready_read(entry, p))
        proc.errorOccurred.connect(lambda _:
            self.error.emit(entry, "Failed to start process."))
        proc.finished.connect(lambda code, status:
            self._on_finished(entry, code, status))

        # Keep reference and start
        self._procs[entry.id] = proc
        try:
            proc.start(program, args)
        except Exception as ex:
            # Defensive: catch unexpected launch errors
            self._procs.pop(entry.id, None)
            self.error.emit(entry, f"Launch error: {ex}")

    # --- internals ----------------------------------------------------------

    def _on_ready_read(self, entry: ScriptEntry, proc: QProcess) -> None:
        try:
            data = bytes(proc.readAll()).decode(errors="ignore")
        except Exception:
            data = ""
        if data:
            # emit to optional listeners; also print for dev convenience
            self.output.emit(entry, data)
            print(f"[{entry.name}] {data}", end="")

    def _on_finished(self, entry: ScriptEntry, code: int, status: QProcess.ExitStatus) -> None:
        self.finished.emit(entry, code, status)
        # cleanup
        p = self._procs.get(entry.id)
        if p is None or p.state() == QProcess.NotRunning:
            self._procs.pop(entry.id, None)
