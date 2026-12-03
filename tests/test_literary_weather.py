import hashlib
import io
import json
import subprocess
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import patch
from urllib.parse import parse_qs, urlparse
from zoneinfo import ZoneInfo

from toronto_postcard import publisher, sources
from toronto_postcard.literary_weather import Reading, match_weather, matching_passages, render_literary_weather
from toronto_postcard.weather_passages import PASSAGES


NOW = datetime(2026, 7, 10, 14, tzinfo=ZoneInfo('America/Toronto'))


def sample(**values):
    return {'observed_at': NOW.timestamp(), 'code': 0, 'is_day': True,
            'temperature': 22, **values}


class LiteraryWeatherTests(unittest.TestCase):
    def test_dominant_condition_and_legacy_cache(self):
        cases = [
            ('thunder', dict(code=95, wind_kmh=50, humidity=99)),
            ('rain', dict(code=65, wind_kmh=45, humidity=99)),
            ('rain', dict(code=67, temperature=0, snowfall_cm=0.1, rain_mm=0.5)),
            ('mixed', dict(code=63, snowfall_cm=0.1, showers_mm=0.2)),
            ('wet snow', dict(code=71, temperature=1, humidity=95)),
            ('snow', dict(code=75, temperature=-8)),
            ('snow', dict(code=77, temperature=0)),
            ('fog', dict(code=48, humidity=99)),
            ('wind', dict(wind_kmh=27, humidity=80)),
            ('humid', dict(temperature=26, humidity=78)),
            ('dry', dict(temperature=10, humidity=26)),
            ('sun', dict(temperature=2, humidity=98)),
            ('sun', dict()),  # Previously cached weather has no humidity or wind.
            ('clear night', dict(is_day=False)),
            ('heat', dict(temperature=33, humidity=50)),
            ('cold', dict(temperature=-18)),
            ('cloud', dict(code=3)),
        ]
        for expected, values in cases:
            with self.subTest(expected=expected, values=values):
                self.assertEqual(match_weather(sample(**values), NOW, 43).passage.condition, expected)
        self.assertIsNone(match_weather(None, NOW, 43).passage)
        unknown = match_weather(sample(code=100, wind_kmh=30), NOW, 43)
        self.assertIsNone(unknown.passage)

    def test_seasons_follow_reading_in_local_time_and_hemisphere(self):
        for month, hour, temp, season in [(1, 9, -2, 'winter'), (4, 12, 14, 'spring'),
                                          (7, 14, 24, 'summer'), (10, 16, 13, 'autumn')]:
            when = NOW.replace(month=month, hour=hour)
            values = sample(observed_at=when.timestamp(), temperature=temp)
            with self.subTest(season=season):
                reading = match_weather(values, NOW, 43)
                self.assertIn(season, reading.passage.requires)
                self.assertEqual(reading.time, when)
                self.assertEqual(match_weather(values, NOW, 43), reading)
        winter = sample(observed_at=NOW.replace(hour=9).timestamp(), temperature=3)
        self.assertIn('winter', match_weather(winter, NOW, -34).passage.requires)

    def test_every_condition_rotates_through_eligible_passages_in_each_season(self):
        cases = {'rain': dict(code=63), 'snow': dict(code=73, temperature=-3),
                 'wet snow': dict(code=73, temperature=1), 'mixed': dict(code=63, rain_mm=.2, snowfall_cm=.1),
                 'fog': dict(code=45), 'thunder': dict(code=95), 'wind': dict(wind_kmh=32),
                 'sun': dict(code=0), 'cloud': dict(code=3), 'clear night': dict(code=0, is_day=False),
                 'dry': dict(humidity=25), 'humid': dict(humidity=85), 'heat': dict(temperature=33),
                 'cold': dict(temperature=-15)}
        self.assertEqual(set(cases), {p.condition for p in PASSAGES})
        self.assertEqual(len(PASSAGES), len({p.text for p in PASSAGES}))
        for month in (1, 4, 7, 10):
            for category, values in cases.items():
                with self.subTest(month=month, category=category):
                    start = NOW.replace(month=month)
                    _, _, pool = matching_passages(sample(observed_at=start.timestamp(), **values), start, 43)
                    minimum = {'rain': 9, 'snow': 8}.get(category, 5)
                    self.assertGreaterEqual(len(pool), minimum)
                    history, seen = {}, []
                    for i in range(len(pool) + 1):
                        reading = sample(observed_at=(start + timedelta(minutes=i)).timestamp(), **values)
                        result = match_weather(reading, start, 43, history)
                        self.assertEqual(result, match_weather(reading, start, 43, history))
                        self.assertEqual(result.passage.condition, category)
                        seen.append(result.passage)
                    self.assertEqual(set(seen[:-1]), set(pool))
                    self.assertEqual(seen[-1], seen[0])

    def test_rotation_survives_other_weather_previews_and_failed_delivery(self):
        with tempfile.TemporaryDirectory() as directory:
            config = Path(directory) / 'config.json'
            target = {'name': 'test', 'user': 'pi', 'host': 'test.invalid', 'identity_file': 'key',
                      'known_hosts_file': 'pins', 'board': 'literary-weather'}
            config.write_text(json.dumps({'targets': [target]}))
            state = config.parent / '.state/publishers/literary-weather'
            history_file = state / 'weather-passage-history.json'

            def acknowledge(command, **kw):
                ack = {'status': 'displayed', 'sha256': hashlib.sha256(kw['input']).hexdigest()}
                return subprocess.CompletedProcess(command, 0, json.dumps(ack).encode())

            def run(push=True):
                return publisher.run(config, push=push, board_scope='literary-weather')

            with patch.object(publisher.subprocess, 'run', side_effect=acknowledge) as ssh, \
                    patch.object(publisher, 'load_weather') as get, patch('sys.stdout', new_callable=io.StringIO):
                get.return_value = sample(code=63), 'live'
                self.assertEqual(run(), 0)
                first = json.loads(history_file.read_text())['rain']['recent']
                get.return_value = sample(code=0), 'live'
                self.assertEqual(run(), 0)
                self.assertEqual(json.loads(history_file.read_text())['rain']['recent'], first)
                get.return_value = sample(code=63, observed_at=NOW.timestamp() + 3600), 'live'
                before = history_file.read_bytes()
                self.assertEqual(run(push=False), 0)
                preview = (state / 'literary-weather.png').read_bytes()
                ssh.side_effect = OSError
                self.assertEqual(run(), 1)
                self.assertEqual(history_file.read_bytes(), before)
                ssh.side_effect = acknowledge
                self.assertEqual(run(), 0)
                self.assertEqual(ssh.call_args.kwargs['input'], preview)
                recent = json.loads(history_file.read_text())['rain']['recent']
                self.assertEqual(recent[:-1], first)
                self.assertNotIn(recent[-1], first)
                self.assertEqual(run(), 0)
                self.assertEqual(json.loads(history_file.read_text())['rain']['recent'], recent)

    def test_all_passages_render_and_have_chapter_links(self):
        for passage in PASSAGES:
            with self.subTest(passage=passage.text):
                self.assertTrue(urlparse(passage.source).fragment)
                reading = Reading('Rain', passage, NOW)
                image = render_literary_weather(reading, sample(), 'live')
                self.assertEqual(image.size, (600, 448))
                self.assertEqual(image.mode, 'P')
                self.assertLessEqual(image.getextrema()[1], 6)

    def test_feed_preserves_current_amounts_separately_from_forecast_probability(self):
        current = {'time': 1500, 'temperature_2m': 1, 'apparent_temperature': -2,
                   'weather_code': 71, 'is_day': 1, 'wind_speed_10m': 21,
                   'relative_humidity_2m': 95, 'snowfall': 0.2, 'rain': 0, 'showers': 0.1}
        data = {'current': current, 'hourly': {'time': [1500], 'temperature_2m': [1],
                                               'precipitation_probability': [90]},
                'daily': {'temperature_2m_max': [2], 'temperature_2m_min': [-1]}}
        with patch.object(sources, 'get_https', return_value=json.dumps(data)) as get:
            weather = sources.fetch_weather({'latitude': 43, 'longitude': -79, 'timezone': 'America/Toronto'})
        requested = parse_qs(urlparse(get.call_args.args[0]).query)['current'][0].split(',')
        self.assertTrue(set(current) - {'time'} <= set(requested))
        self.assertEqual((weather['humidity'], weather['wind_kmh'], weather['snowfall_cm'],
                          weather['rain_mm'], weather['showers_mm'], weather['rain']), (95, 21, 0.2, 0, 0.1, 90))

    def test_weather_preview_during_clock_quiet_hours_and_outage(self):
        with tempfile.TemporaryDirectory() as directory:
            config = Path(directory) / 'config.json'
            config.write_text(json.dumps({'publisher_intervals_seconds': {'literary-clock': 300},
                                          'literary_clock_waking_hours': {'start': '06:30', 'end': '23:00'}}))
            state = config.parent / '.state/publishers/literary-weather'
            with patch.object(publisher, 'datetime') as clock, patch.object(publisher, 'load_calendar') as cal, \
                    patch.object(publisher, 'load_weather') as weather, patch.object(publisher.subprocess, 'run') as ssh, \
                    patch('sys.stdout', new_callable=io.StringIO):
                clock.now.return_value = NOW.replace(hour=23)
                weather.side_effect = [(sample(), 'cached'), (None, 'unavailable')]
                for status in ['cached', 'unavailable']:
                    self.assertEqual(publisher.run(config, push=False, board_scope='literary-weather'), 0)
                    info = json.loads((state / 'status.json').read_text())['boards']['literary-weather']
                    self.assertEqual(info['weather'], status)
                    self.assertEqual('source' in info, status == 'cached')
                    self.assertTrue((state / info['preview']).is_file())
                cal.assert_not_called()
                ssh.assert_not_called()
