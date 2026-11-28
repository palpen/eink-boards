"""Bounded button protocol shared by the Mac and Pi (Python 3.9 compatible)."""

import json
import math
import re
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

VERSION = 1
ACTIONS = ('refresh', 'tomorrow', 'today', 'status')
REQUEST_MAX_AGE = 86400
MAX_MESSAGE = 3 * 1024 * 1024
MAX_REPLY = 8192


def _pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError('Duplicate JSON field')
        result[key] = value
    return result


def _bad_constant(value):
    raise ValueError('Non-finite JSON number')


def decode(data, limit=MAX_REPLY):
    if not data or len(data) > limit:
        raise ValueError('Invalid message size')
    value = json.loads(data, object_pairs_hook=_pairs, parse_constant=_bad_constant)
    if type(value) is not dict:
        raise ValueError('Expected a JSON object')
    return value


def read_json(path, default=None, limit=MAX_REPLY):
    path = Path(path)
    if not path.is_file():
        return {} if default is None else default
    with path.open('rb') as stream:
        return decode(stream.read(limit + 1), limit)


def fields(value, required, optional=()):
    if type(value) is not dict or not set(required) <= value.keys() or value.keys() - set(required) - set(optional):
        raise ValueError('Unexpected message fields')


def token(value):
    if not isinstance(value, str) or not re.fullmatch(r'[0-9a-f]{32}', value):
        raise ValueError('Invalid request identifier')
    return value


def timestamp(value):
    if not isinstance(value, str) or len(value) > 40:
        raise ValueError('Invalid timestamp')
    # The original receiver records +0000; normalize for Python 3.9 as well.
    if re.search(r'[+-][0-9]{4}$', value):
        value = value[:-2] + ':' + value[-2:]
    result = datetime.fromisoformat(value)
    if result.tzinfo is None:
        raise ValueError('Timestamp needs a timezone')
    return result


def validate_request(value, now):
    fields(value, ('id', 'action', 'created_at'))
    token(value['id'])
    if value['action'] not in ACTIONS:
        raise ValueError('Unknown button action')
    stamp = value['created_at']
    if type(stamp) not in (int, float) or not math.isfinite(stamp) or not -60 <= now - stamp <= REQUEST_MAX_AGE:
        raise ValueError('Expired or invalid button request')
    return value


def validate_info(value):
    fields(value, ('timezone', 'calendar', 'tomorrow_calendar', 'weather', 'calendar_fetched_at',
                   'tomorrow_fetched_at', 'weather_fetched_at', 'publish_interval_seconds'))
    if not isinstance(value['timezone'], str) or len(value['timezone']) > 64:
        raise ValueError('Invalid timezone')
    ZoneInfo(value['timezone'])
    for key in ('calendar', 'tomorrow_calendar', 'weather'):
        if value[key] not in ('live', 'cached', 'snapshot', 'unavailable'):
            raise ValueError('Invalid source status')
    for key in ('calendar_fetched_at', 'tomorrow_fetched_at', 'weather_fetched_at'):
        if value[key] is not None:
            timestamp(value[key])
    interval = value['publish_interval_seconds']
    if type(interval) is not int or not 180 <= interval <= 2147483647:
        raise ValueError('Invalid refresh interval')
    return value


def validate_reply(data, now):
    value = decode(data)
    fields(value, ('version', 'status', 'request'), ('display', 'bundle_id', 'listener'))
    if type(value['version']) is not int or value['version'] != VERSION or value['status'] != 'ok':
        raise ValueError('Invalid control reply')
    if value['request'] is not None:
        validate_request(value['request'], now)
    if value.get('bundle_id') is not None:
        token(value['bundle_id'])
    if value.get('listener') is not None:
        listener = value['listener']
        fields(listener, ('status', 'checked_at'))
        if listener['status'] not in ('displayed', 'unchanged', 'busy', 'cooldown', 'waiting-for-cache', 'waiting-for-refresh'):
            raise ValueError('Invalid listener status')
        checked = listener['checked_at']
        if type(checked) not in (int, float) or not math.isfinite(checked):
            raise ValueError('Invalid listener heartbeat')
    if value.get('display') is not None:
        display = value['display']
        fields(display, ('view', 'completed_at', 'sha256'))
        if display['view'] not in ('today', 'tomorrow', 'status'):
            raise ValueError('Invalid displayed view')
        timestamp(display['completed_at'])
        if not isinstance(display['sha256'], str) or not re.fullmatch(r'[0-9a-f]{64}', display['sha256']):
            raise ValueError('Invalid image hash')
    return value
