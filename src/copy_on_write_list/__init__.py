"""Thread-safe copy-on-write list with lock-free reads, built from scratch."""

from .cow_list import CopyOnWriteList

__version__ = "0.1.0"

__all__ = ["CopyOnWriteList"]
