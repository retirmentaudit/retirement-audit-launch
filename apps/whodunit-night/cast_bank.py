"""Original settings and roles. No trademarked mystery brands."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class RoleCard:
    name: str
    costume: str
    hook: str
    want: str
    secret_tamer: str
    secret_adult: str


@dataclass(frozen=True)
class Theme:
    id: str
    title: str
    victim_name: str
    victim_blurb: str
    scene: str
    alibi_place: str
    alibi_keeper: str
    means_tamer: str
    means_adult: str
    motive_tamer: str
    motive_adult: str
    opening_tamer: str
    opening_adult: str
    herring_object: str
    roles: tuple[RoleCard, ...]


def _r(name, costume, hook, want, tamer, adult) -> RoleCard:
    return RoleCard(name, costume, hook, want, tamer, adult)


HARBOR = Theme(
    id="harbor",
    title="Lanterns on Gull Pier",
    victim_name="Marlowe Voss",
    victim_blurb="a fictional shipping host who exists only for this party",
    scene="chart room",
    alibi_place="dock-clock",
    alibi_keeper="the night harbormaster",
    means_tamer="the chart-room lamp chain, unhooked so the lamp dropped on a mark only one person set",
    means_adult="the chart-room nightcap, switched for the prop bottle from the crew's rude skit",
    motive_tamer="{role} is the only name the pier transfer cuts out tonight",
    motive_adult="{role} is the only name Marlowe crossed off the pier transfer, and {role} was about to be laughed out of the toast",
    opening_tamer=(
        "The lanterns on Gull Pier were lit for a toast. Marlowe Voss, a fictional shipping host who exists only "
        "for this party, was going to sign the pier over at nine. At 9:17 the lamps went out. At 9:20 Marlowe was "
        "in the chart room and would not wake up. Nobody at your table has done this. You are playing a part."
    ),
    opening_adult=(
        "The lanterns on Gull Pier were lit, the toasts were already a little too knowing, and Marlowe Voss, "
        "fictional and nobody's real date, was supposed to sign the pier over at nine. At 9:17 the lamps died. "
        "At 9:20 Marlowe was in the chart room, glass cracked, and would not wake up. There was already a wink, "
        "a bet, or a grudge at the table. Your friends did not do this. The characters you are playing might have."
    ),
    herring_object="glove",
    roles=(
        _r("Captain Ness", "navy coat and a brass anchor pin", "Won the regatta with a borrowed compass.", "Get the compass story buried before the toast.", "You still have the compass and you 'forgot' to give it back.", "You and the spouse have been caught sharing one glass. Play it as a rumor about the character."),
        _r("Pearl Quinn", "silk gloves and one wet hem", "Dives for show and for gossip.", "Keep Marlowe from canceling the pearl endorsement.", "The famous pearl was a painted marble.", "You sell fake pearls and very real rumors about who left with whom."),
        _r("Dock Reed", "knit cap and a rent ledger", "Collects the slip rent and the grudges.", "Stop anyone from opening the ledger.", "You skim the tip jar. It is petty and it is yours.", "You have been skimming the slip rent, and Marlowe finally noticed."),
        _r("Lila Crowe", "black dress and a family pin", "Claims a cousinship nobody can find.", "Be named in the toast.", "The family pin is from a thrift shop.", "The cousin story is a con, and the pin is stolen."),
        _r("Chef Brine", "apron over velvet", "Cooked the pairing for the toast.", "Keep the menu from being laughed at.", "The 'house stock' came from a box.", "You were paid to serve a cheeky toast and a worse menu."),
        _r("Harper Glass", "opera gloves and a tiny camera", "Photographs everyone, whether they like it.", "Bury one picture Marlowe threatened to buy.", "The camera was off. The prints are old.", "You sell candid photos. The real guests did not pose for anything."),
        _r("Sable Orth", "a tide chart and a cape", "Predicts the weather and other people's evenings.", "Hide the bet slips.", "The forecast was copied from the radio.", "You run a side bet on who leaves together."),
        _r("Jonah Pike", "rubber boots and a bow tie", "Says he is the harbormaster's nephew.", "Stop a phone call to the real harbormaster.", "You are not the nephew.", "You forged the nephew letter to get the dock job."),
        _r("Minta Cole", "an oilskin and a violin case", "Is supposed to play the toast song.", "Keep the fee Marlowe wanted back.", "You never learned the song.", "You were paid to play it badly so the toast would flop."),
        _r("Rufus Hale", "a captain's hat that is too clean", "Retired, and says so at length.", "Get the introduction Marlowe promised.", "You captained a rowboat, once.", "The retirement story covers a bar tab the size of a skiff."),
        _r("Nedda Shore", "sequins and a whistle", "Runs the lantern crew.", "Stop anyone from opening a lamp base.", "One lantern was never wired.", "You sold the copper out of the lanterns."),
        _r("Otto Vane", "a white suit with a stain on the cuff", "Wrote the toast and wants to give it.", "Give the speech anyway.", "The speech is mostly about you.", "The speech names a fictional rumor Marlowe forbade."),
    ),
)

LODGE = Theme(
    id="lodge",
    title="The Last Snow at Stag Glass Lodge",
    victim_name="Ida Glass",
    victim_blurb="the fictional owner of a lodge that is not a real hotel",
    scene="map mezzanine",
    alibi_place="mudroom boot-log",
    alibi_keeper="the night clerk",
    means_tamer="the mezzanine lamp chain, unhooked so the lamp dropped on a mark only one person set",
    means_adult="the mezzanine decanter, switched for the prop decanter from the lodge's rude skit",
    motive_tamer="{role} is the only name the lodge deed cuts out tonight",
    motive_adult="{role} is the only name Ida crossed off the lodge deed, after a toast that was going to get sharp",
    opening_tamer=(
        "Snow boxed in Stag Glass Lodge, a fictional place, and Ida Glass was going to sign the deed at nine. "
        "The fire was loud. At 9:17 the mezzanine lamp went out. At 9:20 Ida was on the map mezzanine and would "
        "not wake up. This is a game. The people at your table have not done this."
    ),
    opening_adult=(
        "Stag Glass Lodge was booked for a night that was already past polite. Ida Glass, fictional owner and "
        "nobody's actual relative, was going to sign the deed at nine. At 9:17 the mezzanine went dark. At 9:20 "
        "Ida would not wake up. Someone at the table, in the story, was a little too knowing. In real life, nobody was."
    ),
    herring_object="mitten",
    roles=(
        _r("Warden Holt", "a wool coat and a lodge key", "Keeps the keys and the quiet.", "Stay on the deed.", "You copied the key list and lost a line.", "You and the spouse have been caught sharing one glass. Play it as a rumor about the character."),
        _r("Robin Vale", "a red scarf and ski goggles on the forehead", "Arrives late and leaves with the gossip.", "Keep a seat at the signing.", "You cannot ski. The tan is from a bottle.", "You run a side bet on who shares a room."),
        _r("Chef Ember", "an apron and a copper spoon", "Cooked the signing supper.", "Stop a review of the pantry.", "The stew started in a jar.", "You were paid to spike the menu with a rude joke, not a real drug."),
        _r("Lottie Pike", "flannel and a deed folder", "Reads the paperwork out loud.", "Be the one who reads it.", "You skipped two pages on purpose.", "The folder includes a fake rumor you were going to announce."),
        _r("Grant Ives", "a too-new parka", "Claims he built the north wing.", "Get credit before the toast.", "You built a shelf.", "You forged the builder's invoice."),
        _r("Nora Flint", "mittens and a camera", "Films the snow and the arguments.", "Bury one clip.", "The camera died an hour ago.", "You sell the candid clips. Nobody here actually posed."),
        _r("Paget Snow", "a cape over long johns", "Tells fortunes by the fire.", "Hide the slips.", "The fortunes are last year's.", "The slips are bets on who leaves together."),
        _r("Hugh Cabin", "boots and a borrowed tie", "Says he is the night clerk's cousin.", "Avoid a call to the real clerk.", "You are not the cousin.", "You forged the cousin note to get a room key."),
        _r("Moss Keller", "a fiddle case and a knit hat", "Is supposed to play the signing song.", "Keep the fee.", "You never learned the song.", "You were paid to play it badly."),
        _r("Bridie Cole", "a clean ranger hat", "Retired from a mountain no one can find.", "Get Ida's introduction.", "You hiked one easy trail.", "The ranger story covers a tab at the lodge bar."),
        _r("Ansel Hart", "sequins under a parka", "Runs the lamp crew.", "Keep the lamp bases shut.", "One lamp was never wired.", "You sold the copper out of the lamps."),
        _r("Kit Mercer", "a white sweater with ash on the cuff", "Wrote the toast.", "Give the speech anyway.", "The speech is about you.", "The speech names a fictional rumor Ida forbade."),
    ),
)

ROOF = Theme(
    id="roof",
    title="Midnight on the Roof",
    victim_name="Vera Quill",
    victim_blurb="a fictional patron of a rooftop telescope club",
    scene="dome",
    alibi_place="elevator-log",
    alibi_keeper="the night desk",
    means_tamer="the dome blackout switch, thrown so the lamp dropped on a mark only one person set",
    means_adult="the dome flask, switched for the prop flask from the club's rude skit",
    motive_tamer="{role} is the only name the telescope endowment cuts out tonight",
    motive_adult="{role} is the only name Vera cut from the endowment, in the middle of a toast that was already too personal",
    opening_tamer=(
        "The roof telescope was booked for a clear night and a short speech. Vera Quill, a fictional patron, "
        "was going to sign the endowment at nine. At 9:17 the dome went dark. At 9:20 Vera was in the dome and "
        "would not wake up. You are playing a part. No one at the table has done this."
    ),
    opening_adult=(
        "Midnight on the roof was supposed to be stars and a toast that was a little too knowing. Vera Quill, "
        "fictional and not a real donor, was going to sign the endowment at nine. At 9:17 the dome blacked out. "
        "At 9:20 Vera would not wake up. The gossip was invented with the rest."
    ),
    herring_object="lens cloth",
    roles=(
        _r("Ivo Lang", "a long coat and a brass star pin", "Claims the best eye on the roof.", "Keep the pin's story quiet.", "You borrowed the good eyepiece and kept it.", "You and the spouse have been caught sharing one glass. Play it as a rumor about the character."),
        _r("Nova Pell", "silver gloves and a star chart", "Names constellations and secrets.", "Stay on the endowment.", "The chart is printed from a poster.", "You take bets on who shares a cab home."),
        _r("Helio Marsh", "an apron and a thermos", "Pours the roof cocoa.", "Keep the thermos unquestioned.", "The cocoa is from a packet.", "You were paid to serve a rude toast, not a real substance."),
        _r("Dome Ellis", "a folder and indoor shoes", "Reads the endowment aloud.", "Be the reader.", "You skipped a page.", "You planned to announce a fictional rumor."),
        _r("Orb Quinn", "a new jacket and a hard hat", "Says they built the dome rail.", "Get the credit.", "You tightened one bolt.", "You forged the builder's note."),
        _r("Astra Cole", "a camera and a scarf", "Films the sky and the faces.", "Bury one frame.", "The camera was off.", "You sell candid frames. No real guest posed."),
        _r("Nadir Sol", "a cape and a flashlight", "Predicts meteors and marriages.", "Hide the slips.", "The meteor times are copied.", "The slips bet on who leaves together."),
        _r("Vega Dunn", "loafers and a lanyard", "Says they are the night desk's sibling.", "Avoid the real desk.", "You are not the sibling.", "You forged the lanyard."),
        _r("Rigel Fox", "a flute case", "Is supposed to play lights-out.", "Keep the fee.", "You never learned the piece.", "You were paid to play it badly."),
        _r("Comet Brice", "a spotless observatory coat", "Retired from a sky no one can check.", "Get Vera's introduction.", "You visited one planetarium.", "The coat covers a tab at the roof bar."),
        _r("Pavo Rhee", "sequins and a socket wrench", "Runs the dome lamps.", "Keep the lamp housings shut.", "One lamp was never wired.", "You sold the copper."),
        _r("Atlas Cho", "a white jacket with ink on the cuff", "Wrote the night's speech.", "Give it anyway.", "The speech is about you.", "The speech names a fictional rumor."),
    ),
)

RIVER = Theme(
    id="river",
    title="The Magnolia Current",
    victim_name="June Hart",
    victim_blurb="the fictional owner of a riverboat that is not a famous liner",
    scene="paddle gallery",
    alibi_place="purser bell-book",
    alibi_keeper="the purser",
    means_tamer="the gallery lamp chain, unhooked so the lamp dropped on a mark only one person set",
    means_adult="the gallery cordial, switched for the prop bottle from the boat's rude skit",
    motive_tamer="{role} is the only name the boat shares cut out tonight",
    motive_adult="{role} is the only name June struck off the boat shares, right before a toast that was going to get sharp",
    opening_tamer=(
        "The Magnolia Current is a made-up riverboat, not a famous one. June Hart was going to sign the shares "
        "at nine. At 9:17 the paddle gallery went dark. At 9:20 June would not wake up. This is fiction. "
        "Your table is playing parts."
    ),
    opening_adult=(
        "The Magnolia Current had a band, a toast that was a little too knowing, and June Hart, a fictional owner. "
        "The shares were supposed to be signed at nine. At 9:17 the gallery lamps died. At 9:20 June would not "
        "wake up. The rumor was invented with the rest."
    ),
    herring_object="handkerchief",
    roles=(
        _r("Mae Current", "a river coat and a brass wheel pin", "Steers the stories, if not the boat.", "Keep the pin unquestioned.", "You borrowed the spare wheel key.", "You and the spouse have been caught sharing one glass. Play it as a rumor about the character."),
        _r("Hollis Reed", "white gloves and a damp hem", "Knows every cabin and every rumor.", "Stay on the share list.", "The 'family cabin' was never yours.", "You book side bets on who shares a cabin."),
        _r("Delta Crowe", "an apron and a copper cup", "Pours the signing cordial.", "Keep the cup ordinary.", "The cordial is juice.", "You were paid to pour a rude toast, not a real dose."),
        _r("Bo Ames", "a folder and a purser's spare pen", "Reads the shares aloud.", "Be the one holding the pen.", "You skipped a line.", "You meant to read out a fictional rumor."),
        _r("Ruthie Lock", "a new cap and a coil of rope", "Says they rigged the paddle brace.", "Get the credit.", "You tied one knot.", "You forged the rigger's chit."),
        _r("Palmer Reed", "a camera and a sun hat at night", "Photographs the river and the faces.", "Bury one plate.", "The camera was empty.", "You sell candids. No real guest posed."),
        _r("Silt James", "a cape and a folded chart", "Predicts bends in the river and in marriages.", "Hide the slips.", "The chart is a souvenir.", "The slips bet on who leaves together."),
        _r("Nim Hawke", "deck shoes and a borrowed badge", "Says they are the purser's cousin.", "Avoid the real purser.", "You are not the cousin.", "You forged the badge."),
        _r("Calla Wren", "a banjo case", "Is supposed to play the signing song.", "Keep the fee.", "You never learned it.", "You were paid to play it badly."),
        _r("Hugo Keel", "a captain's hat with no wear", "Retired from a river no one has heard of.", "Get June's introduction.", "You rowed a pond.", "The hat covers a bar tab."),
        _r("Pearline Ott", "sequins and a lamp key", "Runs the gallery lamps.", "Keep the bases shut.", "One lamp was never wired.", "You sold the copper."),
        _r("Wade Magnolia", "a white suit with a river stain", "Wrote the toast.", "Give the speech anyway.", "It is about you.", "It names a fictional rumor."),
    ),
)

GLASS = Theme(
    id="glasshouse",
    title="The Night-Blooming Glasshouse",
    victim_name="Professor Lumen",
    victim_blurb="a fictional botanist, not a real teacher and not at a real school",
    scene="night-bloom hall",
    alibi_place="gatehouse stamp-book",
    alibi_keeper="the gate attendant",
    means_tamer="the hall lamp chain, unhooked so the lamp dropped on a mark only one person set",
    means_adult="the hall cordial, switched for the prop bottle from the garden club's rude skit",
    motive_tamer="{role} is the only name the glasshouse grant cuts out tonight",
    motive_adult="{role} is the only name Lumen cut from the grant, during a toast that was already too sharp",
    opening_tamer=(
        "The glasshouse was open for one night bloom and a short grant signing. Professor Lumen is fictional "
        "and teaches no one. At 9:17 the night-bloom hall went dark. At 9:20 Lumen would not wake up. "
        "Your guests are playing parts. They have not done this."
    ),
    opening_adult=(
        "The night bloom was an excuse for a toast that got a little too knowing. Professor Lumen, fictional and "
        "not a real teacher, was going to sign the grant at nine. At 9:17 the hall went dark. At 9:20 Lumen "
        "would not wake up. The rumor is part of the game."
    ),
    herring_object="gardening glove",
    roles=(
        _r("Fern Adler", "a linen coat and a brass leaf pin", "Names every plant and a few grudges.", "Keep the pin's story quiet.", "You borrowed the prize shears.", "You and the spouse have been caught sharing one glass. Play it as a rumor about the character."),
        _r("Moss Quinn", "silk cuffs and damp shoes", "Knows which door sticks and who argued.", "Stay on the grant.", "You mislabeled the prize bloom on purpose.", "You take bets on who leaves together."),
        _r("Chef Basil", "an apron and a copper sprayer", "Set the pairing for the signing.", "Keep the sprayer ordinary.", "The syrup is from a bottle.", "You were paid for a rude toast, not a real dose."),
        _r("Ivy Pell", "a folder and garden clogs", "Reads the grant aloud.", "Hold the folder.", "You skipped a paragraph.", "You planned to announce a fictional rumor."),
        _r("Grant Rowe", "a new smock and a trowel", "Says they glazed the east wall.", "Get the credit.", "You replaced one pane.", "You forged the glazier's bill."),
        _r("Lark Glass", "a camera and pollen on the sleeve", "Photographs blooms and faces.", "Bury one frame.", "The camera was off.", "You sell candids. No real guest posed."),
        _r("Sage Orth", "a cape and a humidity chart", "Predicts blooms and breakups.", "Hide the slips.", "The chart is copied.", "The slips are bets on who leaves together."),
        _r("Heath Pike", "boots and a borrowed badge", "Says they are the attendant's sibling.", "Avoid the real attendant.", "You are not the sibling.", "You forged the badge."),
        _r("Posy Cole", "a violin case", "Is supposed to play lights-down.", "Keep the fee.", "You never learned the piece.", "You were paid to play it badly."),
        _r("Orchid Hale", "a spotless lab coat", "Retired from a garden no one can visit.", "Get Lumen's introduction.", "You keep one windowsill plant.", "The coat covers a bar tab."),
        _r("Briar Shore", "sequins and a lamp key", "Runs the grow lamps.", "Keep the housings shut.", "One lamp was never wired.", "You sold the copper."),
        _r("Yarrow Vane", "a white jacket with soil on the cuff", "Wrote the toast.", "Give it anyway.", "It is about you.", "It names a fictional rumor."),
    ),
)

SLEEPER = Theme(
    id="sleeper",
    title="Car 7 of the Inland Star",
    victim_name="Ned Barr",
    victim_blurb="the fictional owner of a private rail car on a made-up line",
    scene="observation bench",
    alibi_place="porter call-sheet",
    alibi_keeper="the porter",
    means_tamer="the bench lamp cord, loosened so the lamp dropped on a mark only one person set",
    means_adult="the bench flask, switched for the prop flask from the club car's rude skit",
    motive_tamer="{role} is the only name the private-car shares cut out tonight",
    motive_adult="{role} is the only name Ned struck off the car shares, before a toast that was going to get sharp",
    opening_tamer=(
        "Car 7 of the Inland Star is a made-up train, not a famous one. Ned Barr was going to sign the private "
        "car over at nine. At 9:17 the observation bench went dark. At 9:20 Ned would not wake up. "
        "This is a game for adults. No guest has done this."
    ),
    opening_adult=(
        "The Inland Star is fictional, and so is Ned Barr. The club car was already a little too knowing when "
        "the shares were supposed to be signed at nine. At 9:17 the observation bench went dark. At 9:20 Ned "
        "would not wake up. The rumor is part of the script."
    ),
    herring_object="ticket stub",
    roles=(
        _r("Ness Hollow", "a rail coat and a brass car pin", "Knows every berth and pretends not to.", "Keep the pin unquestioned.", "You kept a spare berth key.", "You and the spouse have been caught sharing one glass. Play it as a rumor about the character."),
        _r("Cabin Quinn", "gloves and a rumpled collar", "Hears everything through the wall.", "Stay on the share list.", "You switched two luggage tags as a joke.", "You book bets on who shares a berth."),
        _r("Diner Brine", "an apron and a silver pot", "Pours the club-car coffee.", "Keep the pot ordinary.", "The coffee is yesterday's.", "You were paid for a rude toast, not a real dose."),
        _r("Clerk Crowe", "a folder and a conductor's spare punch", "Reads the shares aloud.", "Hold the punch.", "You skipped a line.", "You meant to announce a fictional rumor."),
        _r("Brake Ives", "a new cap and a lantern", "Says they set the car's brake rig.", "Get the credit.", "You oiled one hinge.", "You forged the mechanic's chit."),
        _r("Flash Cole", "a camera and a sleeping mask on the forehead", "Photographs the platform and the faces.", "Bury one frame.", "The camera was empty.", "You sell candids. No real guest posed."),
        _r("Berth Orth", "a cape and a timetable", "Predicts delays and romances.", "Hide the slips.", "The timetable is out of date.", "The slips bet on who leaves together."),
        _r("Kin Pike", "loafers and a borrowed badge", "Says they are the porter's cousin.", "Avoid the real porter.", "You are not the cousin.", "You forged the badge."),
        _r("Whistle Cole", "a harmonica case", "Is supposed to play arrival.", "Keep the fee.", "You never learned the tune.", "You were paid to play it badly."),
        _r("Retired Hale", "a conductor hat with no shine worn off", "Retired from a line that does not exist.", "Get Ned's introduction.", "You rode once.", "The hat covers a club-car tab."),
        _r("Lamp Shore", "sequins and a socket key", "Runs the car lamps.", "Keep the housings shut.", "One lamp was never wired.", "You sold the copper."),
        _r("Speech Vane", "a white jacket with ink on the cuff", "Wrote the toast.", "Give it anyway.", "It is about you.", "It names a fictional rumor."),
    ),
)

THEME_LIST: tuple[Theme, ...] = (HARBOR, LODGE, ROOF, RIVER, GLASS, SLEEPER)
THEMES = {theme.id: theme for theme in THEME_LIST}
