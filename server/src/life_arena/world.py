"""ctypes bridge to the C engine (``liblife``).

The game server owns one :class:`LifeWorld` per room.  The bridge only exposes
the operations the game needs: set/get cells, step one generation, population,
hash and a rectangular bitmap dump for snapshots.

The shared library is looked up in this order:

1. an explicit path passed to :class:`LifeWorld`;
2. the ``LIFE_LIB`` environment variable;
3. ``engine/bin/liblife.{dll,so,dylib}``;
4. ``bin/liblife.{dll,so,dylib}`` at the repository root.
"""

from __future__ import annotations

import ctypes
import os
import sys
from pathlib import Path

__all__ = ["LifeWorld", "find_library"]


def _suffixes() -> tuple[str, ...]:
    if sys.platform == "win32":
        return (".dll",)
    if sys.platform == "darwin":
        return (".dylib", ".so")
    return (".so", ".dll")


def _repo_root() -> Path:
    # server/src/life_arena/world.py -> life-arena/
    return Path(__file__).resolve().parents[3]


def find_library(explicit: str | os.PathLike[str] | None = None) -> Path:
    """Return the path of the shared engine library, or raise."""
    candidates: list[Path] = []
    if explicit is not None:
        path = Path(explicit)
        if not path.is_file():
            raise FileNotFoundError("LIFE_LIB does not exist: %s" % path)
        return path

    env = os.environ.get("LIFE_LIB")
    if env:
        path = Path(env)
        if not path.is_file():
            raise FileNotFoundError("LIFE_LIB does not exist: %s" % path)
        return path

    root = _repo_root()
    for directory in (root / "engine" / "bin", root / "bin"):
        for suffix in _suffixes():
            candidates.append(directory / ("liblife" + suffix))

    for path in candidates:
        if path.is_file():
            return path

    searched = ", ".join(str(path) for path in candidates)
    raise FileNotFoundError(
        "liblife not found (searched: %s). Build it with "
        "'make -C engine all' or set LIFE_LIB." % searched
    )


def _configure(lib: ctypes.CDLL) -> None:
    lib.chunk_store_new.argtypes = []
    lib.chunk_store_new.restype = ctypes.c_void_p
    lib.chunk_store_free.argtypes = [ctypes.c_void_p]
    lib.chunk_store_free.restype = None
    lib.chunk_store_get.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_int]
    lib.chunk_store_get.restype = ctypes.c_int
    lib.chunk_store_set.argtypes = [
        ctypes.c_void_p,
        ctypes.c_int,
        ctypes.c_int,
        ctypes.c_int,
    ]
    lib.chunk_store_set.restype = None
    lib.chunk_store_set_cells.argtypes = [
        ctypes.c_void_p,
        ctypes.POINTER(ctypes.c_int),
        ctypes.c_long,
    ]
    lib.chunk_store_set_cells.restype = ctypes.c_long
    lib.chunk_store_population.argtypes = [ctypes.c_void_p]
    lib.chunk_store_population.restype = ctypes.c_long
    lib.chunk_store_step.argtypes = [
        ctypes.c_void_p,
        ctypes.c_void_p,
        ctypes.c_void_p,
    ]
    lib.chunk_store_step.restype = None
    lib.chunk_store_dump_rect.argtypes = [
        ctypes.c_void_p,
        ctypes.c_int,
        ctypes.c_int,
        ctypes.c_int,
        ctypes.c_int,
        ctypes.POINTER(ctypes.c_ubyte),
    ]
    lib.chunk_store_dump_rect.restype = None
    lib.chunk_store_active_chunks.argtypes = [ctypes.c_void_p]
    lib.chunk_store_active_chunks.restype = ctypes.c_int
    lib.chunk_store_hash.argtypes = [ctypes.c_void_p]
    lib.chunk_store_hash.restype = ctypes.c_uint64


class LifeWorld:
    """A double-buffered sparse Life world backed by the C engine."""

    def __init__(self, lib_path: str | os.PathLike[str] | None = None) -> None:
        self.path = find_library(lib_path)
        self._lib = ctypes.CDLL(str(self.path))
        _configure(self._lib)
        self._cur = self._lib.chunk_store_new()
        self._next = self._lib.chunk_store_new()
        if not self._cur or not self._next:
            if self._cur:
                self._lib.chunk_store_free(self._cur)
            if self._next:
                self._lib.chunk_store_free(self._next)
            raise MemoryError("could not allocate the Life world")
        self._closed = False

    # -- lifecycle ---------------------------------------------------------

    def close(self) -> None:
        if self._closed:
            return
        if self._cur:
            self._lib.chunk_store_free(self._cur)
        if self._next:
            self._lib.chunk_store_free(self._next)
        self._cur = None
        self._next = None
        self._closed = True

    def __del__(self) -> None:  # pragma: no cover - best-effort cleanup
        try:
            self.close()
        except Exception:
            pass

    def __enter__(self) -> "LifeWorld":
        return self

    def __exit__(self, *exc_info: object) -> None:
        self.close()

    def _require_open(self) -> None:
        if self._closed:
            raise RuntimeError("LifeWorld is closed")

    def clear(self) -> None:
        """Reset both buffers to an empty world."""
        self._require_open()
        new_cur = self._lib.chunk_store_new()
        new_next = self._lib.chunk_store_new()
        if not new_cur or not new_next:
            if new_cur:
                self._lib.chunk_store_free(new_cur)
            if new_next:
                self._lib.chunk_store_free(new_next)
            raise MemoryError("could not allocate the Life world")
        self._lib.chunk_store_free(self._cur)
        self._lib.chunk_store_free(self._next)
        self._cur, self._next = new_cur, new_next

    # -- cells -------------------------------------------------------------

    def get(self, x: int, y: int) -> int:
        self._require_open()
        return int(self._lib.chunk_store_get(self._cur, int(x), int(y)))

    def set(self, x: int, y: int, alive: bool = True) -> None:
        self._require_open()
        self._lib.chunk_store_set(
            self._cur, int(x), int(y), 1 if alive else 0
        )

    def set_cells(self, cells: list[tuple[int, int]] | tuple[tuple[int, int], ...],
                  alive: bool = True) -> int:
        """Set many cells at once; returns the number of newly alive cells."""
        self._require_open()
        items = list(cells)
        if not items:
            return 0
        flat = (ctypes.c_int * (2 * len(items)))()
        for index, (x, y) in enumerate(items):
            flat[2 * index] = int(x)
            flat[2 * index + 1] = int(y)
        if not alive:
            for index in range(len(items)):
                self._lib.chunk_store_set(
                    self._cur, flat[2 * index], flat[2 * index + 1], 0
                )
            return 0
        return int(
            self._lib.chunk_store_set_cells(self._cur, flat, len(items))
        )

    # -- simulation --------------------------------------------------------

    def step(self, count: int = 1) -> int:
        self._require_open()
        if count < 0:
            raise ValueError("count must be >= 0")
        for _ in range(count):
            # NULL selects the built-in Conway Life rule (B3/S23).
            self._lib.chunk_store_step(self._cur, self._next, None)
            self._cur, self._next = self._next, self._cur
        return count

    # -- read-only stats ---------------------------------------------------

    @property
    def population(self) -> int:
        self._require_open()
        return int(self._lib.chunk_store_population(self._cur))

    @property
    def active_chunks(self) -> int:
        self._require_open()
        return int(self._lib.chunk_store_active_chunks(self._cur))

    @property
    def hash(self) -> int:
        self._require_open()
        return int(self._lib.chunk_store_hash(self._cur))

    def dump_rect(self, x0: int, y0: int, width: int, height: int) -> bytes:
        """Return width*height bytes (0/1), row-major."""
        self._require_open()
        if width <= 0 or height <= 0:
            raise ValueError("width and height must be positive")
        size = width * height
        buffer = (ctypes.c_ubyte * size)()
        self._lib.chunk_store_dump_rect(
            self._cur, int(x0), int(y0), int(width), int(height), buffer
        )
        return bytes(buffer)

    def __repr__(self) -> str:
        if self._closed:
            return "<LifeWorld closed>"
        return "<LifeWorld population=%d chunks=%d>" % (
            self.population,
            self.active_chunks,
        )
