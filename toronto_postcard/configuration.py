"""Shared validation for the publisher, installer, and device settings."""

import json
import re


DEFAULT_BOARD = 'toronto-postcard'
LITERARY_CLOCK = 'literary-clock'
LITERARY_WEATHER = 'literary-weather'
BOARDS = (DEFAULT_BOARD, LITERARY_CLOCK, LITERARY_WEATHER)
MIN_PUBLISH_INTERVAL = 180


def publisher_interval(config, board=None):
    return config.get('publisher_intervals_seconds', {}).get(
        board, config.get('publish_interval_seconds', 1800))


def literary_clock_slots(config):
    """Local wall-clock minutes, from the morning frame through the bedtime frame."""
    if 'literary_clock_waking_hours' not in config:
        return None
    hours = config['literary_clock_waking_hours']
    if not isinstance(hours, dict) or set(hours) != {'start', 'end'}:
        raise ValueError('literary_clock_waking_hours needs start and end in HH:MM')
    minutes = []
    for key in ('start', 'end'):
        value = hours[key]
        if not isinstance(value, str) or not re.fullmatch(r'(?:[01][0-9]|2[0-3]):[0-5][0-9]', value):
            raise ValueError(f'Invalid literary clock {key} time (expected HH:MM)')
        hour, minute = map(int, value.split(':'))
        minutes.append(hour * 60 + minute)
    interval = publisher_interval(config, LITERARY_CLOCK)
    if interval % 60:
        raise ValueError('A literary clock wall-clock schedule needs a whole-minute interval')
    start, end = minutes
    slots = range(start, end, interval // 60)
    if len(slots) < 2:
        raise ValueError('The waking window needs a morning refresh and a later bedtime refresh')
    return slots


def validate_config(config):
    if not isinstance(config, dict):
        raise ValueError('Configuration must be an object')
    interval = config.get('publish_interval_seconds', 1800)
    if type(interval) is not int or interval < MIN_PUBLISH_INTERVAL:
        raise ValueError('publish_interval_seconds must be an integer of at least 180 seconds')
    intervals = config.get('publisher_intervals_seconds', {})
    if not isinstance(intervals, dict) or any(board not in BOARDS for board in intervals):
        raise ValueError('publisher_intervals_seconds must be an object keyed by board name')
    if any(type(value) is not int or value < MIN_PUBLISH_INTERVAL for value in intervals.values()):
        raise ValueError('Each publisher interval must be an integer of at least 180 seconds')
    literary_clock_slots(config)
    targets = config.get('targets', [])
    if not isinstance(targets, list):
        raise ValueError('targets must be a list')
    names = set()
    for target in targets:
        if not isinstance(target, dict):
            raise ValueError('Each target must be an object')
        name = target.get('name', '')
        if not isinstance(name, str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,63}', name):
            raise ValueError('Device names must use 1-64 letters, numbers, dots, dashes, or underscores')
        if name in names:
            raise ValueError('Device names must be unique')
        names.add(name)
        if type(target.get('enabled', True)) is not bool:
            raise ValueError('Device enabled must be true or false')
        if type(target.get('buttons_enabled', False)) is not bool:
            raise ValueError('Device buttons_enabled must be true or false')
        if target.get('board', DEFAULT_BOARD) not in BOARDS:
            raise ValueError('Unknown board: expected one of ' + ', '.join(BOARDS))
        if target.get('buttons_enabled'):
            if target.get('board', DEFAULT_BOARD) != DEFAULT_BOARD:
                raise ValueError('Button views are currently supported only on toronto-postcard')
            control_key = target.get('control_identity_file')
            if not isinstance(control_key, str) or not control_key.strip():
                raise ValueError('Buttons need a dedicated control_identity_file')
            if control_key == target.get('identity_file'):
                raise ValueError('Button control must use a separate SSH key')
        for field in ('host', 'user'):
            value = target.get(field, '')
            if not isinstance(value, str) or not re.fullmatch(r'[A-Za-z0-9_.:-]+', value) or value.startswith('-'):
                raise ValueError('Invalid device ' + field)
        port = target.get('port', 22)
        if type(port) is not int or not 1 <= port <= 65535:
            raise ValueError('Device port must be an integer from 1 to 65535')
        for field in ('identity_file', 'known_hosts_file'):
            if not isinstance(target.get(field), str) or not target[field].strip():
                raise ValueError('Device needs ' + field)
    return config


def load_config(path):
    return validate_config(json.loads(path.read_text()))
