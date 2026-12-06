"""Bounded, paginated read-only Tvheadend guide queries.

Uses the documented numeric start/stop filters (overlap, not start-in-window).
The shared cache holds upstream data only; callers must apply current ACLs.
"""
from collections import OrderedDict
from concurrent.futures import Future
import json
import threading
import time


def guide_range(query, now=None):
    now = time.time() if now is None else now
    day = int((now + 8 * 3600) // 86400) * 86400 - 8 * 3600
    try:
        start, stop = int(query['from'][0]), int(query['to'][0])
    except (KeyError, ValueError, TypeError, IndexError):
        raise ValueError('Choose a valid guide date and time.') from None
    channel = query.get('channel', [''])[0]
    maximum = 86400 if channel else 4 * 3600
    if start < day - 86400 or start >= day + 7 * 86400 or not 0 < stop - start <= maximum or stop > day + 8 * 86400:
        raise ValueError('Choose a date within seven days and a shorter guide window.')
    return start, stop, channel


class GuideCache:
    def __init__(self, ttl=60, pages=20, page_size=1000):
        self.ttl, self.pages, self.page_size = ttl, pages, page_size
        self.cache, self.pending = OrderedDict(), {}
        self.lock = threading.Lock()
        self.slots = threading.BoundedSemaphore(2)

    def clear(self):
        with self.lock:
            self.cache.clear()

    def get(self, source, start, stop, channel, fetch, refresh=False):
        key = (source, start, stop, channel)
        with self.lock:
            if refresh:
                self.cache.pop(key, None)
            cached = self.cache.get(key)
            if cached and time.monotonic() - cached[0] < self.ttl:
                self.cache.move_to_end(key)
                return cached[1]
            future = self.pending.get(key)
            owner = future is None
            if owner:
                future = self.pending[key] = Future()
        if not owner:
            return future.result(timeout=65)
        try:
            with self.slots:
                result = self.load(start, stop, channel, fetch)
            with self.lock:
                self.cache[key] = (time.monotonic(), result)
                self.cache.move_to_end(key)
                while len(self.cache) > 4:
                    self.cache.popitem(last=False)
            future.set_result(result)
            return result
        except Exception as error:
            future.set_exception(error)
            raise
        finally:
            with self.lock:
                self.pending.pop(key, None)

    def load(self, start, stop, channel, fetch):
        params = {'sort': 'start', 'dir': 'ASC', 'limit': self.page_size,
                  'filter': json.dumps([
                      {'field': 'start', 'type': 'numeric', 'comparison': 'lt', 'value': stop},
                      {'field': 'stop', 'type': 'numeric', 'comparison': 'gt', 'value': start}])}
        if channel:
            params['channel'] = channel
        events, seen, offset = [], set(), 0
        for _ in range(self.pages):
            data = fetch('/api/epg/events/grid', {**params, 'start': offset})
            rows = data.get('entries', [])
            if not isinstance(rows, list):
                raise ValueError('Tvheadend returned invalid programme information.')
            added = 0
            for row in rows:
                if not isinstance(row, dict):
                    continue
                a, b = row.get('start'), row.get('stop')
                if (not isinstance(a, (int, float)) or not isinstance(b, (int, float))
                        or b <= a or a >= stop or b <= start
                        or (channel and row.get('channelUuid') != channel)):
                    continue
                identity = (row.get('channelUuid'), a, b, str(row.get('eventId', row.get('title', ''))))
                if identity not in seen:
                    seen.add(identity)
                    events.append(row)
                    added += 1
            offset += len(rows)
            total = data.get('totalCount')
            if not rows or (isinstance(total, int) and offset >= total) or (total is None and len(rows) < self.page_size):
                return sorted(events, key=lambda e: e['start'])
            if not added:
                raise ValueError('Tvheadend did not advance the guide page. Please refresh the guide.')
        raise ValueError('This guide window contains too many programmes. Select a single channel to view its schedule.')
