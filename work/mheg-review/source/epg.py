"""Bounded, paginated read-only Tvheadend guide queries.

Uses the documented numeric start/stop filters (overlap, not start-in-window).
The shared cache holds upstream data only; callers must apply current ACLs.
"""
from collections import OrderedDict
from concurrent.futures import Future
from datetime import datetime, timedelta
import json
import re
import threading
import time
from zoneinfo import ZoneInfo
import timezone_settings
import zh_search


def escape_tvh_regex(text):
    return re.sub(r'([.^$*+?{}\[\]\\|()])', r'\\\1', str(text))


def guide_search_query(query):
    raw = (query.get('q', [''])[0] or '').strip()
    if not raw or len(raw) > 200:
        raise ValueError('Enter a programme or channel search term.')
    channel = query.get('channel', [''])[0]
    return raw, channel


def guide_search_params(query):
    raw = (query.get('q', [''])[0] or '').strip()
    if len(raw) > 200:
        raise ValueError('Enter a programme or channel search term.')
    channel = (query.get('channel', [''])[0] or '').strip()

    def parse_epoch(name):
        val = (query.get(name, [''])[0] or '').strip()
        if not val:
            return None
        try:
            parsed = int(val)
        except (ValueError, TypeError):
            raise ValueError('Choose a valid broadcast time range.') from None
        if parsed <= 0:
            raise ValueError('Choose a valid broadcast time range.')
        return parsed

    start_after = parse_epoch('from')
    stop_before = parse_epoch('to')
    if start_after is not None and stop_before is not None:
        if stop_before <= start_after or stop_before - start_after > 14 * 86400:
            raise ValueError('Choose a valid broadcast time range.')
    if not raw and not channel and start_after is None and stop_before is None:
        raise ValueError('Enter a programme or channel search term.')
    return raw, channel, start_after, stop_before


def filter_search_events(events, channels_by_id, query_text):
    tokens = [tok for tok in zh_search.fold_zh(query_text).strip().lower().split() if tok]
    if not tokens:
        return [e for e in events if e.get('channelUuid') in channels_by_id]
    matched = []
    for row in events:
        ch_id = row.get('channelUuid')
        ch = channels_by_id.get(ch_id)
        if not ch:
            continue
        haystack = zh_search.fold_zh(' '.join(str(v or '') for v in (
            row.get('title'),
            row.get('summary'),
            row.get('description'),
            ch.get('name'),
            ch.get('number'),
        ))).lower()
        if all(tok in haystack for tok in tokens):
            matched.append(row)
    return matched


def guide_range(query, now=None):
    now = time.time() if now is None else now
    tz_raw = (query.get('tz', [''])[0] or '').strip() or timezone_settings.DEFAULT_TIMEZONE
    tz_name = timezone_settings.validate_timezone(tz_raw)
    zi = ZoneInfo(tz_name)
    now_local = datetime.fromtimestamp(now, tz=zi)
    day_dt = datetime(now_local.year, now_local.month, now_local.day, tzinfo=zi)
    day_prev_dt = datetime(now_local.year, now_local.month, now_local.day, tzinfo=zi) - timedelta(days=1)
    day_p7_dt = datetime(now_local.year, now_local.month, now_local.day, tzinfo=zi) + timedelta(days=7)
    day_p8_dt = datetime(now_local.year, now_local.month, now_local.day, tzinfo=zi) + timedelta(days=8)
    day_prev = int(day_prev_dt.timestamp())
    day_p7 = int(day_p7_dt.timestamp())
    day_p8 = int(day_p8_dt.timestamp())
    try:
        start, stop = int(query['from'][0]), int(query['to'][0])
    except (KeyError, ValueError, TypeError, IndexError):
        raise ValueError('Choose a valid guide date and time.') from None
    channel = query.get('channel', [''])[0]
    maximum = 25 * 3600 if channel else 4 * 3600
    if start < day_prev or start >= day_p7 or not 0 < stop - start <= maximum or stop > day_p8:
        raise ValueError('Choose a date within seven days and a shorter guide window.')
    return start, stop, channel


class GuideCache:
    def __init__(self, ttl=60, pages=20, page_size=1000, search_ttl=30):
        self.ttl, self.pages, self.page_size = ttl, pages, page_size
        self.search_ttl = search_ttl
        self.cache, self.pending = OrderedDict(), {}
        self.search_cache, self.search_pending = OrderedDict(), {}
        self.lock = threading.Lock()
        self.slots = threading.BoundedSemaphore(2)

    def clear(self):
        with self.lock:
            self.cache.clear()
            self.search_cache.clear()

    def search(self, source, query_text, channel, fetch, now=None, refresh=False, limit=500, start_after=None, stop_before=None):
        term = str(query_text or '').strip()
        term_norm = zh_search.fold_zh(term).lower()
        now_bucket = int((time.time() if now is None else now) // 60) * 60
        start_bucket = None if start_after is None else int(start_after // 60) * 60
        stop_bucket = None if stop_before is None else int(stop_before // 60) * 60
        limit = max(1, min(int(limit), 500))
        key = (source, term_norm, channel, now_bucket, start_bucket, stop_bucket, limit)
        with self.lock:
            if refresh:
                self.search_cache.pop(key, None)
            cached = self.search_cache.get(key)
            if cached and time.monotonic() - cached[0] < self.search_ttl:
                self.search_cache.move_to_end(key)
                return cached[1]
            future = self.search_pending.get(key)
            owner = future is None
            if owner:
                future = self.search_pending[key] = Future()
        if not owner:
            return future.result(timeout=65)
        try:
            with self.slots:
                result = self._fetch_search(term, channel, now_bucket, limit, fetch, start_after=start_bucket, stop_before=stop_bucket)
            with self.lock:
                self.search_cache[key] = (time.monotonic(), result)
                self.search_cache.move_to_end(key)
                while len(self.search_cache) > 16:
                    self.search_cache.popitem(last=False)
            future.set_result(result)
            return result
        except Exception as error:
            future.set_exception(error)
            raise
        finally:
            with self.lock:
                self.search_pending.pop(key, None)

    def _fetch_search(self, term, channel, now_bucket, max_rows, fetch, start_after=None, stop_before=None):
        min_stop = max(now_bucket, start_after or 0)
        filters = [{'field': 'stop', 'type': 'numeric', 'comparison': 'gt', 'value': min_stop}]
        if stop_before is not None:
            filters.append({'field': 'start', 'type': 'numeric', 'comparison': 'lt', 'value': stop_before})
        params = {
            'sort': 'start',
            'dir': 'ASC',
            'start': 0,
            'limit': max_rows,
            'filter': json.dumps(filters),
        }
        if term:
            params['title'] = zh_search.build_tvh_regex(term)
            params['fulltext'] = 1
        if channel:
            params['channel'] = channel
        data = fetch('/api/epg/events/grid', params)
        rows = data.get('entries', [])
        if not isinstance(rows, list):
            raise ValueError('Tvheadend returned invalid programme information.')
        events, seen = [], set()
        for row in rows:
            if not isinstance(row, dict):
                continue
            a, b = row.get('start'), row.get('stop')
            if (not isinstance(a, (int, float)) or not isinstance(b, (int, float))
                    or b <= a or b <= min_stop
                    or (stop_before is not None and a >= stop_before)
                    or (channel and row.get('channelUuid') != channel)):
                continue
            identity = (row.get('channelUuid'), a, b, str(row.get('eventId', row.get('title', ''))))
            if identity not in seen:
                seen.add(identity)
                events.append(row)
        total = data.get('totalCount')
        truncated = isinstance(total, int) and total > len(rows)
        return sorted(events, key=lambda e: e['start']), truncated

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
