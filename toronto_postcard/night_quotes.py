"""Book excerpts for the literary clock's final frame of the evening."""

from datetime import date

from .quotes import Quote


NIGHT_QUOTES = (
    Quote('How sweet the moonlight sleeps upon this bank.',
          'William Shakespeare', 'The Merchant of Venice',
          'https://www.folger.edu/explore/shakespeares-works/the-merchant-of-venice/read/5/1/'),
    Quote('We used to watch the stars that fell, too, and see them streak down.',
          'Mark Twain', 'Adventures of Huckleberry Finn', 'https://www.gutenberg.org/ebooks/76'),
    Quote('The night was clear and frosty, all ebony of shadow and silver of snowy slope…',
          'L. M. Montgomery', 'Anne of Green Gables', 'https://www.gutenberg.org/ebooks/45'),
    Quote('The night came like the turning out of a lamp, and in another moment came to-morrow.',
          'H. G. Wells', 'The Time Machine', 'https://www.gutenberg.org/ebooks/35'),
    Quote('…the cold crystal Moon leaned down and listened.',
          'Oscar Wilde', 'The Happy Prince and Other Tales', 'https://www.gutenberg.org/ebooks/902'),
    Quote('The bullfrogs trump to usher in the night, and the note of the whippoorwill '
          'is borne on the rippling wind from over the water.',
          'Henry David Thoreau', 'Walden', 'https://www.gutenberg.org/ebooks/205'),
    Quote('The moon has a face like the clock in the hall…',
          'Robert Louis Stevenson', 'A Child’s Garden of Verses', 'https://www.gutenberg.org/ebooks/25610'),
    Quote('Just now the moonlight was falling through the round window straight on to Heidi’s bed.',
          'Johanna Spyri', 'Heidi', 'https://www.gutenberg.org/ebooks/1448'),
    Quote('Listen to them—the children of the night. What music they make!',
          'Bram Stoker', 'Dracula', 'https://www.gutenberg.org/ebooks/345'),
    Quote('…over the rim of the waiting earth the moon lifted with slow majesty…',
          'Kenneth Grahame', 'The Wind in the Willows', 'https://www.gutenberg.org/ebooks/27805'),
    Quote('It was a wonderful night, such a night as is only possible when we are young, dear reader.',
          'Fyodor Dostoevsky', 'White Nights', 'https://www.gutenberg.org/ebooks/36034'),
    Quote('The moon was not yet set, and we were all in shadow…',
          'Charlotte Brontë', 'Jane Eyre', 'https://en.wikisource.org/wiki/Page:Jane_Eyre.djvu/220'),
    Quote('The moon had risen higher, and floating in the Sound was a triangle of silver scales…',
          'F. Scott Fitzgerald', 'The Great Gatsby', 'https://www.gutenberg.org/ebooks/64317'),
    Quote('…the moon gazed on my midnight labours, while, with unrelaxed and breathless eagerness, '
          'I pursued nature to her hiding-places.',
          'Mary Shelley', 'Frankenstein', 'https://www.gutenberg.org/ebooks/84'),
    Quote('Stars are beautiful, but they may not take an active part in anything, '
          'they must just look on for ever.',
          'J. M. Barrie', 'Peter and Wendy', 'https://www.gutenberg.org/ebooks/26654'),
)


def night_quote(evening: date) -> Quote:
    return NIGHT_QUOTES[evening.toordinal() % len(NIGHT_QUOTES)]
