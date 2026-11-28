"""Quote rotation, calendar transitions, and complete text in the native panel."""

from datetime import datetime, timedelta
import unittest
from unittest.mock import patch
from zoneinfo import ZoneInfo

from toronto_postcard.model import Event
from toronto_postcard.quotes import QUOTES, quote_for_day
from toronto_postcard.render import Canvas, font, render


ZONE = ZoneInfo('America/Toronto')
NOW = datetime(2026, 10, 16, 19, tzinfo=ZONE)


def all_day_events(count):
    start = NOW.replace(hour=0)
    return [Event(str(i), 'All-day entry ' + str(i), start,
                  start + timedelta(days=1), True) for i in range(count)]


class QuoteTests(unittest.TestCase):
    def test_daily_rotation_visits_all_ten_and_survives_refreshes(self):
        self.assertEqual(len(QUOTES), 10)
        self.assertEqual(len({q.text for q in QUOTES}), 10)
        days = [NOW.date() + timedelta(days=i) for i in range(10)]
        self.assertEqual(set(quote_for_day(day) for day in days), set(QUOTES))
        self.assertEqual(quote_for_day(NOW.date()), quote_for_day((NOW + timedelta(days=10)).date()))
        for hour in (0, 12, 23):
            self.assertEqual(quote_for_day(NOW.replace(hour=hour).date()), quote_for_day(NOW.date()))
        # A Toronto date, rather than its UTC date, determines the evening selection.
        evening = NOW.replace(hour=23, minute=30)
        self.assertNotEqual(quote_for_day(evening.date()),
                            quote_for_day(evening.astimezone(ZoneInfo('UTC')).date()))
        for quote in QUOTES:
            self.assertTrue(quote.author and quote.source and quote.url.startswith('https://'))

    def test_each_quote_fits_in_full_with_all_day_overflow(self):
        original_text = Canvas.text
        calls = []

        def record(canvas, x, y, value, size=18, family='sans', color=0, width=None):
            calls.append((x, y, value, size, family, width))
            return original_text(canvas, x, y, value, size, family, color, width)

        for index, quote in enumerate(QUOTES):
            for count in (0, 1, 2, 4):
                with self.subTest(quote_index=index, all_day_count=count):
                    calls.clear()
                    with patch('toronto_postcard.render.quote_for_day', return_value=quote), \
                         patch.object(Canvas, 'text', new=record):
                        image = render(NOW, all_day_events(count), None)
                    lines = [call for call in calls if call[4] == 'quote']
                    self.assertEqual(' '.join(call[2] for call in lines), '“' + quote.text + '”')
                    for x, y, value, size, family, width in lines:
                        bounds = font(family, size).getbbox(value, anchor='lt')
                        self.assertGreaterEqual(x, 313)
                        self.assertGreaterEqual(y, 115 + min(count, 2) * 20)
                        self.assertLessEqual(x + bounds[2], 576)
                        self.assertLessEqual(y + bounds[3], 411)
                    author = '— ' + quote.author
                    self.assertTrue(any(call[2] == author for call in calls))
                    self.assertLessEqual(font('sans', 14).getlength(author), 247)
                    self.assertEqual((image.size, image.mode), ((600, 448), 'P'))
                    self.assertLessEqual(image.getextrema()[1], 6)

    def test_quotes_wait_until_last_event_ends_and_new_events_restore_agenda(self):
        ongoing = Event('ongoing', 'Still in progress', NOW - timedelta(minutes=30),
                        NOW + timedelta(minutes=30))
        upcoming = Event('new', 'Added later', NOW + timedelta(hours=1), NOW + timedelta(hours=2))
        ended = Event('ended', 'Finished', NOW - timedelta(hours=1), NOW)
        for events, expected in (([ongoing], False), ([upcoming], False),
                                 ([ended], True), ([], True),
                                 (all_day_events(2), True), ([ended, upcoming], False)):
            with self.subTest(event_ids=[event.uid for event in events]), \
                 patch('toronto_postcard.render.draw_quote') as draw:
                render(NOW, events, None)
                self.assertEqual(draw.called, expected)

    def test_unavailable_calendar_keeps_warning_and_snapshot_keeps_label(self):
        for status, expected in (('unavailable', False), ('snapshot', True), ('cached', True)):
            with self.subTest(status=status), patch('toronto_postcard.render.draw_quote') as draw:
                render(NOW, [], None, calendar_status=status)
                self.assertEqual(draw.called, expected)

    def test_date_all_day_weather_and_footer_pixels_are_preserved(self):
        events = all_day_events(2)
        upcoming = Event('next', 'Upcoming', NOW + timedelta(hours=1), NOW + timedelta(hours=2))
        quote_image = render(NOW, events, None)
        agenda_image = render(NOW, events + [upcoming], None)
        for bounds in ((0, 0, 290, 448), (290, 0, 600, 146), (290, 411, 600, 448)):
            with self.subTest(bounds=bounds):
                self.assertEqual(quote_image.crop(bounds).tobytes(), agenda_image.crop(bounds).tobytes())


if __name__ == '__main__':
    unittest.main()
