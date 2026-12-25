"""A copy-on-write list - built from scratch - is a thread-safe
list where every mutation (append, remove, set) builds an entirely
new underlying array and atomically swaps it in, while every read
(iteration, indexing, length) works directly off whatever array was
current at the moment the read started, with no locking at all.
This is the same design `java.util.concurrent.CopyOnWriteArrayList`
uses: it trades more expensive writes (an O(n) copy every time) for
reads that are both lock-free and always see a perfectly consistent
snapshot, which suits workloads that are read far more often than
written (observer lists, configuration snapshots, rarely-changing
caches).

## Why a reader iterating over a snapshot never needs to take a
lock, and never sees a half-finished mutation, even while another
thread is actively appending or removing elements concurrently

A reader that grabbed a reference to the underlying array at the
start of its iteration is holding onto *that specific array
object* - and because every mutation builds a brand new array and
only ever swaps the *reference* `self._items` points to, the
array the reader is holding is never modified in place by anyone,
ever. The swap of `self._items` to the new array is a single
reference assignment, which Python's object model makes atomic with
respect to other threads - so a reader either sees the whole old
array (if its snapshot was taken before the swap) or would see the
whole new array (if it re-read `self._items` after the swap), but
can never observe a state that is partway through being built,
because the new array is fully built in a private local variable
before the swap ever happens.

## Why every mutating method still needs a lock, even though reads
never do

Multiple mutations happening concurrently - two threads both
appending at nearly the same time - are not automatically safe just
because reads are: both writers would read the *same* current array
as their starting point, build two different new arrays from it
independently, and whichever swap happens last would completely
discard the other writer's change, since neither writer's new array
knew about the other's addition. The lock serializes writers against
each other (never against readers, who don't take it at all) so that
each mutation's new array is always built from the result of the
previous mutation, not from a copy that's already stale by the time
it's installed.

## Why `remove_if` builds the filtered list by scanning the
snapshot taken at the start of the lock, rather than mutating
`self._items` element by element

Removing matching elements one at a time by deleting them from the
live list, even under the lock, would mean readers outside the lock
could observe the list partway through having elements removed
(since each individual deletion would itself need to be a fresh
array, or the array would be mutated in place, which breaks the
whole guarantee that an array is never changed after being
published). Building the complete filtered result first, as one
new array, and only then performing the single atomic swap keeps
the "readers only ever see a complete, fully-formed array" guarantee
intact even for a multi-element removal.
"""

from __future__ import annotations

import threading

__all__ = ["CopyOnWriteList"]


class CopyOnWriteList:
    """A thread-safe list with lock-free reads and copy-on-write
    mutations."""

    def __init__(self, initial=None):
        self._items = tuple(initial) if initial is not None else ()
        self._lock = threading.Lock()

    def append(self, item):
        with self._lock:
            self._items = self._items + (item,)

    def remove(self, item):
        with self._lock:
            current = self._items
            for i, existing in enumerate(current):
                if existing == item:
                    self._items = current[:i] + current[i + 1:]
                    return
            raise ValueError(f"{item!r} not in list")

    def remove_if(self, predicate):
        """Removes every element for which `predicate(element)` is
        true, as a single atomic mutation. Returns the number of
        elements removed."""
        with self._lock:
            current = self._items
            kept = tuple(x for x in current if not predicate(x))
            removed = len(current) - len(kept)
            self._items = kept
            return removed

    def set(self, index, value):
        with self._lock:
            current = self._items
            new_items = list(current)
            new_items[index] = value
            self._items = tuple(new_items)

    def snapshot(self):
        """Returns the current underlying tuple directly - safe to
        hand to a reader with no locking, since it is never mutated
        in place after being published."""
        return self._items

    def __getitem__(self, index):
        return self._items[index]

    def __len__(self):
        return len(self._items)

    def __iter__(self):
        return iter(self._items)

    def __contains__(self, item):
        return item in self._items

    def __repr__(self):
        return f"CopyOnWriteList({list(self._items)!r})"
