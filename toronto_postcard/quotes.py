"""Small, source-checked collection; one quiet reflection per local calendar day."""

from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True)
class Quote:
    text: str
    author: str
    source: str
    url: str


# Keep the source and translation with each excerpt for future attribution checks.
# These are a fixed local collection: rendering needs no quote service or network.
QUOTES = (
    Quote(
        'What I cannot create I do not understand.',
        'Richard Feynman',
        'Office blackboard, 1988; Caltech Archives, image 1.10-67',
        'https://digital.archives.caltech.edu/collections/Images/1.10-67/',
    ),
    Quote(
        'My experience is what I agree to attend to.',
        'William James',
        'The Principles of Psychology (1890), chapter XI, Attention',
        'https://psychclassics.yorku.ca/James/Principles/prin11.htm',
    ),
    Quote(
        'To affect the quality of the day, that is the highest of arts.',
        'Henry David Thoreau',
        'Walden (1854), Where I Lived, and What I Lived For',
        'https://www.gutenberg.org/files/205/205-h/205-h.htm',
    ),
    Quote(
        'For action is indeed the sole medium of expression for ethics.',
        'Jane Addams',
        'Democracy and Social Ethics (1902), Political Reform',
        'https://www.gutenberg.org/files/15487/15487-h/15487-h.htm',
    ),
    Quote(
        'Look within; within is the fountain of all good.',
        'Marcus Aurelius',
        'Meditations, book VII; translated by Meric Casaubon',
        'https://www.gutenberg.org/files/2680/2680-h/2680-h.htm',
    ),
    Quote(
        'The Analytical Engine weaves algebraical patterns just as the Jacquard-loom weaves flowers and leaves.',
        'Ada Lovelace',
        'Notes on the Sketch of the Analytical Engine (1843), Note A; excerpt',
        'https://www.fourmilab.ch/babbage/sketch.html',
    ),
    Quote(
        'While we are postponing, life speeds by.',
        'Seneca',
        'Moral Letters to Lucilius, letter 1.2; translated by Richard Mott Gummere',
        'https://en.wikisource.org/wiki/Moral_letters_to_Lucilius/Letter_1',
    ),
    Quote(
        'To doubt everything and to believe everything are two equally convenient solutions; each saves us from thinking.',
        'Henri Poincaré',
        'Science and Hypothesis, introduction; translated by George Bruce Halsted (1913)',
        'https://www.gutenberg.org/files/39713/39713-h/39713-h.htm',
    ),
    Quote(
        'Nothing can bring you peace but yourself.',
        'Ralph Waldo Emerson',
        'Essays, First Series (1841), Self-Reliance',
        'https://www.gutenberg.org/files/2944/2944-h/2944-h.htm',
    ),
    Quote(
        'There is grandeur in this view of life…',
        'Charles Darwin',
        'On the Origin of Species (1859), chapter XIV, closing paragraph; excerpt',
        'https://www.gutenberg.org/files/1228/1228-h/1228-h.htm',
    ),
)


def quote_for_day(day: date) -> Quote:
    """Visit all ten before repeating; refreshes and restarts keep today's quote."""
    return QUOTES[day.toordinal() % len(QUOTES)]
