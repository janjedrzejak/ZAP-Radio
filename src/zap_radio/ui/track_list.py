"""Update catalog rows in place when only normalization status changes."""

from PySide6.QtCore import QAbstractListModel, QModelIndex, Qt

TRACK_ROLE = Qt.ItemDataRole.UserRole + 1
ROOT_INDEX = QModelIndex()


class TrackListModel(QAbstractListModel):
    def __init__(self, parent) -> None:
        super().__init__(parent)
        self.rows: list[dict] = []

    def roleNames(self) -> dict[int, bytes]:
        return {TRACK_ROLE: b"modelData"}

    def rowCount(self, parent=ROOT_INDEX) -> int:
        return 0 if parent.isValid() else len(self.rows)

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        if role == TRACK_ROLE and index.isValid() and 0 <= index.row() < len(self.rows):
            return self.rows[index.row()]
        return None

    def replace_rows(self, rows: list[dict]) -> None:
        if [row["trackId"] for row in rows] != [row["trackId"] for row in self.rows]:
            self.beginResetModel()
            self.rows = rows
            self.endResetModel()
            return
        changed = [
            i
            for i, (before, after) in enumerate(zip(self.rows, rows, strict=True))
            if before != after
        ]
        if changed:
            self.rows = rows
            self.dataChanged.emit(self.index(changed[0]), self.index(changed[-1]), [TRACK_ROLE])
