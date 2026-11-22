"""Disk-backed set of node ids, so memory stays flat however many nodes there are.

Ids are encoded from coordinates (see ``osmwriter``), so a bucket derived from the longitude
part is monotonic in the id. Incoming ids are appended to per-bucket files; at the end each
bucket is de-duplicated on its own (a small, bounded array) and written out in bucket order,
which is already globally sorted. The result is memory-mapped, so ``searchsorted`` works
without holding ~1 GB in RAM.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import numpy.typing as npt

from swisstopo_garmin.osm.writer import LAT_BITS

IntArray = npt.NDArray[np.int64]
BUCKETS = 256
_LON_SPAN = 6_000_000  # longitude steps covered (1e-6 deg): ~6 degrees east of the offset
_FLUSH_REFS = 4_000_000


class NodeSet:
    def __init__(self, workdir: Path) -> None:
        self._dir = workdir / "nodes"
        self._dir.mkdir(parents=True, exist_ok=True)
        self._files = [(self._dir / f"b{i:03d}.bin").open("wb") for i in range(BUCKETS)]
        self._pending: list[IntArray] = []
        self._pending_refs = 0
        self._result: IntArray | None = None

    @staticmethod
    def bucket_of(ids: IntArray) -> npt.NDArray[np.int64]:
        lon_step = ids >> LAT_BITS
        out: npt.NDArray[np.int64] = np.clip(lon_step * BUCKETS // _LON_SPAN, 0, BUCKETS - 1)
        return out

    def add(self, ids: IntArray) -> None:
        self._pending.append(ids)
        self._pending_refs += len(ids)
        if self._pending_refs >= _FLUSH_REFS:
            self._flush()

    def _flush(self) -> None:
        if not self._pending:
            return
        ids = np.concatenate(self._pending)
        self._pending = []
        self._pending_refs = 0
        bucket = self.bucket_of(ids)
        order = np.argsort(bucket, kind="stable")
        ids, bucket = ids[order], bucket[order]
        bounds = np.concatenate(([0], np.cumsum(np.bincount(bucket, minlength=BUCKETS))))
        for i in range(BUCKETS):
            if bounds[i + 1] > bounds[i]:
                ids[bounds[i] : bounds[i + 1]].tofile(self._files[i])

    def unique_sorted(self) -> IntArray:
        """All distinct ids, ascending (a read-only memory map when large)."""
        if self._result is not None:
            return self._result
        self._flush()
        for f in self._files:
            f.close()
        out_path = self._dir / "all.bin"
        total = 0
        with out_path.open("wb") as out:
            for i in range(BUCKETS):
                path = self._dir / f"b{i:03d}.bin"
                part = np.unique(np.fromfile(path, dtype=np.int64))
                part.tofile(out)
                total += len(part)
                path.unlink()
        if total == 0:
            self._result = np.empty(0, np.int64)
        else:
            self._result = np.memmap(out_path, dtype=np.int64, mode="r", shape=(total,))
        return self._result
