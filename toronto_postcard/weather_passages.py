"""Continuous excerpts from the linked Standard Ebooks editions."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Book:
    title: str
    author: str
    edition: str


@dataclass(frozen=True)
class WeatherPassage:
    condition: str
    text: str
    book: Book
    chapter: str
    requires: tuple[str, ...] = ()

    @property
    def source(self):
        return f'https://standardebooks.org/ebooks/{self.book.edition}/text/single-page#{self.chapter}'


ANNE = Book('Anne of Green Gables', 'L. M. Montgomery', 'l-m-montgomery/anne-of-green-gables')
ANTONIA = Book('My Ántonia', 'Willa Cather', 'willa-cather/my-antonia')
BLEAK = Book('Bleak House', 'Charles Dickens', 'charles-dickens/bleak-house')
BUCK = Book('The Call of the Wild', 'Jack London', 'jack-london/the-call-of-the-wild')
DRACULA = Book('Dracula', 'Bram Stoker', 'bram-stoker/dracula')
DUBLIN = Book('Dubliners', 'James Joyce', 'james-joyce/dubliners')
ETHAN = Book('Ethan Frome', 'Edith Wharton', 'edith-wharton/ethan-frome')
GARDEN = Book('The Secret Garden', 'Frances Hodgson Burnett', 'frances-hodgson-burnett/the-secret-garden')
GATSBY = Book('The Great Gatsby', 'F. Scott Fitzgerald', 'f-scott-fitzgerald/the-great-gatsby')
GREAT_EXPECTATIONS = Book('Great Expectations', 'Charles Dickens', 'charles-dickens/great-expectations')
HARDY = Book('Far from the Madding Crowd', 'Thomas Hardy', 'thomas-hardy/far-from-the-madding-crowd')
JANE = Book('Jane Eyre', 'Charlotte Brontë', 'charlotte-bronte/jane-eyre')
NOTES = Book('Notes from Underground', 'Fyodor Dostoevsky',
             'fyodor-dostoevsky/notes-from-underground/constance-garnett')
WALDEN = Book('Walden', 'Henry David Thoreau', 'henry-david-thoreau/walden')
ANNA_KARENINA = Book('Anna Karenina', 'Leo Tolstoy',
                     'leo-tolstoy/anna-karenina/constance-garnett')
ANNE_OF_AVONLEA = Book('Anne of Avonlea', 'L. M. Montgomery',
                       'l-m-montgomery/anne-of-avonlea')
AROUND_THE_WORLD_IN_EIGHTY_DAYS = Book('Around the World in Eighty Days', 'Jules Verne',
                                       'jules-verne/around-the-world-in-eighty-days/george-makepeace-towle')
BLUE_CASTLE = Book('The Blue Castle', 'L. M. Montgomery',
                   'l-m-montgomery/the-blue-castle')
CRIME_AND_PUNISHMENT = Book('Crime and Punishment', 'Fyodor Dostoevsky',
                            'fyodor-dostoevsky/crime-and-punishment/constance-garnett')
DAVID_COPPERFIELD = Book('David Copperfield', 'Charles Dickens',
                         'charles-dickens/david-copperfield')
DEATH_COMES_FOR_THE_ARCHBISHOP = Book('Death Comes for the Archbishop', 'Willa Cather',
                                      'willa-cather/death-comes-for-the-archbishop')
FRANKENSTEIN = Book('Frankenstein', 'Mary Shelley',
                    'mary-shelley/frankenstein')
JOURNEY_TO_THE_CENTER_OF_THE_EARTH = Book('Journey to the Center of the Earth', 'Jules Verne',
                                          'jules-verne/journey-to-the-center-of-the-earth/f-a-malleson')
LAND_OF_LITTLE_RAIN = Book('The Land of Little Rain', 'Mary Austin',
                           'mary-austin/the-land-of-little-rain')
LES_MISERABLES = Book('Les Misérables', 'Victor Hugo',
                      'victor-hugo/les-miserables/isabel-f-hapgood')
LORD_JIM = Book('Lord Jim', 'Joseph Conrad',
                'joseph-conrad/lord-jim')
MAYOR_OF_CASTERBRIDGE = Book('The Mayor of Casterbridge', 'Thomas Hardy',
                             'thomas-hardy/the-mayor-of-casterbridge')
MILL_ON_THE_FLOSS = Book('The Mill on the Floss', 'George Eliot',
                         'george-eliot/the-mill-on-the-floss')
MOBY_DICK = Book('Moby Dick', 'Herman Melville',
                 'herman-melville/moby-dick')
NORTH_AND_SOUTH = Book('North and South', 'Elizabeth Gaskell',
                       'elizabeth-gaskell/north-and-south')
O_PIONEERS = Book('O Pioneers!', 'Willa Cather',
                  'willa-cather/o-pioneers')
PICKWICK_PAPERS = Book('The Pickwick Papers', 'Charles Dickens',
                       'charles-dickens/the-pickwick-papers')
RETURN_OF_THE_NATIVE = Book('The Return of the Native', 'Thomas Hardy',
                            'thomas-hardy/the-return-of-the-native')
ROUGHING_IT = Book('Roughing It', 'Mark Twain',
                   'mark-twain/roughing-it')
SEA_WOLF = Book('The Sea-Wolf', 'Jack London',
                'jack-london/the-sea-wolf')
SHADOW_LINE = Book('The Shadow Line', 'Joseph Conrad',
                   'joseph-conrad/the-shadow-line')
SONG_OF_THE_LARK = Book('The Song of the Lark', 'Willa Cather',
                        'willa-cather/the-song-of-the-lark')
TESS = Book('Tess of the d’Urbervilles', 'Thomas Hardy',
                                 'thomas-hardy/tess-of-the-durbervilles')
TO_THE_LIGHTHOUSE = Book('To the Lighthouse', 'Virginia Woolf',
                         'virginia-woolf/to-the-lighthouse')
VOYAGE_OF_THE_BEAGLE = Book('The Voyage of the Beagle', 'Charles Darwin',
                            'charles-darwin/the-voyage-of-the-beagle')
WAR_AND_PEACE = Book('War and Peace', 'Leo Tolstoy',
                     'leo-tolstoy/war-and-peace/louise-maude_aylmer-maude')
WAR_OF_THE_WORLDS = Book('The War of the Worlds', 'H. G. Wells',
                         'h-g-wells/the-war-of-the-worlds')
WHITE_FANG = Book('White Fang', 'Jack London',
                  'jack-london/white-fang')
WIND_IN_THE_WILLOWS = Book('The Wind in the Willows', 'Kenneth Grahame',
                           'kenneth-grahame/the-wind-in-the-willows')
WOODLANDERS = Book('The Woodlanders', 'Thomas Hardy',
                   'thomas-hardy/the-woodlanders')
WUTHERING_HEIGHTS = Book('Wuthering Heights', 'Emily Brontë',
                         'emily-bronte/wuthering-heights')

PASSAGES = (
    WeatherPassage('rain', 'The rain came on in earnest, and Oak soon felt the water to '
                           'be tracking cold and clammy routes down his back.',
                   HARDY, 'chapter-38'),
    WeatherPassage('rain', 'Some drops of light rain fell.',
                   DUBLIN, 'two-gallants', ('light',)),
    WeatherPassage('rain', 'Howls the shrill wind round Chesney Wold; the sharp rain '
                           'beats, the windows rattle, and the chimneys growl.',
                   BLEAK, 'chapter-29', ('windy',)),
    WeatherPassage('rain', 'She was awakened in the night by the sound of rain beating '
                           'with heavy drops against her window.',
                   GARDEN, 'chapter-13', ('night', 'heavy')),
    WeatherPassage('rain', 'the rain poured down in torrents again',
                   GARDEN, 'chapter-6', ('day', 'heavy')),
    WeatherPassage('rain', 'the dull rain fell in slanting lines, and poured out of the '
                           'waterspout yonder, and flowed into the road.',
                   DAVID_COPPERFIELD, 'chapter-60'),
    WeatherPassage('rain', 'Imminent little drops of rain hung at the brim of his hat and '
                           'the collar of his jacket-coat was turned up.',
                   DUBLIN, 'ivy-day-in-the-committee-room'),
    WeatherPassage('rain', 'They watched individual drops of rain creeping down the '
                           'thatch of the opposite rick—straw after straw—till they '
                           'reached the bottom',
                   MAYOR_OF_CASTERBRIDGE, 'chapter-14'),
    WeatherPassage('rain', 'they could hear some drops of rain falling on the trees, '
                           'though none reached the nook in which they had ensconced '
                           'themselves.',
                   WOODLANDERS, 'chapter-33'),
    WeatherPassage('rain', 'her eyes resting absently on the luggage and the drops of '
                           'rain glistening upon it.',
                   TESS, 'chapter-34'),
    WeatherPassage('rain', 'Now drops of rain flew in at the window from the trees and '
                           'bushes',
                   CRIME_AND_PUNISHMENT, 'chapter-6-6'),
    WeatherPassage('rain', 'the drops of rain which have beaten on her hair look like the '
                           'dew upon a flower fresh gathered.',
                   BLEAK, 'chapter-7'),
    WeatherPassage('rain', 'large drops of rain which pattered every now and then against '
                           'the windows of the chaise',
                   PICKWICK_PAPERS, 'chapter-9'),
    WeatherPassage('rain', 'The sun had clouded over, and a dismal, drizzling rain was '
                           'falling again.',
                   BLUE_CASTLE, 'chapter-6', ('day', 'light')),
    WeatherPassage('rain', 'At times a sort of mist descended, and then suddenly heavy '
                           'slanting rain came down.',
                   WAR_AND_PEACE, 'chapter-4-3-4', ('heavy',)),
    WeatherPassage('rain', 'Great warm splashes of rain fell on our upturned faces.',
                   ANTONIA, 'chapter-1-19', ('warm',)),
    WeatherPassage('rain', 'the warm, driving rain fell in streams.',
                   ANNA_KARENINA, 'chapter-2-12', ('spring', 'warm')),
    WeatherPassage('rain', 'There is keen delight in the quick showers of summer canyons',
                   LAND_OF_LITTLE_RAIN, 'chapter-13', ('summer',)),
    WeatherPassage('rain', 'the autumn rains had gone through the thatch of the house',
                   TESS, 'chapter-41', ('autumn',)),
    WeatherPassage('rain', 'the cold winter wind had brought with it clouds so sombre, '
                           'and a rain so penetrating, that further outdoor exercise was '
                           'now out of the question.',
                   JANE, 'chapter-1', ('winter', 'cold', 'windy')),
    WeatherPassage('rain', 'The night was dark, and a fine, steady rain was falling.',
                   AROUND_THE_WORLD_IN_EIGHTY_DAYS, 'chapter-4', ('night', 'light')),

    WeatherPassage('snow', 'the snow began to fall again, cutting off our last glimpse of '
                           'the house',
                   ETHAN, 'prologue'),
    WeatherPassage('snow', 'the bluish air, full of fine, eddying snow, like long veils '
                           'flying',
                   ANTONIA, 'chapter-1-16', ('windy',)),
    WeatherPassage('snow', 'He watched sleepily the flakes, silver and dark, falling '
                           'obliquely against the lamplight.',
                   DUBLIN, 'the-dead', ('night',)),
    WeatherPassage('snow', 'just enough snow fell softly in the night to transfigure '
                           'Avonlea.',
                   ANNE, 'chapter-25', ('night', 'light')),
    WeatherPassage('snow', 'The snow was still falling, and streaking the gray of the '
                           'sky.',
                   LES_MISERABLES, 'chapter-3-8-12'),
    WeatherPassage('snow', 'One would say, to see all these snowflakes fall, that there '
                           'was a plague of white butterflies in heaven.',
                   LES_MISERABLES, 'chapter-3-8-15'),
    WeatherPassage('snow', 'the snow falling faintly through the universe and faintly '
                           'falling, like the descent of their last end, upon all the '
                           'living and the dead.',
                   DUBLIN, 'the-dead'),
    WeatherPassage('snow', 'Fred looked at her face intently, through the veil of '
                           'snowflakes, and shook his head.',
                   SONG_OF_THE_LARK, 'chapter-6-10'),
    WeatherPassage('snow', 'The vista of pine trees ahead of them grew shorter and shorter '
                           'through the vast powdering of descending flakes.',
                   DEATH_COMES_FOR_THE_ARCHBISHOP, 'chapter-4-2'),
    WeatherPassage('snow', 'the snow was falling and packing, crust over crust.',
                   O_PIONEERS, 'chapter-3-1'),
    WeatherPassage('snow', 'the snow fell on them softly, and they grew whiter.',
                   DRACULA, 'chapter-27'),
    WeatherPassage('snow', 'even the wind put on a stealthy, sinister quiet, and made no '
                           'more noise than the falling flakes of snow.',
                   ROUGHING_IT, 'chapter-32', ('still',)),
    WeatherPassage('snow', 'The snow is falling lightly and there is a strange excitement '
                           'in the air.',
                   DRACULA, 'chapter-27', ('light',)),
    WeatherPassage('snow', 'It was snowing with a fine-flaked desultoriness just '
                           'sufficient to make the woodland gray, without ever achieving '
                           'whiteness.',
                   WOODLANDERS, 'chapter-17', ('light',)),
    WeatherPassage('snow', 'It was snowing hard as I beat through the passes of the great '
                           'mountains',
                   WIND_IN_THE_WILLOWS, 'chapter-9', ('heavy',)),
    WeatherPassage('snow', 'The snow was now falling more heavily, and swirled about '
                           'fiercely, for a high wind was beginning to blow.',
                   DRACULA, 'chapter-27', ('heavy', 'windy')),
    WeatherPassage('snow', 'floundered across the drive through a wild spring snowstorm.',
                   SONG_OF_THE_LARK, 'chapter-6-10', ('spring', 'heavy')),
    WeatherPassage('snow', 'In the fall of the year, when the first snows were falling '
                           'and mush-ice was running in the river',
                   WHITE_FANG, 'chapter-4-3', ('autumn',)),
    WeatherPassage('snow', 'the summer solstice was now passed, yet every day snow fell '
                           'on the hills',
                   VOYAGE_OF_THE_BEAGLE, 'chapter-10', ('summer',)),
    WeatherPassage('snow', 'broad, feathery flakes began to flutter down softly.',
                   ANNE_OF_AVONLEA, 'chapter-23', ('winter', 'light')),

    WeatherPassage('wet snow', 'The wet snow was falling in big flakes; I unbuttoned '
                               'myself, regardless of it.',
                   NOTES, 'chapter-2-5'),
    WeatherPassage('wet snow', 'the troubled darkness of the thickly falling wet snow.',
                   NOTES, 'chapter-2-3', ('night', 'heavy')),
    WeatherPassage('wet snow', 'with the wet snow encrusted upon him and dropping off him',
                   BLEAK, 'chapter-57'),
    WeatherPassage('wet snow', 'wet snow is falling straight down',
                   CRIME_AND_PUNISHMENT, 'chapter-2-6', ('still',)),
    WeatherPassage('wet snow', 'left tracks in the deep wet snow',
                   WAR_AND_PEACE, 'chapter-2-1-4'),
    WeatherPassage('wet snow', 'the wet snow that had blown in between the stone lips.',
                   DEATH_COMES_FOR_THE_ARCHBISHOP, 'chapter-4-2'),
    WeatherPassage('wet snow', 'Sometimes they chill suddenly into wet snow that packs '
                               'about the lake gardens clear to the blossom frills, and '
                               'melts away harmlessly.',
                   LAND_OF_LITTLE_RAIN, 'chapter-13', ('summer',)),
    WeatherPassage('wet snow', 'I fancy it is the wet snow that has reminded me of that '
                               'incident which I cannot shake off now.',
                   NOTES, 'chapter-1-11'),
    WeatherPassage('wet snow', 'I walked all the way home, in spite of the fact that the '
                               'melting snow was still falling in heavy flakes.',
                   NOTES, 'chapter-2-7', ('heavy',)),
    WeatherPassage('wet snow', 'When the snows are particularly wet and heavy they spread '
                               'over the young firs in green-ribbed tents wherein harbor '
                               'winter loving birds.',
                   LAND_OF_LITTLE_RAIN, 'chapter-13', ('winter', 'heavy')),

    WeatherPassage('mixed', 'a wet snow, melting to sleet, had fallen in the night',
                   ETHAN, 'chapter-6', ('night',)),
    WeatherPassage('mixed', 'the miry sleet and thawing snow',
                   BLEAK, 'chapter-57'),
    WeatherPassage('mixed', 'Rain mingled with snow was falling all day long.',
                   JOURNEY_TO_THE_CENTER_OF_THE_EARTH, 'chapter-16', ('day',)),
    WeatherPassage('mixed', 'rain and snow poured around me',
                   FRANKENSTEIN, 'chapter-16'),
    WeatherPassage('mixed', 'the next followed, in the same half-snowy, half-rainy style',
                   WOODLANDERS, 'chapter-17'),
    WeatherPassage('mixed', 'Gale followed gale, with snow and sleet and rain.',
                   SEA_WOLF, 'chapter-37', ('windy',)),
    WeatherPassage('mixed', 'through snow and rain and darkness, till he saw my lamp '
                            'through the trees',
                   WALDEN, 'former-inhabitants-and-winter-visitors', ('winter', 'night')),
    WeatherPassage('mixed', 'the rain and half-melted sleet of the storm',
                   MOBY_DICK, 'chapter-51'),
    WeatherPassage('mixed', 'Sir Leicester watches the sleet and snow and listens for the '
                            'returning steps that he expects.',
                   BLEAK, 'chapter-58'),

    WeatherPassage('thunder', 'There we sat together under that part of the roof which '
                              'leaked the least, while it showered and thundered without.',
                   WALDEN, 'baker-farm'),
    WeatherPassage('thunder', 'Outside the wind was loud and there was a faint flow of '
                              'thunder along the Sound.',
                   GATSBY, 'chapter-5', ('windy',)),
    WeatherPassage('thunder', 'There was a clap of thunder, and the rain came down like a '
                              'waterfall.',
                   CRIME_AND_PUNISHMENT, 'chapter-6-6'),
    WeatherPassage('thunder', 'A single distant clap of thunder came from the sea like a '
                              'gun of distress.',
                   LORD_JIM, 'chapter-16'),
    WeatherPassage('thunder', 'deafening thunder broke over their heads, and the rain '
                              'began to fall as if it were spilled from a cloudburst.',
                   DEATH_COMES_FOR_THE_ARCHBISHOP, 'chapter-3-3'),
    WeatherPassage('thunder', 'a vivid flash of lightning was followed by a loud peal of '
                              'thunder that crashed and rolled away in the distance',
                   PICKWICK_PAPERS, 'chapter-16'),
    WeatherPassage('thunder', 'Almost at the same instant, the thunder rumbled with great '
                              'fury.',
                   LES_MISERABLES, 'chapter-4-6-2'),
    WeatherPassage('thunder', 'the thunder and lightning were frequent and the rain came '
                              'plunging through the leaves as if every drop were a great '
                              'leaden bead.',
                   BLEAK, 'chapter-18'),
    WeatherPassage('thunder', 'One night there was a beautiful electric storm, though not '
                              'enough rain fell to damage the cut grain.',
                   ANTONIA, 'chapter-1-19', ('summer', 'night')),

    WeatherPassage('fog', 'Fog up the river, where it flows among green aits and meadows',
                   BLEAK, 'chapter-1'),
    WeatherPassage('fog', 'The horizon is lost in a grey mist.',
                   DRACULA, 'chapter-6'),
    WeatherPassage('fog', 'From out of the fog came the mournful tolling of a bell',
                   SEA_WOLF, 'chapter-1'),
    WeatherPassage('fog', 'The fog lay unbroken like a sea down below',
                   WAR_AND_PEACE, 'chapter-1-3-14'),
    WeatherPassage('fog', 'A thick milky mist hung over the town.',
                   CRIME_AND_PUNISHMENT, 'chapter-6-6'),
    WeatherPassage('fog', 'a thick fog crept up to the very windows',
                   NORTH_AND_SOUTH, 'chapter-8'),
    WeatherPassage('fog', 'the summer fog was more general, and the meadows lay like a '
                          'white sea, out of which the scattered trees rose like '
                          'dangerous rocks.',
                   TESS, 'chapter-20', ('summer',)),
    WeatherPassage('fog', 'the circling, groping clangor of some solitary goose in the '
                          'foggy mornings',
                   WALDEN, 'spring', ('spring', 'morning')),
    WeatherPassage('fog', 'Darkness, accompanied by a thick fog, was gaining upon the '
                          'dusk of February',
                   DUBLIN, 'counterparts', ('winter', 'night')),

    WeatherPassage('wind', 'A wind was rising and making a singular, wild, low, rushing '
                           'sound.',
                   GARDEN, 'chapter-3'),
    WeatherPassage('wind', 'A chill wind was blowing that nipped him sharply',
                   BUCK, 'chapter-2', ('cold',)),
    WeatherPassage('wind', 'The wind blew about us in warm, sweet gusts.',
                   ANTONIA, 'chapter-1-18', ('warm',)),
    WeatherPassage('wind', 'The wind roared high in the great trees which embowered the '
                           'gates',
                   JANE, 'chapter-25'),
    WeatherPassage('wind', 'There are some gusts of wind which speak more distinctly than '
                           'others.',
                   LES_MISERABLES, 'chapter-5-1-16'),
    WeatherPassage('wind', 'And still we lived, and the boat lived, and the wind blew '
                           'unabated.',
                   SEA_WOLF, 'chapter-28'),
    WeatherPassage('wind', 'Whenever the wind blew, as it did now, the tree rocked, '
                           'naturally enough',
                   WOODLANDERS, 'chapter-13'),
    WeatherPassage('wind', 'the wind blew under his feathers till they stood on end, '
                           'twisted round his little tail, and made him give up his song.',
                   RETURN_OF_THE_NATIVE, 'chapter-3-6'),
    WeatherPassage('wind', 'The spring winds lift clouds of pollen dust, finer than '
                           'frankincense',
                   LAND_OF_LITTLE_RAIN, 'chapter-10', ('spring',)),
    WeatherPassage('wind', 'And now in the heat of summer the wind sent its spies about '
                           'the house again.',
                   TO_THE_LIGHTHOUSE, 'chapter-2-6', ('summer', 'warm')),
    WeatherPassage('wind', 'the wind of the autumn night was dancing with the brown '
                           'leaves.',
                   ANNE_OF_AVONLEA, 'chapter-8', ('autumn', 'night')),
    WeatherPassage('wind', 'We were in the middle of winter, the wind blew strong from '
                           'the northeast, and I objected.',
                   WUTHERING_HEIGHTS, 'chapter-12', ('winter',)),

    WeatherPassage('humid', 'The air was warm and muggy',
                   HARDY, 'chapter-47'),
    WeatherPassage('humid', 'The day had grown sultry, and in the windows of the grocers’ '
                            'shops musty biscuits lay bleaching.',
                   DUBLIN, 'an-encounter', ('day',)),
    WeatherPassage('humid', 'The weather was warm and sultry and put us both in a holiday '
                            'humor.',
                   ANTONIA, 'chapter-3-3'),
    WeatherPassage('humid', 'The sultry heat had become unendurable.',
                   SEA_WOLF, 'chapter-17'),
    WeatherPassage('humid', 'By the time that Tess was dressed Clare was downstairs and '
                            'out in the humid air.',
                   TESS, 'chapter-20'),
    WeatherPassage('humid', 'went out into the fresher, but still sultry street.',
                   NORTH_AND_SOUTH, 'chapter-27'),
    WeatherPassage('humid', 'the weather was sultry and broodingly still.',
                   NORTH_AND_SOUTH, 'chapter-2', ('still',)),
    WeatherPassage('humid', 'It was a close, sultry day: devoid of sunshine, but with '
                            'a sky too dappled and hazy to threaten rain',
                   WUTHERING_HEIGHTS, 'chapter-26', ('summer', 'day', 'overcast')),
    WeatherPassage('humid', 'The night was as sultry as the day.',
                   TESS, 'chapter-25', ('night',)),
    WeatherPassage('humid', 'after coming home thus late in a dark and muggy night',
                   WALDEN, 'the-village', ('night',)),

    WeatherPassage('dry', 'the air so dry and pure',
                   ETHAN, 'chapter-1'),
    WeatherPassage('dry', 'It was a dry summer, and she had now no boy to help her.',
                   ANTONIA, 'chapter-4-2', ('summer', 'day')),
    WeatherPassage('dry', 'The night was perfectly still, and the air so dry and pure '
                          'that it gave little sensation of cold.',
                   ETHAN, 'chapter-1', ('still', 'night', 'cold')),
    WeatherPassage('dry', 'Void of life it never is, however dry the air and villainous '
                          'the soil.',
                   LAND_OF_LITTLE_RAIN, 'chapter-1'),
    WeatherPassage('dry', 'We attributed our extreme thirst to the dryness of the '
                          'atmosphere',
                   VOYAGE_OF_THE_BEAGLE, 'chapter-8'),
    WeatherPassage('dry', 'a sense of the light dry wind blowing in through the windows',
                   DEATH_COMES_FOR_THE_ARCHBISHOP, 'chapter-9-3'),
    WeatherPassage('dry', 'Everything is so parched up.',
                   ANNE_OF_AVONLEA, 'chapter-18'),
    WeatherPassage('dry', 'The weather is dry and pleasant, and the fine blue sky is but seldom obscured.',
                   VOYAGE_OF_THE_BEAGLE, 'chapter-8', ('clear', 'day')),
    WeatherPassage('dry', 'Here the air was dry and cold, and the long cart-roads were '
                          'blown white and dusty within a few hours after rain.',
                   TESS, 'chapter-42', ('cold',)),
    WeatherPassage('dry', 'The sun is hot in the dry season, and the days are filled with '
                          'the glare of it.',
                   LAND_OF_LITTLE_RAIN, 'chapter-2', ('day', 'warm', 'clear')),
    WeatherPassage('dry', 'The dry garden patch smelled of drying vines and was strewn '
                          'with yellow seed-cucumbers and pumpkins and citrons.',
                   O_PIONEERS, 'chapter-1-4', ('autumn',)),

    WeatherPassage('sun', 'The whole long day was a blaze of sunshine.',
                   BUCK, 'chapter-5'),
    WeatherPassage('sun', 'The wind itself had ceased and a brilliant, deep blue sky '
                          'arched high over the moorland.',
                   GARDEN, 'chapter-7', ('still', 'clear')),
    WeatherPassage('sun', 'Between the blossoming branches of the canopy bits of blue sky '
                          'looked down like wonderful eyes.',
                   GARDEN, 'chapter-21', ('spring', 'mild')),
    WeatherPassage('sun', 'the cloudless sky above me, the air full of fragrance',
                   BLEAK, 'chapter-43', ('summer', 'warm', 'clear')),
    WeatherPassage('sun', 'the mild autumn sun got lower',
                   HARDY, 'chapter-50', ('autumn', 'mild', 'afternoon')),
    WeatherPassage('sun', 'the first ray of sunlight lay on the kitchen floor',
                   ETHAN, 'chapter-8', ('winter', 'morning')),
    WeatherPassage('sun', 'It was a clear day, and the sun was shining.',
                   SEA_WOLF, 'chapter-32'),
    WeatherPassage('sun', 'The iron roof, which was not yet painted, shone with dazzling '
                          'brightness in the sunshine.',
                   ANNA_KARENINA, 'chapter-6-20'),
    WeatherPassage('sun', 'The sun shone into my bath-water through the west half-window',
                   ANTONIA, 'chapter-1-2'),
    WeatherPassage('sun', 'The slanting sunlight fell kindly upon them',
                   MILL_ON_THE_FLOSS, 'chapter-1-11'),
    WeatherPassage('sun', 'The sun shone Dora, and the birds sang Dora.',
                   DAVID_COPPERFIELD, 'chapter-33'),
    WeatherPassage('sun', 'Outside was a world drowned in the light of a spring afternoon',
                   BLUE_CASTLE, 'chapter-7', ('spring', 'afternoon')),
    WeatherPassage('sun', 'scarce a sprinkle of yellow mingled with the hues of summer, '
                          'warned you that autumn had begun. The sky was cloudless; '
                          'the sun shone out bright and warm',
                   PICKWICK_PAPERS, 'chapter-19', ('autumn', 'warm', 'clear')),
    WeatherPassage('sun', 'the sun shone on the red leaves that strewed the ground, and '
                          'diffused cheerfulness, although it denied warmth',
                   FRANKENSTEIN, 'chapter-15', ('autumn', 'cold')),
    WeatherPassage('sun', 'It was a bright winter day, and bitterly cold.',
                   SONG_OF_THE_LARK, 'chapter-4-8', ('winter', 'cold')),
    WeatherPassage('sun', 'an infinity of silence, through which the sunshine poured and '
                          'flowed for some mysterious purpose.',
                   SHADOW_LINE, 'chapter-5'),

    WeatherPassage('clear night', 'The stars twinkled over the pointed firs in the hollow',
                   ANNE, 'chapter-38'),
    WeatherPassage('clear night', 'Aren’t the stars bright tonight?',
                   ANNE, 'chapter-10'),
    WeatherPassage('clear night', 'Under the stars of the blue summer night he walked '
                                  'agitatedly across the yard to the gate under the '
                                  'poplars.',
                   ANNE, 'chapter-34', ('summer',)),
    WeatherPassage('clear night', 'The stars glittered over the wide black water.',
                   SONG_OF_THE_LARK, 'chapter-3-2'),
    WeatherPassage('clear night', 'Bright stars shone out here and there in the sky.',
                   WAR_AND_PEACE, 'chapter-4-2-14'),
    WeatherPassage('clear night', 'an empty world glimmering about them wide and grey '
                                  'under the stars.',
                   ETHAN, 'chapter-2'),
    WeatherPassage('clear night', 'There are the stars, and they who can may read them.',
                   WALDEN, 'reading'),
    WeatherPassage('clear night', 'the cold stars shone in mockery, and the bare trees '
                                  'waved their branches above me',
                   FRANKENSTEIN, 'chapter-16', ('autumn', 'cold')),
    WeatherPassage('clear night', 'The night was clear and frosty, all ebony of shadow '
                                  'and silver of snowy slope',
                   ANNE, 'chapter-18', ('winter', 'cold')),

    WeatherPassage('cloud', 'See those clouds; how they hang!',
                   WALDEN, 'brute-neighbors'),
    WeatherPassage('cloud', 'The sun went in behind some clouds and left us to our jaded '
                            'thoughts and the crumbs of our provisions.',
                   DUBLIN, 'an-encounter', ('day', 'partly cloudy')),
    WeatherPassage('cloud', 'Over my head ragged clouds were drifting past',
                   JOURNEY_TO_THE_CENTER_OF_THE_EARTH, 'chapter-8'),
    WeatherPassage('cloud', 'Overhead the clouds were driving fast, albeit not a breath '
                            'stirred the shrubs about us.',
                   WAR_OF_THE_WORLDS, 'chapter-1-10'),
    WeatherPassage('cloud', 'Clouds were rising from the east, and already overcast a '
                            'part of the heavens.',
                   AROUND_THE_WORLD_IN_EIGHTY_DAYS, 'chapter-21'),
    WeatherPassage('cloud', 'heavy clouds working across the sky',
                   ANTONIA, 'chapter-1-12'),
    WeatherPassage('cloud', 'large tiers of dark, heavy clouds, which had been gradually '
                            'overspreading the sky for some time past, now formed one '
                            'black mass overhead',
                   PICKWICK_PAPERS, 'chapter-9', ('overcast',)),
    WeatherPassage('cloud', 'The night was dark with occasional gleams of moonlight '
                            'between the rents of the heavy clouds that scudded across '
                            'the sky.',
                   DRACULA, 'chapter-16', ('night',)),
    WeatherPassage('cloud', 'White massive clouds were piled up against a dark blue sky',
                   VOYAGE_OF_THE_BEAGLE, 'chapter-13', ('day', 'partly cloudy')),

    WeatherPassage('heat', 'In this heat every extra gesture was an affront to the common '
                           'store of life.',
                   GATSBY, 'chapter-7'),
    WeatherPassage('heat', 'It was dusty and so hot that on passing near water one longed '
                           'to bathe.',
                   WAR_AND_PEACE, 'chapter-2-3-2'),
    WeatherPassage('heat', 'In the street the heat was insufferable again',
                   CRIME_AND_PUNISHMENT, 'chapter-2-1'),
    WeatherPassage('heat', 'I don’t want to get stalled in this baking heat.',
                   GATSBY, 'chapter-7'),
    WeatherPassage('heat', 'it is so hot that the people turn their houses inside out and '
                           'sit in chairs upon the pavement',
                   BLEAK, 'chapter-19'),
    WeatherPassage('heat', 'It was a very hot day, and wonderfully dusty.',
                   ROUGHING_IT, 'chapter-45', ('day',)),
    WeatherPassage('heat', 'so hot that the dogwoods and scrub-oaks began to turn up the '
                           'silvery underside of their leaves',
                   ANTONIA, 'chapter-2-14', ('summer', 'day')),

    WeatherPassage('cold', 'I like the sternness and stillness of the world under this '
                           'frost.',
                   JANE, 'chapter-15'),
    WeatherPassage('cold', 'Their breath froze in the air as it left their mouths',
                   WHITE_FANG, 'chapter-1-1'),
    WeatherPassage('cold', 'The bitter cold and the heavy going had nearly knocked the '
                           'wind out of me',
                   ETHAN, 'prologue'),
    WeatherPassage('cold', 'it was bitter cold, and I dressed as well as I could for '
                           'shivering',
                   JANE, 'chapter-5'),
    WeatherPassage('cold', 'The frost was in his feet, and he kept lifting first one '
                           'forefoot and then the other.',
                   WHITE_FANG, 'chapter-3-4'),
    WeatherPassage('cold', 'all was still and petrified under the influence of a hard '
                           'frost.',
                   JANE, 'chapter-4', ('still',)),
    WeatherPassage('cold', 'The morning is bitterly cold; the furnace heat is grateful, '
                           'though we have heavy fur coats.',
                   DRACULA, 'chapter-26', ('morning',)),
    WeatherPassage('cold', 'when the days were shortening and the bite of the frost was '
                           'coming into the air',
                   WHITE_FANG, 'chapter-3-4', ('autumn',)),
    WeatherPassage('cold', 'the frost was white and hard.',
                   GREAT_EXPECTATIONS, 'chapter-7'),
)
