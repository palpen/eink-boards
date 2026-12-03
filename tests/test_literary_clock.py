"""Checks for the offline clock and per-display publisher selection."""

from datetime import date, datetime, timedelta
import hashlib
import io
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch
from zoneinfo import ZoneInfo

from receiver.receive import validate
from toronto_postcard import devices, literary_clock, publisher
from toronto_postcard.configuration import literary_clock_slots, validate_config
from toronto_postcard.literary_clock import PASSAGES, clock_label, passage_at, render_literary_clock
from toronto_postcard.night_quotes import NIGHT_QUOTES, night_quote


def target(name, **settings):
    return {'name': name, 'host': name + '.local', 'user': 'pi',
            'identity_file': 'key', 'known_hosts_file': 'hosts', **settings}


def when(hour, minute):
    return datetime(2026, 11, 30, hour, minute, tzinfo=ZoneInfo('America/Toronto'))


class ClockTests(unittest.TestCase):
    hours = {'publisher_intervals_seconds': {'literary-clock': 300},
             'literary_clock_waking_hours': {'start': '06:30', 'end': '23:00'}}

    def test_every_bedtime_card_fits_and_uses_one_quote_per_evening(self):
        first = date(2026, 12, 31)
        dates = [first + timedelta(days=i) for i in range(len(NIGHT_QUOTES))]
        self.assertEqual(len({night_quote(day).text for day in dates}), len(dates))
        self.assertEqual(night_quote(first), night_quote(first + timedelta(days=len(dates))))
        for day in dates:
            frame = literary_clock.render_good_night(day, 390)
            self.assertEqual(validate(publisher._png(frame)).size, (600, 448))
        with patch.object(literary_clock, 'Canvas') as canvas:
            literary_clock.render_good_night(first, 390)
        text = [call.args[2] for call in canvas.return_value.text.call_args_list]
        for value in ('Good night', night_quote(first).author, night_quote(first).source,
                      'Next refresh', 'Fri, Jan 1 · 6:30 AM'):
            self.assertIn(value, text)

    def test_clock_schedule_validates_and_quiet_hours_cover_both_dst_folds(self):
        for overrides in ({'literary_clock_waking_hours': {'start': '06:60', 'end': '23:00'}},
                          {'literary_clock_waking_hours': {'start': '23:00', 'end': '06:30'}},
                          {'literary_clock_waking_hours': {'start': '06:30'}},
                          {'publisher_intervals_seconds': {'literary-clock': 301}}):
            with self.subTest(overrides=overrides), self.assertRaises(ValueError):
                validate_config({**self.hours, **overrides})
        slots = literary_clock_slots(self.hours)
        zone = ZoneInfo('America/Toronto')
        for fold in (0, 1):
            repeated_hour = datetime(2026, 11, 1, 1, 30, tzinfo=zone, fold=fold)
            self.assertEqual(literary_clock.clock_phase(repeated_hour, slots), 'quiet-hours')
        self.assertEqual(literary_clock.clock_phase(datetime(2026, 3, 8, 6, 30, tzinfo=zone), slots), 'clock')

    def test_last_slot_sends_night_card_and_quiet_runs_preserve_it_until_morning(self):
        with tempfile.TemporaryDirectory() as directory:
            config = Path(directory) / 'config.json'
            config.write_text(json.dumps({**self.hours, 'targets': [target('clock', board='literary-clock')]}))
            state = config.parent / '.state/publishers/literary-clock'

            def acknowledge(command, **kw):
                digest = hashlib.sha256(kw['input']).hexdigest()
                reply = json.dumps({'status': 'displayed', 'sha256': digest}).encode()
                return subprocess.CompletedProcess(command, 0, reply)

            with patch.object(publisher, 'datetime') as time, \
                 patch.object(publisher.subprocess, 'run', side_effect=acknowledge) as deliver, \
                 patch('sys.stdout', new_callable=io.StringIO):
                time.now.return_value = when(22, 55)
                expected = publisher._png(literary_clock.render_good_night(when(22, 55).date(), 390))
                self.assertEqual(publisher.run(config, board_scope='literary-clock'), 0)
                self.assertEqual(deliver.call_args.kwargs['input'], expected)
                for hour, minute in [(23, 0), (23, 59), (0, 0), (6, 29)]:
                    time.now.return_value = when(hour, minute)
                    with patch.object(publisher, 'render_literary_clock') as clock, \
                         patch.object(publisher, 'render_good_night') as night:
                        self.assertEqual(publisher.run(config, board_scope='literary-clock'), 0)
                        night.assert_not_called()
                        clock.assert_not_called()
                    result = json.loads((state / 'status.json').read_text())['targets'][0]
                    self.assertEqual(result['status'], 'quiet-hours')
                    self.assertEqual((state / 'literary-clock.png').read_bytes(), expected)
                self.assertEqual(deliver.call_count, 1)
                time.now.return_value = when(6, 30)
                self.assertEqual(publisher.run(config, board_scope='literary-clock'), 0)
                self.assertEqual(deliver.call_count, 2)
                self.assertNotEqual(deliver.call_args.kwargs['input'], expected)

    def test_slow_postcard_or_late_wake_cannot_send_clock_across_cutoff(self):
        with tempfile.TemporaryDirectory() as directory:
            config = Path(directory) / 'config.json'
            config.write_text(json.dumps({**self.hours, 'targets': [
                target('postcard'), target('clock', board='literary-clock')]}))
            payload = b'fixture-postcard'
            reply = json.dumps({'status': 'displayed', 'sha256': hashlib.sha256(payload).hexdigest()})
            ack = subprocess.CompletedProcess([], 0, reply.encode())
            cases = [(when(22, 55), when(23, 0), 'quiet-hours'),
                     (when(23, 5), when(23, 5), 'quiet-hours'),
                     (when(22, 59), when(22, 59), 'window-ending'),
                     (when(22, 54), when(22, 54), 'waiting-for-slot')]
            for started, dispatched, status in cases:
                with self.subTest(started=started, dispatched=dispatched), \
                     patch.object(publisher, 'datetime') as time, \
                     patch.object(publisher, '_postcard', return_value=(payload, None, {})), \
                     patch.object(publisher.subprocess, 'run', return_value=ack) as send, \
                     patch('sys.stdout', new_callable=io.StringIO):
                    time.now.side_effect = [started, dispatched]
                    self.assertEqual(publisher.run(config), 0)
                    self.assertEqual(send.call_count, 1)
                    self.assertIn('pi@postcard.local', send.call_args.args[0])
                    targets = json.loads((config.parent / '.state/status.json').read_text())['targets']
                    self.assertEqual([t['status'] for t in targets], ['displayed', status])

    def test_starter_selection_is_exact_and_never_carries_forward(self):
        with patch.object(literary_clock, 'LOCAL_CORPUS', Path('/nonexistent/literary-clock.json')):
            self.assertEqual(passage_at(when(18, 0)).time_words, 'six o’clock')
            self.assertIsNone(passage_at(when(18, 20)))
            self.assertIsNone(passage_at(when(20, 44)))
            self.assertEqual(passage_at(when(20, 45)).minute, 1245)
            self.assertIsNone(passage_at(when(19, 0)))
        self.assertEqual(clock_label(0), '12:00 AM')
        self.assertEqual(clock_label(720), '12:00 PM')

    def test_complete_corpus_exact_lookup_and_validation(self):
        with tempfile.TemporaryDirectory() as directory:
            corpus = Path(directory) / 'literal.json'
            rows = [dict(minute=i, before='The clock said ', time_words=clock_label(i),
                         after='.', author='Fixture author', book='Fixture book',
                         source='https://example.org/book') for i in range(1440)]
            corpus.write_text(json.dumps(rows))
            with patch.object(literary_clock, 'LOCAL_CORPUS', corpus):
                for i in range(1440):
                    self.assertEqual(passage_at(when(*divmod(i, 60))).minute, i)
                rows[17]['minute'] = 16
                corpus.write_text(json.dumps(rows))
                with self.assertRaisesRegex(ValueError, 'Expected literary clock minute 17'):
                    passage_at(when(0, 17))

    def test_receiver_accepts_starter_frames(self):
        for minute in [p.minute for p in PASSAGES] + [371, 1100, 1439]:
            with self.subTest(minute=minute):
                frame = publisher._png(render_literary_clock(when(*divmod(minute, 60))))
                self.assertEqual(validate(frame).size, (600, 448))
                self.assertEqual(validate(frame).mode, 'P')
        with self.assertRaises(ValueError):
            render_literary_clock(datetime(2026, 11, 30, 18))

    def test_minimal_frame_draws_only_quote_and_attribution(self):
        passage = literary_clock.Passage(151, 'I woke at ', '2:31 a.m.', '.',
                                         'Author', 'Book', 'https://example.org/book')
        with patch.object(literary_clock, 'passage_at', return_value=passage), \
             patch.object(literary_clock, 'Canvas') as canvas:
            render_literary_clock(when(2, 31))
        draws = canvas.return_value.text.call_args_list
        calls = [draw.args for draw in draws]
        self.assertEqual([x[2] for x in calls], ['“I', 'woke', 'at', '2:31', 'a.m.', '.”',
                                                  'Author', 'Book'])
        self.assertTrue(all(x[3] == literary_clock.QUOTE_MAX_SIZE for x in calls[:-2]))
        for i, draw in enumerate(calls[:-2]):
            style = ('serif', literary_clock.RED) if i in (3, 4) else ('quote', literary_clock.BLACK)
            self.assertEqual(draw[4:], style)
        self.assertEqual(calls[-2][:2], (555, 379))
        self.assertEqual(calls[-1][:2], (555, 404))
        self.assertEqual(calls[-1][4], 'quote-italic')
        self.assertTrue(all(draw.kwargs['anchor'] == 'rt' for draw in draws[-2:]))
        canvas.return_value.line.assert_not_called()

    def test_long_quote_shrinks_to_fit(self):
        text = 'A long passage with several words and a great many lines. ' * 4
        lines, size, _, height = literary_clock._fit_quote([(text, literary_clock.BLACK)])
        self.assertGreater(len(lines), 2)
        self.assertLess(size, literary_clock.QUOTE_MAX_SIZE)
        self.assertLessEqual(height, literary_clock.QUOTE_HEIGHT)

    def test_clock_only_never_touches_private_sources_and_still_uses_normal_receiver(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            config = root / 'config.json'
            config.write_text(json.dumps({'targets': [target('clock', board='literary-clock')]}))

            def reply(command, **kw):
                validate(kw['input'])
                digest = hashlib.sha256(kw['input']).hexdigest()
                return subprocess.CompletedProcess(command, 0,
                    json.dumps({'status': 'displayed', 'sha256': digest}).encode())

            with patch.object(publisher, 'load_calendar') as calendar, \
                 patch.object(publisher, 'load_weather') as weather, \
                 patch.object(publisher.subprocess, 'run', side_effect=reply) as deliver, \
                 patch('sys.stdout', new_callable=io.StringIO):
                self.assertEqual(publisher.run(config), 0)
                self.assertEqual(deliver.call_count, 1)
                calendar.assert_not_called()
                weather.assert_not_called()
            self.assertEqual(json.loads((root / '.state/status.json').read_text())['targets'][0]['status'], 'displayed')
            self.assertTrue((root / '.state/literary-clock.png').is_file())

    def test_mixed_layouts_render_separate_previews(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            config = root / 'config.json'
            config.write_text(json.dumps({'targets': [target('legacy'), target('clock', board='literary-clock')]}))
            with patch.object(publisher, 'load_calendar', return_value=([], 'unavailable')), \
                 patch.object(publisher, 'load_weather', return_value=(None, 'unavailable')), \
                 patch.object(publisher.subprocess, 'run') as deliver, \
                 patch('sys.stdout', new_callable=io.StringIO):
                self.assertEqual(publisher.run(config, push=False), 0)
                deliver.assert_not_called()
            state = root / '.state'
            postcard = (state / 'toronto-postcard.png').read_bytes()
            clock = (state / 'literary-clock.png').read_bytes()
            self.assertNotEqual(postcard, clock)
            self.assertEqual((state / 'latest.png').read_bytes(), postcard)

    def test_failed_postcard_does_not_prevent_clock_delivery(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            config = root / 'config.json'
            config.write_text(json.dumps({'targets': [target('legacy'), target('clock', board='literary-clock')]}))
            with patch.object(publisher, 'load_calendar', side_effect=OSError), \
                 patch.object(publisher.subprocess, 'run',
                     side_effect=lambda cmd, **kw: subprocess.CompletedProcess(cmd, 0, json.dumps({
                        'status': 'displayed', 'sha256': hashlib.sha256(kw['input']).hexdigest()}).encode())) as deliver, \
                 patch('sys.stdout', new_callable=io.StringIO):
                self.assertEqual(publisher.run(config), 1)
                self.assertEqual(deliver.call_count, 1)
            statuses = json.loads((root / '.state/status.json').read_text())['targets']
            self.assertEqual([t['status'] for t in statuses], ['error', 'displayed'])

    def test_board_cli_does_not_change_other_targets_or_accept_incompatible_buttons(self):
        with tempfile.TemporaryDirectory() as directory:
            config = Path(directory) / 'config.json'
            original = {'targets': [target('legacy'), target('new')]}
            config.write_text(json.dumps(original))
            prefix = ['--config', str(config), 'set-board', 'new']
            with patch('sys.stdout', new_callable=io.StringIO):
                self.assertEqual(devices.main(prefix + ['literary-clock']), 0)
            saved = json.loads(config.read_text())
            self.assertEqual(saved['targets'][0], original['targets'][0])
            self.assertEqual(saved['targets'][1]['board'], 'literary-clock')
            saved['targets'][1].update(buttons_enabled=True, control_identity_file='control')
            with self.assertRaisesRegex(ValueError, 'Button views'):
                validate_config(saved)
            saved['targets'][1].update(board='invalid', buttons_enabled=False)
            with self.assertRaisesRegex(ValueError, 'Unknown board'):
                validate_config(saved)
