"""Check a saved Accept-Language field value."""
import argparse
import json
import sys
from collections import Counter
from typing import List, Optional, Set, Tuple

OWS = ' \t'
GRANDFATHERED = set(('en-gb-oed i-ami i-bnn i-default i-enochian i-hak i-klingon i-lux i-mingo i-navajo i-pwn i-tao i-tay i-tsu sgn-be-fr sgn-be-nl sgn-ch-de art-lojban cel-gaulish no-bok no-nyn zh-guoyu zh-hakka zh-min zh-min-nan zh-xiang').split())
TCHAR = "!#$%&'*+-.^_`|~"


def alpha(s: str) -> bool:
    return bool(s) and all('a' <= c.lower() <= 'z' and c.isascii() for c in s)


def digit(s: str) -> bool:
    return bool(s) and all('0' <= c <= '9' for c in s)


def alnum(s: str) -> bool:
    return bool(s) and all(('a' <= c.lower() <= 'z' and c.isascii()) or '0' <= c <= '9' for c in s)


def tag_valid(value: str) -> bool:
    if not value.isascii():
        return False
    s = value.lower()
    if s in GRANDFATHERED:
        return True
    parts = s.split('-')
    if any(not alnum(p) or len(p) > 8 for p in parts):
        return False
    if parts[0] == 'x':
        return len(parts) > 1
    language = parts[0]
    if not alpha(language) or not 2 <= len(language) <= 8:
        return False
    i = 1
    if len(language) <= 3:
        for _ in range(3):
            if i < len(parts) and len(parts[i]) == 3 and alpha(parts[i]):
                i += 1
            else:
                break
    if i < len(parts) and len(parts[i]) == 4 and alpha(parts[i]):
        i += 1
    if i < len(parts) and ((len(parts[i]) == 2 and alpha(parts[i])) or (len(parts[i]) == 3 and digit(parts[i]))):
        i += 1
    while i < len(parts) and (5 <= len(parts[i]) <= 8 or (len(parts[i]) == 4 and digit(parts[i][0]))):
        i += 1
    while i < len(parts) and len(parts[i]) == 1 and parts[i] != 'x':
        i += 1
        start = i
        while i < len(parts) and len(parts[i]) >= 2:
            i += 1
        if i == start:
            return False
    if i < len(parts) and parts[i] == 'x':
        i += 1
        if i == len(parts):
            return False
        i = len(parts)
    return i == len(parts)


def range_error(value: str) -> Optional[str]:
    if value == '*':
        return None
    if '_' in value:
        return 'underscore-separator'
    if any(not (c.isascii() and (c.isalpha() or c.isdigit() or c == '-')) for c in value):
        return 'bad-character'
    parts = value.split('-')
    if any(not p for p in parts):
        return 'empty-subtag'
    if digit(parts[0][0]):
        return 'leading-digit'
    if not alpha(parts[0]):
        return 'bad-character'
    if any(len(p) > 8 for p in parts):
        return 'subtag-too-long'
    return None


def weight_value(s: str) -> Optional[int]:
    if s in ('0', '1'):
        return int(s) * 1000
    if len(s) >= 2 and s[1] == '.' and s[0] in '01' and len(s[2:]) <= 3 and (not s[2:] or digit(s[2:])):
        if s[0] == '1':
            return 1000 if all(c == '0' for c in s[2:]) else None
        return int((s[2:] + '000')[:3])
    return None


class Parser(argparse.ArgumentParser):
    def error(self, message: str) -> None:
        raise ValueError(message)


def positive(value: str) -> int:
    if not 1 <= len(value) <= 9 or value[0] not in '123456789' or not digit(value):
        raise ValueError('number')
    return int(value)


def arguments(argv: Optional[List[str]]) -> argparse.Namespace:
    p = Parser(prog='accept-lang-check', allow_abbrev=False)
    p.add_argument('--version', action='version', version='accept-lang-check 0.1.0')
    p.add_argument('--supported')
    p.add_argument('--default')
    p.add_argument('--min-amplifier', default='8')
    p.add_argument('--max-bytes', default='1024')
    p.add_argument('--max-items', default='100')
    p.add_argument('path')
    a = p.parse_args(argv)
    a.min_amplifier = positive(a.min_amplifier)
    a.max_bytes = positive(a.max_bytes)
    a.max_items = positive(a.max_items)
    if a.supported is not None:
        a.supported = [s.strip(OWS) for s in a.supported.split(',')]
        if any(not tag_valid(s) for s in a.supported) or len(set(s.lower() for s in a.supported)) != len(a.supported):
            raise ValueError('supported')
    if a.default is not None:
        a.default = a.default.strip(OWS)
        if a.supported is None or not tag_valid(a.default):
            raise ValueError('default')
    return a


def scan(value: str, a: argparse.Namespace) -> Tuple[List[str], int]:
    lines: List[str] = []
    failed = False
    seen: Set[str] = set()
    matchable: List[Tuple[int, str]] = []
    amplifier = 0
    fields = value.split(',') if value else []
    for pos, raw in enumerate(fields, 1):
        field = raw.strip(OWS)
        quoted = json.dumps(field, ensure_ascii=True)
        def finding(code: str, detail: str) -> None:
            lines.append('finding {} {} {} {}'.format(pos, code, detail, quoted))
        if not field:
            finding('empty-element', 'ignored')
            continue
        pieces = field.split(';')
        range_text = pieces[0].strip(OWS)
        lower = range_text.lower()
        if lower and lower in seen:
            finding('duplicate-range', 'same-range')
        if lower:
            seen.add(lower)
        reason = range_error(range_text)
        field_error = bool(reason)
        if reason:
            finding('bad-range', reason)
            if reason in ('underscore-separator', 'subtag-too-long'):
                amplifier += 1
        weight = 1000
        q_seen = False
        bad_weight = False
        for piece in pieces[1:]:
            piece = piece.strip(OWS)
            name, equals, val = piece.partition('=')
            if name.rstrip(OWS).lower() == 'q':
                if q_seen:
                    detail = 'duplicate-q'
                elif not equals or name != name.rstrip(OWS):
                    detail = 'missing-equals'
                else:
                    parsed = weight_value(val)
                    detail = 'bad-qvalue' if parsed is None else None
                    if parsed is not None:
                        weight = parsed
                q_seen = True
                if detail:
                    finding('bad-weight', detail)
                    bad_weight = field_error = True
            else:
                valid = bool(name) and all(c.isascii() and (c.isalnum() or c in TCHAR) for c in name)
                finding('unknown-parameter', name.lower() if valid else 'bad-name')
                field_error = True
        if not reason and not tag_valid(range_text):
            finding('not-well-formed-tag', 'grammar')
        if not reason and not bad_weight and weight == 0:
            finding('excluded', 'q-zero')
        if not field_error and weight > 0:
            matchable.append((weight, lower))
        failed = failed or field_error
    size = len(value.encode('utf-8'))
    if size > a.max_bytes or len(fields) > a.max_items:
        lines.append('finding 0 oversize bytes={}/{} items={}/{} ""'.format(size, a.max_bytes, len(fields), a.max_items))
        failed = True
    if amplifier >= a.min_amplifier:
        lines.append('finding 0 amplifier-shape count={}/{} ""'.format(amplifier, a.min_amplifier))
        failed = True
    if a.supported is not None:
        counts = Counter(w for w, _ in matchable)
        repeated = sorted(w for w, count in counts.items() if count > 1)
        if repeated:
            lines.append('finding 0 tie-order weights={} ""'.format('+'.join(map(str, repeated))))
        supported_lower = [s.lower() for s in a.supported]
        if any(r == 'en-gb' for _, r in matchable) and 'en' not in supported_lower:
            lines.append('finding 0 en-gb-no-en range=en-gb ""')
        ordered = sorted(matchable, key=lambda item: -item[0])
        basic = None
        for _, r in ordered:
            for tag, low in zip(a.supported, supported_lower):
                if r == '*' or low == r or low.startswith(r + '-'):
                    basic = tag
                    break
            if basic is not None:
                break
        if basic is None:
            basic = 'none'
        lookup = None
        for _, r in ordered:
            if r == '*':
                continue
            parts = r.split('-')
            while parts:
                candidate = '-'.join(parts)
                if candidate in supported_lower:
                    lookup = a.supported[supported_lower.index(candidate)]
                    break
                parts.pop()
                if parts and len(parts[-1]) == 1:
                    parts.pop()
            if lookup is not None:
                break
        lookup = lookup if lookup is not None else (a.default if a.default is not None else 'none')
        if basic != lookup:
            lines.append('finding 0 scheme-differs basic={} lookup={} ""'.format(basic, lookup))
        lines.extend(('basic ' + basic, 'lookup ' + lookup))
    lines.append('verdict ' + ('fail' if failed else 'pass'))
    return lines, int(failed)


def main(argv: Optional[List[str]] = None) -> int:
    try:
        a = arguments(argv)
    except ValueError:
        print('error arguments', file=sys.stderr)
        return 2
    try:
        if a.path == '-':
            data = sys.stdin.buffer.read()
        else:
            with open(a.path, 'rb') as source:
                data = source.read()
    except OSError:
        print('error unreadable', file=sys.stderr)
        return 2
    try:
        value = data.decode('utf-8')
    except UnicodeDecodeError:
        print('error not-text', file=sys.stderr)
        return 2
    if value.endswith('\r\n'):
        value = value[:-2]
    elif value.endswith(('\r', '\n')):
        value = value[:-1]
    if any(c in value for c in ('\r', '\n', '\x00', '\ufeff')):
        print('error not-text', file=sys.stderr)
        return 2
    stripped = value.lstrip(OWS)
    name = 'accept-language'
    if stripped[:len(name)].lower() == name:
        rest = stripped[len(name):].lstrip(OWS)
        if rest.startswith(':'):
            value = rest[1:].lstrip(OWS)
    lines, code = scan(value, a)
    print('\n'.join(lines))
    return code
