"""Choose a sourced passage for the conditions at the weather reading's local time."""

from dataclasses import dataclass
from datetime import datetime

from .literary_clock import draw_attribution, draw_quote
from .render import BLACK, Canvas, condition
from .weather_passages import PASSAGES, WeatherPassage


@dataclass(frozen=True)
class Reading:
    label: str
    passage: WeatherPassage | None
    time: datetime


def _condition(weather, context):
    code = weather['code']
    if code in (95, 96, 99):
        return 'thunder', 'Thunderstorms'
    if code in (56, 57, 66, 67):
        return 'rain', 'Freezing rain'
    if (weather.get('snowfall_cm') or 0) > 0 and (
            (weather.get('rain_mm') or 0) > 0 or (weather.get('showers_mm') or 0) > 0):
        return 'mixed', 'Rain and snow'
    if code in (71, 73, 75, 77, 85, 86):
        if code != 77 and 0 <= weather['temperature'] <= 2:
            return 'wet snow', 'Likely wet snow'
        return 'snow', condition(code)
    if code in (51, 53, 55, 61, 63, 65, 80, 81, 82):
        return 'rain', condition(code)
    if code in (45, 48):
        return 'fog', 'Fog'
    if code not in (0, 1, 2, 3):
        return None, 'Unknown conditions'
    if 'windy' in context:
        return 'wind', 'Windy'
    humidity = weather.get('humidity')
    if humidity is not None:
        if 'warm' in context and humidity >= 70:
            return 'humid', 'Humid'
        if humidity <= 30:
            return 'dry', 'Dry air'
    if weather['temperature'] >= 30:
        return 'heat', 'Hot'
    if weather['temperature'] <= -10:
        return 'cold', 'Bitter cold'
    if code in (0, 1):
        if weather['is_day']:
            return 'sun', 'Sunny' if code == 0 else 'Mostly sunny'
        return 'clear night', 'Clear night' if code == 0 else 'Mostly clear'
    return 'cloud', condition(code)


def matching_passages(weather, local_now, latitude):
    if not weather:
        return 'Weather unavailable', local_now, []
    observed = datetime.fromtimestamp(weather['observed_at'], local_now.tzinfo)
    season_index = (observed.month % 12) // 3
    if latitude < 0:
        season_index += 2
    season = ('winter', 'spring', 'summer', 'autumn')[season_index % 4]
    context = {season, 'day' if weather['is_day'] else 'night'}
    if weather['is_day']:
        context.add('morning' if observed.hour < 12 else 'afternoon')
    temp = weather['temperature']
    if temp >= 20:
        context.add('warm')
    if 8 <= temp <= 25:
        context.add('mild')
    if temp <= 5:
        context.add('cold')
    wind = weather.get('wind_kmh')
    if wind is not None:
        if wind >= 25:
            context.add('windy')
        if wind <= 5:
            context.add('still')
    code = weather['code']
    if code in (51, 53, 56, 61, 66, 71, 77, 80, 85):
        context.add('light')
    if code in (65, 67, 75, 82, 86):
        context.add('heavy')
    if code == 0:
        context.add('clear')
    if code == 2:
        context.add('partly cloudy')
    if code == 3:
        context.add('overcast')
    category, label = _condition(weather, context)
    eligible = [p for p in PASSAGES if p.condition == category and context.issuperset(p.requires)]
    return label, observed, eligible


def match_weather(weather, local_now, latitude, rotation=None):
    """Update the proposed rotation in memory; the publisher commits it after delivery."""
    label, observed, eligible = matching_passages(weather, local_now, latitude)
    if not eligible:
        return Reading(label, None, observed)
    category = eligible[0].condition
    history = (rotation or {}).get(category, {})
    recent = history.get('recent', [])
    stamp = observed.isoformat()
    if recent and history.get('observed_at') == stamp:
        for passage in eligible:
            if passage.text == recent[-1]:
                return Reading(label, passage, observed)

    # Unseen passages first. Once all eligible passages have appeared, the
    # least recently displayed one is due, even if other weather intervened.
    recency = {text: index for index, text in enumerate(recent)}
    def rank(passage):
        return recency.get(passage.text, -1), -len(passage.requires)

    best_rank = min(map(rank, eligible))
    best = [p for p in eligible if rank(p) == best_rank]
    chosen = best[observed.date().toordinal() % len(best)]
    if rotation is not None:
        catalogue = {p.text for p in PASSAGES if p.condition == category}
        recent = [text for text in recent if text in catalogue and text != chosen.text]
        rotation[category] = {'observed_at': stamp, 'recent': [*recent, chosen.text]}
    return Reading(label, chosen, observed)


def render_literary_weather(reading, weather, source_status):
    c = Canvas()
    passage = reading.passage
    if passage:
        draw_quote(c, [('“' + passage.text + '”', BLACK)], 28, 263, 56)
        draw_attribution(c, passage.book.author, passage.book.title, 305, right_aligned=True)
    elif not weather:
        c.text(45, 160, reading.label, 32, 'quote')

    c.line(45, 373, 555, 373, width=2)
    footer_baseline = 414
    footer_size = 19
    if weather:
        c.text(45, footer_baseline, f"{reading.label} {round(weather['temperature'])}C",
               footer_size, 'bold', anchor='ls')
    stamp = reading.time.strftime('%b %d · %H:%M')
    if source_status == 'cached':
        stamp += ' · cached'
    c.text(555, footer_baseline, stamp, footer_size, 'sans', anchor='rs')
    return c.image
