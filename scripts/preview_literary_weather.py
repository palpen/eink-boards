"""Build the offline Literary Weather gallery from simulated readings."""

from base64 import b64encode
from collections import defaultdict
from datetime import datetime
import io
from itertools import product
import json
from pathlib import Path
import sys
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from toronto_postcard.literary_weather import Reading, matching_passages, render_literary_weather
from toronto_postcard.weather_passages import PASSAGES


SEASONS = {'Spring': (4, 9), 'Summer': (7, 22), 'Autumn': (10, 12), 'Winter': (1, -3)}
GROUPS = {
    'rain': ('Rain', 'Spring'), 'snow': ('Snow', 'Winter'), 'wet snow': ('Wet snow', 'Spring'),
    'mixed': ('Rain and snow', 'Winter'), 'sun': ('Sunshine', 'Summer'), 'humid': ('Humid air', 'Summer'),
    'dry': ('Dry air', 'Autumn'), 'wind': ('Wind', 'Autumn'), 'thunder': ('Thunderstorms', 'Summer'),
    'fog': ('Fog', 'Autumn'), 'clear night': ('Clear nights', 'Winter'), 'cloud': ('Cloud cover', 'Spring'),
    'heat': ('Heat', 'Summer'), 'cold': ('Bitter cold', 'Winter'),
}


def simulated_readings():
    zone = ZoneInfo('America/Toronto')
    for season, (month, usual) in SEASONS.items():
        for code in (63, 73, 0, 3, 2, 1, 45, 95, 51, 81, 66, 86, 71, 75, 61, 65, 85):
            temperatures = dict.fromkeys((usual, 1, -4, 13, 22, 31, -16))
            for hour, wind, temp, humidity in product((14, 9, 23), (12, 4, 35), temperatures, (55, 25, 85)):
                if code in (71, 73, 75, 85, 86) and temp not in (-4, 1):
                    continue
                if code == 66 and temp != 1:
                    continue
                if code in (61, 63, 65, 51, 81, 95) and temp < 1:
                    continue
                when = datetime(2026, month, 17, hour, 30, tzinfo=zone)
                weather = {'temperature': temp, 'is_day': hour != 23, 'wind_kmh': wind,
                           'humidity': humidity, 'code': code, 'observed_at': when.timestamp()}
                yield season, when, weather
                if code == 63 and temp == 1:
                    yield season, when, dict(weather, rain_mm=0.4, snowfall_cm=0.2)


def main():
    cases = defaultdict(dict)
    for season, when, weather in simulated_readings():
        label, observed, eligible = matching_passages(weather, when, 43.65)
        for passage in eligible:
            cases[passage].setdefault((season, label), (observed, weather))

    frames, rows = [], []
    for passage in PASSAGES:
        group, default_season = GROUPS[passage.condition]
        if not cases[passage]:
            raise ValueError(f'No gallery reading matches {passage.text!r}')
        choices = sorted(cases[passage], key=lambda key: key[0] != default_season)
        scenes = []
        for season, label in choices:
            observed, weather = cases[passage][season, label]
            image = render_literary_weather(Reading(label, passage, observed), weather, 'live')
            buffer = io.BytesIO()
            image.save(buffer, format='PNG')
            scenes.append([season, label, len(frames)])
            frames.append(b64encode(buffer.getvalue()).decode('ascii'))
        rows.append(dict(group=group, quote=passage.text, book=passage.book.title,
                         author=passage.book.author, source=passage.source, scenes=scenes))

    groups = [label for label, _ in GROUPS.values()]
    data = ''.join(f'const {name}={json.dumps(value, ensure_ascii=False)};'
                   for name, value in [('rows', rows), ('frames', frames), ('groups', groups)])
    template = Path(__file__).with_name('literary_weather_gallery.html').read_text()
    output = ROOT / '.state/previews/literary-weather/index.html'
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(template.replace('/*DATA*/', data.replace('<', r'\u003c')))
    print(f'{output} ({len(rows)} passages, {len(frames)} board previews)')


if __name__ == '__main__':
    main()
