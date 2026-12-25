import threading

import pytest

from copy_on_write_list import CopyOnWriteList


class TestCopyOnWriteList:
    def test_append_remove_set_and_remove_if_behave_like_a_list(self):
        cow = CopyOnWriteList([1, 2, 3])
        cow.append(4)
        assert list(cow) == [1, 2, 3, 4]

        cow.remove(2)
        assert list(cow) == [1, 3, 4]

        cow.set(0, 100)
        assert list(cow) == [100, 3, 4]

        removed = cow.remove_if(lambda x: x > 50)
        assert removed == 1
        assert list(cow) == [3, 4]

    def test_removing_a_missing_element_raises(self):
        cow = CopyOnWriteList([1, 2, 3])
        with pytest.raises(ValueError):
            cow.remove(999)

    def test_a_snapshot_taken_before_a_mutation_is_unaffected_by_it(self):
        """Directly verifies the core copy-on-write guarantee: a
        snapshot reference taken before a mutation keeps showing
        the old state even after the mutation completes, because
        the mutation builds an entirely new array rather than
        modifying the one the snapshot is holding."""
        cow = CopyOnWriteList([1, 2, 3])
        snapshot = cow.snapshot()
        cow.append(4)
        cow.remove(1)

        assert snapshot == (1, 2, 3)
        assert list(cow) == [2, 3, 4]

    def test_concurrent_readers_never_observe_a_torn_or_inconsistent_state(self):
        """The strongest available correctness check for this data
        structure: a writer continuously appends increasing integers
        and prunes old ones while several reader threads continuously
        take snapshots and verify each one is a strictly increasing
        sequence - a torn or partially-built array (the exact failure
        copy-on-write exists to prevent) would show up immediately
        as a non-increasing snapshot."""
        cow = CopyOnWriteList([0])
        stop = threading.Event()
        failures = []

        def writer():
            next_val = 1
            for _ in range(2000):
                cow.append(next_val)
                next_val += 1
                if len(cow) > 20:
                    cow.remove_if(lambda x: x < next_val - 20)
            stop.set()

        def reader():
            while not stop.is_set():
                snapshot = cow.snapshot()
                for i in range(1, len(snapshot)):
                    if snapshot[i] <= snapshot[i - 1]:
                        failures.append(snapshot)
                        return

        writer_thread = threading.Thread(target=writer)
        reader_threads = [threading.Thread(target=reader) for _ in range(4)]

        writer_thread.start()
        for t in reader_threads:
            t.start()
        writer_thread.join()
        for t in reader_threads:
            t.join()

        assert failures == []
