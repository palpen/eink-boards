"""Native 600 x 448 Toronto postcard, using the Inky color indices directly."""

from datetime import datetime, timedelta
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from .model import agenda
from .quotes import quote_for_day

BLACK, WHITE, GREEN, BLUE, RED, YELLOW, ORANGE = range(7)
COLORS = [(0, 0, 0), (255, 255, 255), (0, 120, 60), (0, 72, 160),
          (200, 0, 0), (255, 215, 0), (240, 110, 0)]
MAC = Path('/System/Library/Fonts/Supplemental')
LINUX = Path('/usr/share/fonts/truetype/dejavu')
FONT_FILES = {
    'sans': (MAC / 'Arial.ttf', LINUX / 'DejaVuSans.ttf'),
    'bold': (MAC / 'Arial Bold.ttf', LINUX / 'DejaVuSans-Bold.ttf'),
    'rounded': (MAC / 'Arial Rounded Bold.ttf', LINUX / 'DejaVuSans-Bold.ttf'),
    'serif': (MAC / 'Georgia Bold.ttf', LINUX / 'DejaVuSerif-Bold.ttf'),
    'quote': (MAC / 'Georgia.ttf', LINUX / 'DejaVuSerif.ttf'),
    'quote-italic': (MAC / 'Georgia Italic.ttf', LINUX / 'DejaVuSerif-Italic.ttf',
                     LINUX / 'DejaVuSerif.ttf'),
    'mono': (MAC / 'Courier New Bold.ttf', LINUX / 'DejaVuSansMono-Bold.ttf'),
}


@lru_cache(maxsize=128)
def font(family, size):
    path = next((path for path in FONT_FILES[family] if path.is_file()), None)
    if path is None:
        raise RuntimeError('Install fonts-dejavu-core or set up the macOS system fonts')
    return ImageFont.truetype(str(path), size)


def clean(value):
    return ' '.join(str(value).replace('\x00', '').split())


def ellipsis(value, width, family='sans', size=18):
    value = clean(value)
    f = font(family, size)
    if f.getlength(value) <= width:
        return value
    low, high = 0, len(value)
    while low < high:
        middle = (low + high + 1) // 2
        if f.getlength(value[:middle] + '…') <= width:
            low = middle
        else:
            high = middle - 1
    return value[:low].rstrip() + '…'


def wrap(value, width, family='sans', size=18, limit=2):
    words, lines, current = clean(value).split(), [], ''
    for index, word in enumerate(words):
        candidate = (current + ' ' + word).strip()
        if font(family, size).getlength(candidate) <= width:
            current = candidate
        else:
            if not current:
                current = ellipsis(word, width, family, size)
                if index < len(words) - 1 and limit == 1:
                    return [ellipsis(' '.join(words), width, family, size)]
            lines.append(current)
            if len(lines) == limit - 1:
                lines.append(ellipsis(' '.join(words[index:]), width, family, size))
                return lines
            current = word
    if current:
        lines.append(current)
    return lines[:limit] or ['Untitled event']


class Canvas:
    def __init__(self):
        self.image = Image.new('P', (600, 448), WHITE)
        self.image.putpalette([channel for rgb in COLORS for channel in rgb] + [0] * (768 - 21))
        self.draw = ImageDraw.Draw(self.image)

    def text(self, x, y, value, size=18, family='sans', color=BLACK, width=None, *, anchor='lt'):
        value = ellipsis(value, width, family, size) if width else clean(value)
        f = font(family, size)
        box = f.getbbox(value, anchor=anchor)
        if x + box[2] > 600 or y + box[3] > 448 or x < 0 or y < 0 or y + box[1] < 0:
            raise ValueError('Text falls outside the panel')
        mask = Image.new('L', (600, 448))
        ImageDraw.Draw(mask).text((x, y), value, font=f, fill=255, anchor=anchor)
        self.image.paste(color, (0, 0), mask.point(lambda alpha: 255 if alpha >= 100 else 0))

    def rect(self, x, y, width, height, color):
        self.draw.rectangle((round(x), round(y), round(x + width - 1), round(y + height - 1)), fill=color)

    def line(self, x1, y1, x2, y2, color=BLACK, width=1):
        self.draw.line((round(x1), round(y1), round(x2), round(y2)), fill=color, width=width)

    def circle(self, x, y, width, height, color, outline=None, stroke=2):
        self.draw.ellipse((round(x), round(y), round(x + width), round(y + height)),
                          fill=color, outline=outline, width=stroke)


def condition(code):
    if code == 0: return 'Clear sky'
    if code in (1, 2): return 'Partly cloudy'
    if code == 3: return 'Overcast'
    if code in (45, 48): return 'Fog'
    if code in (51, 53, 55): return 'Drizzle'
    if code in (56, 57, 66, 67): return 'Freezing rain'
    if code in (61, 63, 65): return 'Rain'
    if code in (71, 73, 75, 77): return 'Snow'
    if code in (80, 81, 82): return 'Rain showers'
    if code in (85, 86): return 'Snow showers'
    if code in (95, 96, 99): return 'Thunderstorms'
    return 'Weather unknown'


def weather_icon(c, code, is_day):
    x, y = 173, 112
    if code in (0, 1, 2):
        c.circle(x + 33, y + 3, 35, 35, YELLOW if is_day else BLUE, BLACK)
        if is_day:
            c.line(x + 50, y - 5, x + 50, y - 13, width=2)
            c.line(x + 72, y + 20, x + 79, y + 20, width=2)
            c.line(x + 66, y, x + 72, y - 6, width=2)
        else:
            c.circle(x + 24, y - 2, 33, 31, WHITE)
    if code == 0:
        return
    c.circle(x + 3, y + 35, 33, 30, WHITE, BLACK)
    c.circle(x + 20, y + 19, 40, 44, WHITE, BLACK)
    c.circle(x + 48, y + 35, 30, 29, WHITE, BLACK)
    c.rect(x + 21, y + 39, 42, 23, WHITE)
    c.line(x + 21, y + 65, x + 61, y + 65, width=2)
    if code in (45, 48):
        c.line(x + 2, y + 72, x + 76, y + 72, BLUE, 2)
        c.line(x + 8, y + 79, x + 68, y + 79, BLUE, 2)
    elif code in (71, 73, 75, 77, 85, 86):
        for dx in (18, 39, 60):
            c.line(x + dx - 3, y + 73, x + dx + 3, y + 79, BLUE, 2)
            c.line(x + dx + 3, y + 73, x + dx - 3, y + 79, BLUE, 2)
    elif code >= 51:
        for dx in (20, 42, 64):
            c.line(x + dx, y + 71, x + dx - 4, y + 80, BLUE, 2)
        if code >= 95:
            c.draw.polygon([(x + 47, y + 62), (x + 39, y + 77), (x + 48, y + 77),
                            (x + 40, y + 91), (x + 58, y + 72), (x + 49, y + 72)], fill=YELLOW)


def skyline(c):
    for x, top, width in [(0, 388, 26), (34, 379, 24), (66, 365, 25), (101, 384, 29),
                          (195, 381, 27), (230, 367, 25), (264, 392, 25)]:
        c.rect(x, top, width, 427 - top, BLUE)
        for wx in range(x + 7, x + width - 4, 9):
            for wy in range(top + 9, 412, 12):
                c.rect(wx, wy, 3, 4, WHITE)
    c.line(163, 356, 163, 431, BLUE, 5)
    c.line(163, 349, 163, 362, BLUE, 2)
    c.circle(148, 372, 30, 10, BLUE)
    c.rect(157, 380, 12, 6, BLUE)
    c.circle(-36, 411, 236, 65, GREEN)
    c.circle(163, 410, 163, 60, GREEN)
    c.rect(0, 435, 289, 13, BLUE)
    for x, y in [(101, 408), (209, 407)]:
        c.line(x, y, x, y + 22, BLACK, 2)
        c.circle(x - 9, y - 11, 19, 20, GREEN)
    c.rect(289, 0, 311, 448, WHITE)
    c.line(289, 24, 289, 424)


def degrees(value):
    return '—' if value is None else str(round(value)) + '°'


def draw_quote(c, quote, top, available):
    """Fit the complete quote and attribution inside only the timed-event area."""
    value = '“' + quote.text + '”'
    width = 247
    for size in range(22, 16, -1):
        lines = wrap(value, width, 'quote', size, limit=12)
        line_height = size + 6
        block_height = len(lines) * line_height + 30
        if ' '.join(lines) == value and block_height <= available - 24:
            break
    else:
        raise ValueError('Quote does not fit the timed-event area')
    y = top + (available - block_height) // 2
    for line in lines:
        c.text(321, y, line, size, 'quote')
        y += line_height
    c.text(321, y + 12, '— ' + quote.author, 14, color=BLUE, width=width)


def render(now, events, weather, calendar_status='live', weather_status='live', city='Toronto'):
    c = Canvas()
    c.text(24, 25, city, 31, 'serif', BLUE, 241)
    if weather:
        temp = degrees(weather['temperature'])
        size = 95
        while size > 48 and font('rounded', size).getlength(temp) > 155:
            size -= 1
        c.text(18, 82, temp, size, 'rounded')
        weather_icon(c, weather['code'], weather['is_day'])
        c.text(24, 195, condition(weather['code']), 25, 'rounded', width=241)
        c.text(24, 233, 'High ' + degrees(weather['high']) + ' / Low ' + degrees(weather['low']), 18, width=241)
        c.text(24, 275, 'Feels ' + degrees(weather['feels_like']), 16, color=BLUE, width=132)
        c.text(168, 275, 'Rain ' + (str(round(weather['rain'])) + '%' if weather['rain'] is not None else '—'),
               16, color=GREEN, width=101)
        remaining = [(ts, temp) for ts, temp in weather['hourly'] if ts >= now.timestamp() and temp is not None]
        future = remaining[::3][:4]
        for x, (timestamp, temp) in zip((24, 88, 152, 216), future):
            hour = datetime.fromtimestamp(timestamp, now.tzinfo)
            label = hour.strftime('%H') + ('+' if hour.date() != now.date() else '')
            c.text(x, 305, label, 13, 'mono')
            c.text(x, 326, degrees(temp), 23, 'rounded', BLUE, 61)
    else:
        c.text(24, 100, 'Weather', 28, 'rounded')
        c.text(24, 144, 'unavailable', 28, 'rounded')
        c.text(24, 219, 'Trying again shortly', 18, width=241)
    skyline(c)
    if weather:
        c.text(12, 436, 'Open-Meteo', 11, color=WHITE)
    c.text(313, 25, now.strftime('%A'), 29, 'rounded', BLUE, 263)
    c.text(313, 66, f'{now.day} {now.strftime("%B %Y")}', 17, width=263)
    all_day, visible, highlighted, hidden_count = agenda(events, now)
    y = 96
    shown_all_day = all_day[:2] if len(all_day) <= 2 else all_day[:1]
    for event in shown_all_day:
        c.text(313, y, 'ALL DAY', 11, 'bold', GREEN)
        c.text(372, y - 1, event.title, 15, width=204)
        y += 20
    if len(all_day) > 2:
        c.text(313, y, f'+{len(all_day) - 1} all-day events', 12, color=GREEN)
        y += 20
    c.line(313, y + 4, 576, y + 4, BLUE, 2)
    top, available = y + 19, 411 - (y + 19)
    row_height = min(73, available // max(1, len(visible)))
    if not visible:
        if calendar_status == 'unavailable':
            c.text(313, top + 15, 'Calendar unavailable', 20, 'rounded', width=263)
        else:
            draw_quote(c, quote_for_day(now.date()), top, available)
    for index, event in enumerate(visible):
        y = top + index * row_height
        selected = highlighted is not None and event.uid == highlighted.uid
        c.text(325 if selected else 313, y, event.start.strftime('%H:%M') + '–' + event.end.strftime('%H:%M'),
               15, 'sans', width=180)
        if selected:
            c.rect(313, y - 2, 4, min(row_height - 6, 58), RED)
            tag = 'NOW' if event.start.timestamp() <= now.timestamp() < event.end.timestamp() else 'NEXT UP'
            c.text(517, y + 2, tag, 13, 'bold', RED, 59)
        x = 325 if selected else 313
        family = 'bold' if selected else 'sans'
        lines = wrap(event.title, 576 - x, family, 18, limit=2)
        for line_index, line in enumerate(lines):
            c.text(x, y + 21 + line_index * 20, line, 18, family, width=576 - x)
        if len(lines) == 1 and event.location and row_height >= 60:
            c.text(x, y + 43, event.location, 13, width=576 - x)
        if index < len(visible) - 1:
            c.line(313, y + row_height - 6, 576, y + row_height - 6)
    if hidden_count:
        c.text(493, 413, f'+{hidden_count} more', 12, width=83)
    warnings = []
    if calendar_status == 'snapshot': warnings.append('Calendar snapshot')
    elif calendar_status == 'cached': warnings.append('Calendar cached')
    elif calendar_status == 'unavailable': warnings.append('Calendar offline')
    if weather_status != 'live': warnings.append('Weather ' + weather_status)
    if warnings:
        c.text(313, 413, ' · '.join(warnings), 11, width=170)
    footer = 'Last refresh ' + now.strftime('%d %b %Y, %H:%M')
    c.text(576 - font('sans', 11).getlength(footer), 429, footer, 11)
    return c.image


def render_tomorrow(now, events, calendar_status='live', fetched_at=None):
    """Full-width agenda; actual fetch time stays separate from the displayed day."""
    c = Canvas()
    day = now.date() + timedelta(days=1)
    c.text(24, 25, 'Tomorrow', 29, 'rounded', BLUE)
    label = day.strftime('%A') + f' · {day.day} ' + day.strftime('%B %Y')
    c.text(576 - font('sans', 15).getlength(label), 35, label, 15)
    c.line(24, 76, 576, 76, BLUE, 2)
    ordered = sorted(events, key=lambda e: (e.start.timestamp(), e.end.timestamp(), e.uid))
    all_day = [e for e in ordered if e.all_day]
    timed = [e for e in ordered if not e.all_day]
    y = 94
    for event in all_day[:2]:
        c.text(24, y, 'ALL DAY', 11, 'bold', GREEN)
        c.text(97, y - 2, event.title, 16, width=479)
        y += 23
    if len(all_day) > 2:
        c.text(24, y, f'+{len(all_day) - 2} all-day events', 12, color=GREEN)
        y += 20
    if calendar_status == 'unavailable':
        c.text(24, 195, 'Calendar unavailable', 25, 'rounded', RED, 552)
        c.text(24, 239, "Tomorrow's calendar could not be loaded.", 17, width=552)
    elif not timed:
        c.text(24, max(y + 35, 190), 'No timed events scheduled' if all_day else 'No events scheduled',
               25, 'rounded', width=552)
    else:
        row_height = min(74, (403 - y) // min(len(timed), 4))
        for index, event in enumerate(timed[:4]):
            top = y + index * row_height
            start = event.start.strftime('%H:%M') if event.start.date() == day else 'Earlier'
            end = event.end.strftime('%H:%M') + ('+' if event.end.date() > day else '')
            c.text(24, top + 5, start + '–' + end, 13, width=99)
            lines = wrap(event.title, 432, 'bold', 18, limit=2)
            for line_index, line in enumerate(lines):
                c.text(144, top + 2 + line_index * 21, line, 18, 'bold', width=432)
            if len(lines) == 1 and event.location and row_height >= 58:
                c.text(144, top + 29, event.location, 13, width=432)
            if index < min(len(timed), 4) - 1:
                c.line(24, top + row_height - 7, 576, top + row_height - 7)
        if len(timed) > 4:
            c.text(496, 405, f'+{len(timed) - 4} more', 12, width=80)
    warning = {'cached': 'Calendar cached', 'snapshot': 'Calendar snapshot', 'unavailable': 'Calendar offline'}.get(calendar_status)
    if warning:
        c.text(24, 406, warning, 11, color=RED if calendar_status == 'unavailable' else BLUE, width=300)
    c.text(24, 429, 'C · Back to today', 11, color=BLUE)
    stamp = fetched_at or now
    footer = 'Last refresh ' + stamp.strftime('%d %b %Y, %H:%M') if calendar_status != 'unavailable' else 'No calendar data available'
    c.text(576 - font('sans', 11).getlength(footer), 429, footer, 11)
    return c.image


def render_status(now, info, last_update=None, last_seen=None):
    """Render recorded timestamps; a status redraw is not a new calendar fetch."""
    c = Canvas()
    c.text(24, 25, 'Display status', 29, 'rounded', BLUE)
    label = now.strftime('%A') + f' · {now.day} ' + now.strftime('%B')
    c.text(576 - font('sans', 15).getlength(label), 35, label, 15)
    c.line(24, 76, 576, 76, BLUE, 2)
    c.text(24, 97, 'Last successful postcard update', 14)
    if last_update:
        c.text(24, 127, f'{last_update.day} ' + last_update.strftime('%B %Y'), 30, 'rounded')
        c.text(24, 169, last_update.strftime('%H:%M'), 23)
    else:
        c.text(24, 132, 'No recorded update', 25, 'rounded')
    reachable = last_seen is not None and 0 <= (now - last_seen).total_seconds() <= 60
    values = [('Mac mini', 'Reachable' if reachable else 'Unavailable', GREEN if reachable else RED)]
    for key, title in (('calendar', 'Calendar'), ('weather', 'Weather')):
        status = info.get(key, 'unavailable')
        stamp = info.get(key + '_fetched_at')
        try:
            stamp = datetime.fromisoformat(stamp).astimezone(now.tzinfo) if stamp else None
        except (ValueError, TypeError):
            stamp = None
        value = 'Unavailable'
        if status in ('live', 'cached') and stamp:
            value = ('Fetched ' if status == 'live' else 'Cached · ') + stamp.strftime('%d %b, %H:%M')
        elif status == 'snapshot':
            value = 'Calendar snapshot'
        values.append((title, value, BLACK))
    interval = info.get('publish_interval_seconds', 1800)
    values.append(('Automatic refresh', f'Every {interval / 60:g} minutes', BLACK))
    for index, (title, value, color) in enumerate(values):
        y = 225 + index * 43
        c.text(24, y, title, 16)
        c.text(576 - font('sans', 15).getlength(value), y + 1, value, 15, color=color)
        if index == 0 and last_seen:
            label = ('Checked ' if reachable else 'Last seen ') + last_seen.strftime('%d %b, %H:%M')
            c.text(576 - font('sans', 11).getlength(label), y + 19, label, 11, color=color)
        if index < 3:
            c.line(24, y + 35, 576, y + 35)
    c.text(24, 429, 'A · Refresh   C · Today', 11, color=BLUE)
    footer = 'Status as of ' + now.strftime('%d %b, %H:%M')
    c.text(576 - font('sans', 11).getlength(footer), 429, footer, 11)
    return c.image
