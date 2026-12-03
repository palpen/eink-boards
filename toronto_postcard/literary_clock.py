"""An offline clock face with attributed exact-minute book passages."""

from dataclasses import dataclass
from datetime import date, datetime, timedelta
from functools import cache
import json
from pathlib import Path
from urllib.parse import urlparse

from .night_quotes import night_quote
from .render import BLACK, BLUE, RED, WHITE, Canvas, font


@dataclass(frozen=True)
class Passage:
    minute: int
    before: str
    time_words: str
    after: str
    author: str
    book: str
    source: str


ALICE = ('Lewis Carroll', 'Alice’s Adventures in Wonderland', 'https://www.gutenberg.org/ebooks/28885')
VERNE = ('Jules Verne', 'Around the World in Eighty Days', 'https://www.gutenberg.org/ebooks/103')
DICKENS = ('Charles Dickens', 'A Christmas Carol', 'https://www.gutenberg.org/ebooks/19337')
SALA = ('George Augustus Sala', 'Twice Round the Clock', 'https://www.gutenberg.org/ebooks/69402')

# The assigned hour follows the scene's context. Dickens' midnight bell is
# explicit; for ambiguous passages do not create a second AM/PM match.
PASSAGES = (
    Passage(0, '…regularly up to ', 'twelve', '; then stopped.', *DICKENS),
    Passage(60, '…when the bell tolled ', 'one', '.', *DICKENS),
    Passage(420, '…London’s sayings and doings, acts and deeds, seemings and aspects, at ',
            'seven o’clock in the morning', '.', *SALA),
    Passage(540, '…suppose it were ', 'nine o’clock in the morning', ', just time to begin lessons…', *ALICE),
    Passage(810, '', 'Half-past one', ', time for dinner!', *ALICE),
    Passage(1080, 'It’s always ', 'six o’clock', ' now.', *ALICE),
    Passage(1240, 'Phileas Fogg and his servant seated themselves in a first-class carriage at ',
            'twenty minutes before nine', '; …', *VERNE),
    Passage(1245, '…at ', 'a quarter before nine p.m.', ' Good-bye, gentlemen.', *VERNE),
    Passage(1320, 'To-night, at home, at ', 'ten o’clock', '.', 'E. Phillips Oppenheim',
            'An Amiable Charlatan', 'https://www.gutenberg.org/ebooks/9664'),
)

LOCAL_CORPUS = Path(__file__).resolve().parents[1] / 'data' / 'literary-clock-local.json'


def read_minute_corpus(path: Path) -> dict[int, Passage]:
    """Load a complete ordered corpus; reject gaps and malformed attributions."""
    rows = json.loads(path.read_text(encoding='utf-8'))
    if not isinstance(rows, list) or len(rows) != 1440:
        raise ValueError('Literary clock corpus must have all 1,440 minutes')
    result = {}
    for minute, row in enumerate(rows):
        passage = Passage(**row)
        if type(passage.minute) is not int or passage.minute != minute:
            raise ValueError(f'Expected literary clock minute {minute}')
        if not all(isinstance(v, str) for v in
                   (passage.before, passage.time_words, passage.after,
                    passage.author, passage.book, passage.source)):
            raise ValueError(f'Invalid text in literary clock minute {minute}')
        if (not all(v.strip() for v in (passage.time_words, passage.author, passage.book))
                or urlparse(passage.source).scheme != 'https'
                or not urlparse(passage.source).hostname):
            raise ValueError(f'Missing quote or attribution at minute {minute}')
        result[minute] = passage
    return result


@cache
def _corpus_version(path: Path, mtime_ns: int, size: int) -> dict[int, Passage]:
    return read_minute_corpus(path)


def passage_at(now: datetime) -> Passage | None:
    """Return only an exact minute match; never carry a quote forward."""
    minute = now.hour * 60 + now.minute
    try:
        info = LOCAL_CORPUS.stat()
    except FileNotFoundError:
        return next((p for p in PASSAGES if p.minute == minute), None)
    return _corpus_version(LOCAL_CORPUS, info.st_mtime_ns, info.st_size).get(minute)


def clock_label(minute: int) -> str:
    hour, minute = divmod(minute, 60)
    return f'{hour % 12 or 12}:{minute:02d} {"AM" if hour < 12 else "PM"}'


def _lines(parts, size, width, *, bold_color=None):
    """Wrap a single paragraph, preserving emphasis across line breaks."""
    import re

    face = font('quote', size)
    bold_faces = {bold_color: font('serif', size)} if bold_color is not None else {}
    lines, line, used, space = [], [], 0.0, False
    gap = face.getlength(' ')
    for value, color in parts:
        for word in re.findall(r'\s+|\S+', value):
            if word.isspace():
                space = True
                continue
            # Punctuation can follow a highlighted run without a new space.
            w = bold_faces.get(color, face).getlength(word)
            if w > width:
                return None
            if space and line:
                if used + gap + w > width:
                    lines.append(line)
                    line, used = [], 0.0
                else:
                    used += gap
            if used + w > width:
                return None  # Retry at a smaller type size instead of splitting a word.
            line.append((used, word, color))
            used += w
            space = False
    if line:
        lines.append(line)
    return lines


QUOTE_LEFT = 45
QUOTE_WIDTH = 510
QUOTE_TOP = 30
QUOTE_HEIGHT = 317
QUOTE_MAX_SIZE = 72


def _fit_quote(parts, available_height=QUOTE_HEIGHT, max_size=QUOTE_MAX_SIZE, *, bold_color=None):
    """Use the largest size that fits the available width and height."""
    for size in range(max_size, 19, -1):
        lines = _lines(parts, size, QUOTE_WIDTH, bold_color=bold_color)
        step = size + max(7, round(size * 0.16))
        if lines:
            height = size + (len(lines) - 1) * step
            if height <= available_height:
                return lines, size, step, height
    raise ValueError('Literary passage does not fit the panel')


def _draw_quote(c, parts, top=QUOTE_TOP, available_height=QUOTE_HEIGHT, max_size=QUOTE_MAX_SIZE,
               *, bold_color=None):
    lines, size, step, height = _fit_quote(parts, available_height, max_size, bold_color=bold_color)
    top += (available_height - height) // 2
    first_baseline = top - font('quote', size).getbbox('H', anchor='ls')[1]
    for index, line in enumerate(lines):
        for x, word, color in line:
            family = 'serif' if color == bold_color else 'quote'
            c.text(QUOTE_LEFT + round(x), first_baseline + index * step,
                   word, size, family, color, anchor='ls')


def _draw_attribution(c, author, book, top, *, right_aligned=False):
    if right_aligned:
        x, anchor = QUOTE_LEFT + QUOTE_WIDTH, 'rt'
        items = [(top, author, 22, 'bold'), (top + 25, book, 19, 'quote-italic')]
    else:
        x, anchor = QUOTE_LEFT, 'lt'
        items = [(top, author, 19, 'bold'), (top + 28, book, 16, 'quote')]
    for y, value, size, family in items:
        while size > 12 and font(family, size).getlength(value) > QUOTE_WIDTH:
            size -= 1
        c.text(x, y, value, size, family, width=QUOTE_WIDTH, anchor=anchor)


def render_literary_clock(now: datetime):
    """Render only the quote, author and book, with the time highlighted inline."""
    if now.tzinfo is None or now.utcoffset() is None:
        raise ValueError('Literary clock needs a local timezone-aware time')
    passage = passage_at(now)
    c = Canvas()
    if not passage:
        return c.image  # A missing exact minute never shows unrelated text.
    _draw_quote(c, [('“' + passage.before, BLACK), (passage.time_words, RED),
                   (passage.after + '”', BLACK)], bold_color=RED)
    _draw_attribution(c, passage.author, passage.book, 379, right_aligned=True)
    return c.image


def clock_phase(now: datetime, slots: range | None) -> str:
    if slots is None:
        return 'clock'
    minute = now.hour * 60 + now.minute
    if not slots.start <= minute < slots.stop:
        return 'quiet-hours'
    return 'good-night' if minute >= slots[-1] else 'clock'


def render_good_night(evening: date, wake_minute: int):
    c = Canvas()
    c.text(QUOTE_LEFT, 35, 'Good night', 49, 'serif', BLUE)
    c.circle(510, 37, 41, 41, BLUE)
    c.circle(523, 31, 38, 38, WHITE)
    quote = night_quote(evening)
    _draw_quote(c, [('“' + quote.text + '”', BLACK)], 104, 165, 41)
    _draw_attribution(c, quote.author, quote.source, 288)
    c.line(QUOTE_LEFT, 366, QUOTE_LEFT + QUOTE_WIDTH, 366, BLUE, 2)
    morning = evening + timedelta(days=1)
    c.text(QUOTE_LEFT, 393, 'Next refresh', 18, 'bold')
    label = f'{morning:%a, %b} {morning.day} · {clock_label(wake_minute)}'
    c.text(QUOTE_LEFT + QUOTE_WIDTH, 388, label, 24, 'sans', BLUE, anchor='rt')
    return c.image
