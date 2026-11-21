
import queue
import itertools

_counter = itertools.count()

def put_into_buffer(buffer, record, stop_event, priority=1):
    # Store entry as (priority, count, record):
    # 1. Lower priority numbers are dequeued first (Priority 1 > Priority 2).
    # 2. FIFO order is preserved among records with equal priority (via count).
    # 3. Avoids uncomparable-type TypeErrors when comparing records.
    entry = (priority, next(_counter), record)
    while not stop_event.is_set():
        try:
            buffer.put(entry, timeout=0.5)
            return True

        except queue.Full:
            continue

    return False


