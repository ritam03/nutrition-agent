"""Household units and number words (English, Hindi, Bengali) -> canonical forms.

All keys are in normalized form (see text.normalize), so plurals are already stripped.
"""

UNITS = ("g", "ml", "piece", "katori", "bowl", "cup", "glass", "plate", "tsp", "tbsp",
         "ladle", "slice", "handful", "packet", "bottle", "peg")

UNIT_SYNONYMS: dict[str, str] = {
    # grams / ml
    "g": "g", "gm": "g", "gram": "g", "gr": "g", "grm": "g", "ग्राम": "g", "গ্রাম": "g",
    "ml": "ml", "mls": "ml",
    # katori / bowl
    "katori": "katori", "katoree": "katori", "vati": "katori", "wati": "katori",
    "kotori": "katori", "bati": "katori", "कटोरी": "katori", "বাটি": "katori",
    "bowl": "bowl", "बाउल": "bowl",
    # cup / glass
    "cup": "cup", "कप": "cup", "কাপ": "cup",
    "glass": "glass", "glasse": "glass", "gilas": "glass", "gilaas": "glass", "glas": "glass",
    "गिलास": "glass", "গ্লাস": "glass",
    # plate
    "plate": "plate", "plat": "plate", "प्लेट": "plate", "প্লেট": "plate",
    # pieces
    "piece": "piece", "pc": "piece", "pcs": "piece", "pice": "piece", "no": "piece",
    "nos": "piece", "pis": "piece", "पीस": "piece", "পিস": "piece", "টুকরো": "piece",
    "slice": "slice", "स्लाइस": "slice",
    # spoons
    "tsp": "tsp", "teaspoon": "tsp", "spoon": "tsp", "chammach": "tsp", "chamach": "tsp",
    "chamch": "tsp", "chamuch": "tsp", "चम्मच": "tsp", "চামচ": "tsp",
    "tbsp": "tbsp", "tablespoon": "tbsp", "tbs": "tbsp",
    "ladle": "ladle", "karchi": "ladle", "kadchi": "ladle", "करछी": "ladle", "হাতা": "ladle",
    "handful": "handful", "mutthi": "handful", "muthi": "handful", "मुट्ठी": "handful",
    "packet": "packet", "pack": "packet", "pkt": "packet", "पैकेट": "packet",
    "bottle": "bottle", "बोतल": "bottle",
    "peg": "peg",
}

NUMBER_WORDS: dict[str, float] = {
    # English
    "a": 1, "an": 1, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6,
    "seven": 7, "eight": 8, "nine": 9, "ten": 10, "half": 0.5, "quarter": 0.25,
    "couple": 2, "single": 1,
    # Hindi (Latin)
    "ek": 1, "do": 2, "teen": 3, "tin": 3, "char": 4, "chaar": 4, "panch": 5, "paanch": 5,
    "chhe": 6, "che": 6, "saat": 7, "aath": 8, "nau": 9, "das": 10,
    "aadha": 0.5, "adha": 0.5, "aadhi": 0.5, "adhi": 0.5, "aadhe": 0.5,
    "dedh": 1.5, "derh": 1.5, "dhai": 2.5, "dhaai": 2.5, "arhai": 2.5,
    # Hindi (Devanagari)
    "एक": 1, "दो": 2, "तीन": 3, "चार": 4, "पांच": 5, "पाँच": 5, "छह": 6, "सात": 7,
    "आठ": 8, "नौ": 9, "दस": 10, "आधा": 0.5, "आधी": 0.5, "डेढ़": 1.5, "ढाई": 2.5,
    # Bengali (Latin), with the common -ta/-to/-te classifiers
    "ekta": 1, "dui": 2, "duto": 2, "duita": 2, "tinte": 3, "charte": 4, "panchta": 5,
    "adh": 0.5, "der": 1.5, "arai": 2.5,
    # Bengali script
    "এক": 1, "একটা": 1, "দুই": 2, "দুটো": 2, "তিন": 3, "তিনটে": 3, "চার": 4, "চারটে": 4,
    "পাঁচ": 5, "আধ": 0.5, "আধা": 0.5, "দেড়": 1.5, "আড়াই": 2.5,
}

# Words that carry no meaning for food lookup.
FILLERS = frozenset({"a", "an", "of", "ka", "ki", "ke", "the", "some", "my", "usual",
                     "about", "around", "approx", "x", "bhar", "full", "का", "की", "के", "ভর্তি",
                     # Bengali classifiers written as separate words: "২ টা রুটি"
                     "টা", "টি", "টো", "ta", "ti", "to"})
