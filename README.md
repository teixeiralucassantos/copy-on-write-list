# copy-on-write-list

A copy-on-write list - built entirely from scratch - is a
thread-safe list where every mutation builds an entirely new
underlying array and atomically swaps it in, while every read
works directly off whatever array was current when the read
started, with no locking at all. This is the same design
`java.util.concurrent.CopyOnWriteArrayList` uses: more expensive
writes (an O(n) copy every time) in exchange for reads that are
both lock-free and always see a perfectly consistent snapshot.

## Decisions worth knowing

- **A reader iterating a snapshot never needs a lock and never
  sees a half-finished mutation**: a reader holds a reference to a
  specific array object that is never modified in place by anyone
  - every mutation builds a brand new array and swaps the
  *reference*, a single assignment that Python's object model makes
  atomic, so a reader sees either the whole old array or the whole
  new one, never a partial state.
- **Every mutating method still takes a lock, even though reads
  never do**: two concurrent writers would both read the same
  starting array and build two independent new arrays, and
  whichever swap happens last would silently discard the other's
  change - the lock serializes writers against each other, never
  against readers.
- **`remove_if` builds the filtered result by scanning the
  snapshot taken under the lock, then performs one atomic swap**,
  rather than mutating the live list element by element, which
  would let readers glimpse a list partway through having elements
  removed.

## Usage

```python
from copy_on_write_list import CopyOnWriteList

cow = CopyOnWriteList([1, 2, 3])
cow.append(4)
cow.remove(2)
cow.remove_if(lambda x: x > 10)
list(cow)
```

## Tests

`pytest` (4 tests) plus an end-to-end demo: a list of event
listeners dispatched to 8000 times across 4 reader threads while
listeners are concurrently added and removed, with zero read
locking.

- `test_concurrent_readers_never_observe_a_torn_or_inconsistent_state`
  is the strongest available correctness check for this data
  structure - a writer continuously appends increasing integers and
  prunes old ones while several reader threads continuously take
  snapshots and verify each one is a strictly increasing sequence,
  which is exactly the failure copy-on-write exists to prevent.

## Known limitations

- Every mutation is O(n) (a full array copy), so this is a poor fit
  for write-heavy workloads - it is specifically designed for data
  that is read far more often than it is written.
- `snapshot()` returns the live internal tuple directly rather than
  a defensive copy; this is safe only because tuples are immutable
  and the list never mutates one in place after publishing it.
