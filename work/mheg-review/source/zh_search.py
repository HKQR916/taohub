"""Canonical Simplified/Traditional Chinese folding and regex expansion for search.

Loads the single-source-of-truth mapping table from web/zh-variants.js
(derived from opencc-python-reimplemented==0.1.7, Apache-2.0).
Used strictly for read-only Search and EPG queries; never for DVR rule creation.
"""
from collections import defaultdict
import json
from pathlib import Path
import re
import unicodedata

_TABLE_PATH = Path(__file__).resolve().parent / 'web' / 'zh-variants.js'
_REGEX_META = re.compile(r'([.^$*+?{}\[\]\\|()])')


def _load_table():
    text = _TABLE_PATH.read_text(encoding='utf-8')
    src_match = re.search(r'^\s*const SRC = ("(?:\\.|[^"\\])*");', text, re.MULTILINE)
    dst_match = re.search(r'^\s*const DST = ("(?:\\.|[^"\\])*");', text, re.MULTILINE)
    if not src_match or not dst_match:
        raise RuntimeError('Unable to load Chinese variant table from web/zh-variants.js')
    src = json.loads(src_match.group(1))
    dst = json.loads(dst_match.group(1))
    if len(src) != len(dst):
        raise RuntimeError('Chinese variant table SRC/DST length mismatch')
    fold_trans = str.maketrans(src, dst)
    raw_groups = defaultdict(set)
    for s_ch, d_ch in zip(src, dst):
        raw_groups[d_ch].add(d_ch)
        raw_groups[d_ch].add(s_ch)
    groups = {}
    for canon, members in raw_groups.items():
        if len(members) > 1:
            ordered = tuple(sorted(members))
            for ch in ordered:
                groups[ch] = ordered
    return fold_trans, groups


_FOLD_TRANS, _GROUPS = _load_table()


def fold_zh(text):
    """NFKC-normalize and fold Simplified/Traditional/HK/TW variants to canonical keys."""
    return unicodedata.normalize('NFKC', str(text or '')).translate(_FOLD_TRANS)


def escape_tvh_regex(text):
    return _REGEX_META.sub(r'\\\1', str(text))


def build_tvh_regex(term, max_groups=40, max_len=512):
    """Expand CJK variant characters into POSIX ERE alternation groups for Tvheadend.

    Non-CJK terms return exact escape_tvh_regex(term).
    Long terms exceeding max_groups or max_len fall back to a bounded alternation
    between the original escaped query and its folded canonical form.
    """
    raw = str(term or '')
    if not raw:
        return ''
    parts = []
    group_count = 0
    for ch in raw:
        group = _GROUPS.get(ch)
        if group:
            group_count += 1
            parts.append('(' + '|'.join(group) + ')')
        else:
            parts.append(escape_tvh_regex(ch))
    if group_count == 0:
        return escape_tvh_regex(raw)
    expanded = ''.join(parts)
    if group_count > max_groups or len(expanded) > max_len:
        folded = fold_zh(raw)
        if folded and folded != raw:
            return '(' + escape_tvh_regex(raw) + '|' + escape_tvh_regex(folded) + ')'
        return escape_tvh_regex(raw)
    return expanded
