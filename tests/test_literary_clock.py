"""Checks for the offline clock and per-display publisher selection."""

from datetime import datetime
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
from toronto_postcard.configuration import validate_config
from toronto_postcard.literary_clock import PASSAGES, clock_label, passage_at, render_literary_clock


def target(name, **settings):
    return {'name': name, 'host': name + '.local', 'user': 'pi',
            'identity_file': 'key', 'known_hosts_file': 'hosts', **settings}


def when(hour, minute):
    return datetime(2026, 11, 30, hour, minute, tzinfo=ZoneInfo('America/Toronto'))


class ClockTests(unittest.TestCase):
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
        calls = [x.args for x in canvas.return_value.text.call_args_list]
        self.assertEqual([x[2] for x in calls], ['“I', 'woke', 'at', '2:31', 'a.m.', '.”',
                                                  'Author', 'Book'])
        self.assertTrue(all(x[3] == literary_clock.QUOTE_MAX_SIZE for x in calls[:-2]))
        self.assertEqual(calls[3][5], literary_clock.BLUE)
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
