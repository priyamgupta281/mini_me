"""Invented messages for the blind comparison.

They tell the owner something instead of asking, because a question only they can answer should get
a placeholder, which says nothing about style.
"""

from mini_me.types import Audience

MESSAGES = {
    Audience.FRIEND: (
        "bhai finally gym join kar liya",
        "I just burnt my dinner again",
        "aaj office mein pura din meeting thi",
        "I cleared my driving test!!",
        "yaar ye movie itni bakwas thi",
        "sorry I can't make it tonight, stuck at work",
        "my laptop died in the middle of a presentation",
        "tu toh bilkul bhool gaya mujhe",
        "ordered pizza for the third time this week",
        "neighbours are playing loud music at 2am again",
        "naya phone le liya maine",
        "I've decided to wake up at 5am every day from now on",
    ),
    Audience.FAMILY: (
        "aaj ghar pe gajar ka halwa banaya",
        "mausi ka phone aaya tha, sabko yaad kar rahi thi",
        "yahan bahut baarish ho rahi hai",
        "your cousin got into engineering college",
        "khana time pe khaya karo",
        "aaj bijli subah se nahi hai",
        "we reached home safely",
        "papa ne naya phone chalana seekh liya",
        "found your old school photos today",
        "ghutne mein thoda dard hai aaj",
        "the plants on the balcony are finally flowering",
        "bahut din ho gaye tumhari awaaz sune",
    ),
    Audience.WORK: (
        "The client approved the first version",
        "I pushed the fix, the build is green now",
        "Sorry, I missed your message yesterday",
        "The meeting has moved to 4pm on Thursday",
        "Thanks for your help with the report",
        "I'm on leave tomorrow, back on Monday",
        "The staging server is down again",
        "I've shared the notes from today's call",
        "bhai demo acha gaya, client khush tha",
        "I made a mistake in the numbers I sent this morning",
        "We have a new person joining the team next week",
        "The deadline got pushed by a week",
    ),
}
