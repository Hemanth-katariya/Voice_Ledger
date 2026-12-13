"""Keyword lists for the rule parser, in one place so they are easy to extend.

Covers Hindi in Roman and Devanagari script, English, and basic Telugu
(Telugu script always; Roman Telugu number words only when the language is te).

Every word below goes through norm() when the module loads, so you can write
Devanagari with or without nukta (ज़ / ज) and with chandrabindu or anusvara
(पाँच / पांच): both spellings match.
"""

import unicodedata


def norm(word: str) -> str:
    """Lowercase and fold spelling variants that speech engines mix up."""
    w = unicodedata.normalize("NFD", word.lower())
    w = w.replace("़", "")          # Devanagari nukta: ज़ -> ज, ड़ -> ड
    w = w.replace("ँ", "ं")    # chandrabindu -> anusvara: ँ -> ं
    w = w.replace("‌", "").replace("‍", "")  # zero-width joiners
    return unicodedata.normalize("NFC", w)


# ---------------------------------------------------------------- numbers

HINDI_NUMBERS = {
    1: ["ek", "एक"],
    2: ["do", "दो"],
    3: ["teen", "tin", "तीन"],
    4: ["char", "chaar", "चार"],
    5: ["paanch", "panch", "paach", "पांच", "पाँच"],
    6: ["chhe", "chhah", "chhai", "chhay", "छह", "छः", "छे", "छै"],
    7: ["saat", "sat", "सात"],
    8: ["aath", "ath", "आठ"],
    9: ["nau", "नौ"],
    10: ["das", "दस"],
    11: ["gyarah", "gyara", "gyaarah", "ग्यारह"],
    12: ["barah", "baarah", "baara", "बारह"],
    13: ["terah", "तेरह"],
    14: ["chaudah", "chauda", "chodah", "चौदह"],
    15: ["pandrah", "pandra", "pandhra", "पंद्रह", "पन्द्रह"],
    16: ["solah", "sola", "सोलह"],
    17: ["satrah", "satra", "सत्रह"],
    18: ["atharah", "athara", "athaarah", "अठारह"],
    19: ["unnis", "unees", "unis", "उन्नीस"],
    20: ["bees", "bis", "बीस"],
    25: ["pachees", "pachchees", "pachis", "पच्चीस"],
    30: ["tees", "tis", "तीस"],
    40: ["chalees", "chalis", "चालीस"],
    50: ["pachaas", "pachas", "पचास"],
    60: ["saath", "sath", "साठ"],
    70: ["sattar", "सत्तर"],
    80: ["assi", "assee", "अस्सी"],
    90: ["nabbe", "nabbey", "नब्बे"],
    # Every other number has its own word: "pachpan sau" = 5500
    21: ["ikkis", "ikkees", "ekkis", "इक्कीस"],
    22: ["bais", "baais", "baees", "बाईस", "बाइस"],
    23: ["teis", "teees", "teyis", "तेईस", "तेइस"],
    24: ["chaubis", "chaubees", "chobis", "चौबीस"],
    26: ["chhabbis", "chabbis", "chhabbees", "छब्बीस"],
    27: ["sattais", "sattaais", "satais", "सत्ताईस", "सत्ताइस"],
    28: ["atthais", "athais", "atthaais", "aththais", "अट्ठाईस", "अठ्ठाईस", "अठाईस", "अट्ठाइस"],
    29: ["untees", "unatis", "untis", "unnatis", "उनतीस", "उन्तीस"],
    31: ["ikattis", "ikatis", "iktis", "iktees", "इकतीस", "इकत्तीस"],
    32: ["battis", "batis", "battees", "बत्तीस"],
    33: ["taintis", "tentis", "taintees", "tetis", "तैंतीस", "तेंतीस"],
    34: ["chauntis", "chautis", "chauntees", "चौंतीस"],
    35: ["paintis", "pentis", "paintees", "pentees", "पैंतीस"],
    36: ["chhattis", "chattis", "chhattees", "छत्तीस"],
    37: ["saintis", "sentis", "saintees", "सैंतीस"],
    38: ["adtis", "artis", "adtees", "अड़तीस"],
    39: ["untalis", "unchalis", "untalees", "उनतालीस", "उन्तालीस"],
    41: ["iktalis", "iktalees", "ektalis", "इकतालीस"],
    42: ["bayalis", "byalis", "bayalees", "बयालीस"],
    43: ["taintalis", "tentalis", "taintalees", "तैंतालीस"],
    44: ["chauvalis", "chavalis", "chauwalis", "chauvalees", "चौवालीस", "चवालीस"],
    45: ["paintalis", "pentalis", "paintalees", "pentalees", "पैंतालीस"],
    46: ["chhiyalis", "chiyalis", "chhiyalees", "छियालीस"],
    47: ["saintalis", "sentalis", "saintalees", "सैंतालीस"],
    48: ["adtalis", "artalis", "adtalees", "अड़तालीस"],
    49: ["unchas", "unanchas", "unchaas", "उनचास", "उन्चास"],
    51: ["ikyavan", "ikyawan", "ikavan", "इक्यावन"],
    52: ["bavan", "baavan", "bawan", "बावन"],
    53: ["tirpan", "tirepan", "trepan", "तिरपन", "तिरेपन"],
    54: ["chauvan", "chauwan", "chavvan", "चौवन", "चौअन"],
    55: ["pachpan", "pachapan", "pachpann", "पचपन"],
    56: ["chhappan", "chappan", "छप्पन"],
    57: ["sattavan", "sattawan", "satavan", "सत्तावन"],
    58: ["atthavan", "atthawan", "athavan", "athawan", "अट्ठावन", "अठ्ठावन", "अठावन"],
    59: ["unsath", "unsaath", "उनसठ"],
    61: ["iksath", "iksaath", "इकसठ"],
    62: ["basath", "baasath", "बासठ"],
    63: ["tirsath", "tiresath", "trisath", "तिरसठ", "तिरेसठ"],
    64: ["chaunsath", "chausath", "चौंसठ", "चौसठ"],
    65: ["painsath", "pensath", "painsaath", "पैंसठ"],
    66: ["chhiyasath", "chiyasath", "छियासठ"],
    67: ["sadsath", "sarsath", "सड़सठ"],
    68: ["adsath", "arsath", "अड़सठ"],
    69: ["unhattar", "unahattar", "उनहत्तर"],
    71: ["ikhattar", "ikahattar", "इकहत्तर"],
    72: ["bahattar", "bahatar", "बहत्तर"],
    73: ["tihattar", "tihatar", "तिहत्तर"],
    74: ["chauhattar", "chohattar", "चौहत्तर"],
    75: ["pachhattar", "pachattar", "pachhatar", "pichhattar", "pichattar", "पचहत्तर", "पिचहत्तर"],
    76: ["chhihattar", "chihattar", "छिहत्तर"],
    77: ["satattar", "satahattar", "सतहत्तर"],
    78: ["athhattar", "athattar", "athahattar", "अठहत्तर"],
    79: ["unasi", "unaasi", "उन्यासी", "उनासी"],
    81: ["ikyasi", "ikyaasi", "इक्यासी"],
    82: ["bayasi", "byasi", "बयासी"],
    83: ["tirasi", "tiraasi", "तिरासी"],
    84: ["chaurasi", "chaurasee", "चौरासी"],
    85: ["pachasi", "pachaasi", "पचासी"],
    86: ["chhiyasi", "chiyasi", "छियासी"],
    87: ["sattasi", "satasi", "सत्तासी"],
    88: ["atthasi", "athasi", "अट्ठासी", "अठ्ठासी", "अठासी"],
    89: ["navasi", "nawasi", "नवासी"],
    91: ["ikyanave", "ikyanve", "ikyanbe", "इक्यानवे", "इक्यानबे"],
    92: ["banave", "baanve", "banve", "बानवे", "बानबे"],
    93: ["tiranave", "tiranve", "तिरानवे", "तिरानबे"],
    94: ["chauranave", "chauranve", "चौरानवे", "चौरानबे"],
    95: ["pachanave", "pachanve", "panchanave", "पचानवे", "पंचानवे", "पंचानबे"],
    96: ["chhiyanave", "chhiyanve", "chiyanve", "छियानवे", "छियानबे"],
    97: ["sattanave", "sattanve", "सत्तानवे", "सत्तानबे"],
    98: ["atthanave", "atthanve", "athanve", "अट्ठानवे", "अठ्ठानवे", "अठानवे", "अट्ठानबे"],
    99: ["ninyanave", "ninyanve", "ninanve", "निन्यानवे", "निन्यानबे"],
    1.5: ["dedh", "derh", "डेढ़", "डेढ"],
    2.5: ["dhai", "dhaai", "adhai", "arhai", "ढाई", "अढ़ाई"],
}

ENGLISH_NUMBERS = {
    1: ["one"], 2: ["two"], 3: ["three"], 4: ["four"], 5: ["five"],
    6: ["six"], 7: ["seven"], 8: ["eight"], 9: ["nine"], 10: ["ten"],
    11: ["eleven"], 12: ["twelve"], 13: ["thirteen"], 14: ["fourteen"],
    15: ["fifteen"], 16: ["sixteen"], 17: ["seventeen"], 18: ["eighteen"],
    19: ["nineteen"], 20: ["twenty"], 30: ["thirty"], 40: ["forty"],
    50: ["fifty"], 60: ["sixty"], 70: ["seventy"], 80: ["eighty"], 90: ["ninety"],
}

TELUGU_NUMBERS = {
    1: ["ఒకటి", "ఒక"], 2: ["రెండు"], 3: ["మూడు"], 4: ["నాలుగు"],
    5: ["ఐదు", "అయిదు"], 6: ["ఆరు"], 7: ["ఏడు"], 8: ["ఎనిమిది"],
    9: ["తొమ్మిది"], 10: ["పది"], 11: ["పదకొండు"], 12: ["పన్నెండు"], 13: ["పదమూడు"],
    14: ["పద్నాలుగు", "పధ్నాలుగు"], 15: ["పదిహేను", "పదహైదు"], 16: ["పదహారు"], 17: ["పదిహేడు"],
    18: ["పద్దెనిమిది", "పధ్ధెనిమిది"], 19: ["పంతొమ్మిది", "పందొమ్మిది"],
    20: ["ఇరవై"], 30: ["ముప్పై"], 40: ["నలభై"], 50: ["యాభై"],
    60: ["అరవై"], 70: ["డెబ్బై", "డెబ్భై"], 80: ["ఎనభై"], 90: ["తొంభై", "తొంబై"],
    1.5: ["ఒకటిన్నర"], 2.5: ["రెండున్నర"], 3.5: ["మూడున్నర"], 4.5: ["నాలుగున్నర"], 5.5: ["ఐదున్నర"],
}

# Telugu counts people with their own number words: "ఇద్దరు" is two persons
PEOPLE_NUMBERS = {
    "ఒకరు": 1, "ఇద్దరు": 2, "ముగ్గురు": 3, "నలుగురు": 4, "ఐదుగురు": 5, "అయిదుగురు": 5,
    "ఆరుగురు": 6, "ఏడుగురు": 7, "ఎనమండుగురు": 8,
    "ఆరుమంది": 6, "ఏడుమంది": 7, "ఎనిమిదిమంది": 8, "తొమ్మిదిమంది": 9, "పదిమంది": 10,
    "iddaru": 2, "mugguru": 3, "naluguru": 4, "aiduguru": 5,
}

# Roman Telugu number words clash with Hindi words, so they are only used
# when the language is Telugu.
TELUGU_ROMAN_NUMBERS = {
    1: ["okati", "oka"], 2: ["rendu"], 3: ["moodu", "mudu"], 4: ["naalugu", "nalugu"],
    5: ["aidu", "ayidu"], 6: ["aaru"], 7: ["edu", "eedu"], 8: ["enimidi"],
    9: ["tommidi"], 10: ["padi"], 11: ["padakondu"], 12: ["pannendu"], 13: ["padamoodu", "padamudu"],
    14: ["padnalugu", "padhnalugu"], 15: ["padihenu", "padhihenu", "padihenu"], 16: ["padaharu", "padahaaru"],
    17: ["padihedu"], 18: ["paddenimidi"], 19: ["pantommidi"], 20: ["iravai"], 30: ["muppai"],
    40: ["nalabhai", "nalabai"], 50: ["yaabhai", "yabai", "yabhai"], 60: ["aravai"], 70: ["debbai"],
    80: ["enabhai", "enabai"], 90: ["tombhai", "tombai"],
}

# x 100, joined with the number before it: "pandrah sau" = 1500
HUNDRED_WORDS = ["sau", "सौ", "hundred", "hundreds", "వంద", "వందలు", "వందల", "నూట", "నూరు"]
TELUGU_ROMAN_HUNDRED = ["vanda", "vandha", "vandalu", "vandala"]

# Bigger multipliers: "dhai hazaar" = 2500, "do lakh pachaas hazaar" = 250000
BIG_MULTIPLIERS = {
    1000: ["hazaar", "hazar", "hajar", "hajaar", "hazzar", "हज़ार", "हजार",
           "thousand", "thousands", "వెయ్యి", "వేయి", "వేలు", "వేల"],
    100000: ["lakh", "lakhs", "lac", "lacs", "laakh", "लाख", "లక్ష", "లక్షలు", "లక్షల"],
    10000000: ["crore", "crores", "karod", "karor", "करोड़", "కోటి"],
}
TELUGU_ROMAN_BIG = {1000: ["veyyi", "veyi", "velu", "vela"], 100000: ["laksha", "lakshalu"]}

# "5k" = 5000. Only counts straight after a digit.
K_SUFFIX = ["k"]

# Added to the number that follows: "saade teen" = 3.5, "sava sau" = 125
FRACTION_MODIFIERS = {
    0.5: ["saade", "sade", "saadhe", "sadhe", "साढ़े", "साढे"],
    0.25: ["sava", "savaa", "sawa", "सवा"],
    -0.25: ["paune", "pone", "पौने"],
}

# Words that are numbers only when a multiplier, unit, trade or rupee word
# follows ("do sau", "do bori"), because they also mean "give" / "with".
AMBIGUOUS_NUMBER_WORDS = ["do", "saath", "sath", "chauvan", "chauwan", "bavan", "bawan"]   # the last four are also names

# ---------------------------------------------------------------- amount clues

# A number followed by one of these is the amount: "1200 mein", "500 rupaye"
AMOUNT_MARKERS_AFTER = [
    "rupaye", "rupaiye", "rupay", "rupaya", "rupees", "rupee", "rs", "ru", "inr",
    "mein", "me", "ka", "ke", "only",
    "रुपये", "रुपए", "रूपये", "रूपए", "रुपया", "रु", "में", "का", "के",
    "రూపాయలు", "రూపాయి", "రూ",
]
# A number preceded by one of these is the amount: "₹500", "rs 500", "for 1200"
AMOUNT_MARKERS_BEFORE = ["₹", "rs", "inr", "for", "रु", "రూ"]

# A number followed by one of these is not money at all: "2 baje", "3 din"
NOT_AMOUNT_AFTER = ["baje", "बजे", "din", "दिन", "day", "days", "ghante", "घंटे",
                    "hours", "tarikh", "तारीख", "తేదీ", "గంటలు", "రోజులు"]

# ---------------------------------------------------------------- entry types

ADVANCE_WORDS = [
    "advance", "advanced", "adv", "edvance", "adwance", "peshgi",
    "advans", "advanc", "advanse", "advence", "advanz", "adwans", "edvans", "edvanse", "advanace", "avance",
    "एडवांस", "अडवांस", "एडवान्स", "अडवान्स", "पेशगी",
    "అడ్వాన్స్", "అడ్వాన్సు",
]

# wage: wages paid to a worker (not an advance against future wages)
WAGE_WORDS = [
    "mazdoori", "majdoori", "mazduri", "majduri", "majoori", "majuri", "mazoori",
    "dihadi", "dihaadi", "dihari", "hafta", "salary", "wage", "wages",
    "pagar", "pagaar", "tankhwah", "tankha", "tankhah", "vetan",
    "मजदूरी", "मज़दूरी", "दिहाड़ी", "दिहाडी", "हफ्ता", "हफ़्ता", "तनख्वाह", "तनखा",
    "सैलरी", "पगार", "वेतन",
    "కూలి", "కూలిడబ్బులు", "జీతం", "వేతనం",
]

# shop_payment: paying back what is owed to a shop ("Balaji ka udhaar chukaya")
SETTLE_WORDS = [
    "chukaya", "chukaye", "chukai", "chuka", "chukta", "chukti", "chukana", "bharpai",
    "clear", "cleared", "settle", "settled", "repaid", "repay",
    "चुकाया", "चुकाए", "चुकाई", "चुका", "चुकता", "भरपाई", "क्लियर",
    "తీర్చాను", "తీర్చా", "తీర్చేశాను", "చెల్లించాను", "చెల్లించా",
]

# A name containing one of these is a shop, not a worker ("Balaji Traders", "Gupta Hardware").
# Not keywords: they stay part of the name.
SHOP_NAME_WORDS = [
    "traders", "trader", "store", "stores", "supply", "supplies", "hardware", "hardwares",
    "enterprises", "enterprise", "agency", "agencies", "depot", "mart", "shop", "dukaan", "dukan",
    "ट्रेडर्स", "स्टोर", "सप्लाई", "हार्डवेयर", "एजेंसी", "दुकान", "डिपो",
    "ట్రేడర్స్", "స్టోర్", "షాప్", "సప్లై", "హార్డ్వేర్",
]

# "Ramesh ne 300 liye": the name before "ne" took the money ...
PARTICLE_NE = ["ne", "ने"]
TOOK_VERBS = ["liye", "liya", "lia", "liyo", "le", "gaya", "gaye", "maange", "maanga", "mange", "manga", "लिए", "लिये", "लिया", "ले", "गया"]
# ... and "sir ne 20000 bheje": the name before "ne" gave money to the site.
GAVE_VERBS = ["diye", "diya", "di", "de", "bheje", "bheja", "bhej", "transfer", "transferred", "transferd",
              "दिए", "दिये", "दिया", "दी", "भेजे", "भेजा"]

# "2 bag cement kam aaya": the delivery was short. Not a purchase, nothing to save.
SHORT_WORDS = ["kam", "kum", "kami", "कम", "कमी", "short", "less", "takkuva", "thakkuva",
               "తక్కువ", "తక్కువగా"]

# cash_in: "received" on its own, or a "got" verb together with a money word
RECEIVED_WORDS = ["received", "receive", "recieved", "jama", "जमा", "అందింది"]
GOT_VERBS = ["mila", "mile", "mili", "milaa", "aaya", "aaye", "aya", "aye", "got",
             "मिला", "मिले", "मिली", "आया", "आए", "आये",
             "వచ్చాయి", "వచ్చింది", "వచ్చాయ్"]
# Unlike "aaya/aaye" these only ever mean money arrived when an amount is said
GOT_MONEY_ONLY_WORDS = ["mila", "mile", "mili", "milaa", "मिला", "मिले", "मिली", "వచ్చాయి", "వచ్చింది"]
MONEY_WORDS = ["cash", "paise", "paisa", "paisaa", "rupaye", "rupees", "nakad", "nagad",
               "payment", "कैश", "पैसे", "पैसा", "नकद", "नगद", "रुपये", "रुपए",
               "రూపాయలు", "డబ్బు", "డబ్బులు", "క్యాష్"]

# material: canonical item -> words
MATERIAL_ITEMS = {
    "cement": ["cement", "siment", "cemant", "sement", "cament", "simant", "cimant", "cemet", "semant", "सीमेंट", "सिमेंट", "సిమెంట్"],
    "sand": ["ret", "reti", "balu", "baalu", "sand", "रेत", "रेती", "बालू", "ఇసుక"],
    "stone chips": ["gitti", "giti", "gitty", "rodi", "bajri", "aggregate",
                    "गिट्टी", "गिट्टि", "रोड़ी", "बजरी", "కంకర"],
    "brick": ["eent", "eet", "brick", "bricks", "ईंट", "ईंटें", "ఇటుక", "ఇటుకలు"],
    "steel rod": ["sariya", "saria", "sarya", "sariye", "steel", "rod", "rods",
                  "सरिया", "సరియా", "ఇనుము"],
    "pipe": ["pipe", "pipes", "पाइप", "పైపు"],
    "paint": ["paint", "पेंट", "పెయింట్"],
    "tiles": ["tile", "tiles", "टाइल", "टाइल्स", "టైల్స్"],
}

# Units: a number right before one of these is a quantity, not the amount
UNITS = {
    "bag": ["bag", "bags", "bori", "bora", "boriyan", "boriya", "basta", "bastha",
            "बोरी", "बोरा", "बोरियां", "बोरियाँ", "बैग", "బస్తా", "బస్తాలు"],
    "trolley": ["trolley", "trolly", "troli", "trali", "trolleys",
                "ट्रॉली", "ट्राली", "ट्रोली", "ట్రాలీ"],
    "tractor": ["tractor", "ट्रैक्टर", "ट्रेक्टर", "ట్రాక్టర్"],
    "truck": ["truck", "trucks", "lorry", "lorries", "ट्रक", "लॉरी", "ట్రక్", "లారీ", "లారీల", "లారీలు"],
    "kg": ["kg", "kilo", "kilos", "kilogram", "किलो", "కిలో", "కిలోలు"],
    "ton": ["ton", "tons", "tonne", "टन", "టన్", "టన్నులు"],
    "quintal": ["quintal", "quintals", "kwintal", "kuintal", "kuntal", "क्विंटल", "कुंतल", "క్వింటాల్"],
    "piece": ["piece", "pieces", "pcs", "nag", "नग"],
    "feet": ["feet", "ft", "फीट", "అడుగులు"],
    "litre": ["litre", "liter", "litres", "ltr", "लीटर", "లీటర్"],
}

# expense: (category, item, words). Order matters: earlier rows win.
TRANSPORT_HIRE_WORDS = ["bhada", "bhaada", "kiraya", "kiraaya",
                        "fare", "hire", "rent", "transport",
                        "भाड़ा", "भाडा", "किराया", "ट्रांसपोर्ट", "బాడుగ", "కిరాయి"]
VEHICLES = {
    "tractor": ["tractor", "tracter", "trector", "tractar", "ट्रैक्टर", "ट्रेक्टर", "ట్రాక్టర్"],
    "auto": ["auto", "ऑटो", "ओटो", "ఆటో"],
    "tempo": ["tempo", "टेम्पो", "टेंपो"],
    "JCB": ["jcb", "जेसीबी"],
    "rickshaw": ["rickshaw", "रिक्शा"],
    "diesel": ["diesel", "डीजल", "డీజిల్"],
    "petrol": ["petrol", "पेट्रोल", "పెట్రోల్"],
}
EXPENSE_ITEMS = [
    ("food", "chai", ["chai", "chay", "chaay", "tea", "चाय", "టీ", "చాయ్", "ఛాయ్"]),
    ("food", "food", ["khana", "khaana", "food", "lunch", "dinner", "bhojan",
                      "खाना", "भोजन", "భోజనం", "అన్నం"]),
    ("food", "nashta", ["nashta", "naashta", "breakfast", "tiffin", "नाश्ता", "టిఫిన్"]),
    ("food", "water", ["pani", "paani", "water", "पानी", "నీళ్లు", "నీరు"]),
    ("tools", "tools", ["tools", "tool", "auzaar", "auzar", "औजार", "పనిముట్లు"]),
    ("tools", "hammer", ["hammer", "hathoda", "hathaura", "हथौड़ा"]),
    ("tools", "shovel", ["phawda", "fawda", "phavda", "shovel", "फावड़ा"]),
    ("tools", "pickaxe", ["kudal", "gainti", "कुदाल", "गैंती"]),
    ("tools", "tasla", ["tasla", "bucket", "balti", "तसला", "बाल्टी", "బకెట్"]),
    ("tools", "rope", ["rassi", "rope", "रस्सी"]),
    ("other", "electricity", ["bijli", "electricity", "बिजली", "కరెంట్"]),
    ("other", None, ["kharcha", "kharch", "expense", "खर्च", "खर्चा", "ఖర్చు"]),
]

# ---------------------------------------------------------------- attendance

TRADES = {
    "mason": ["mason", "masons", "mistri", "mistry", "mistree", "मिस्त्री", "मिस्तरी",
              "राजमिस्त्री", "मेसन", "మేస్త్రి", "మేస్త్రీ", "మేస్త్రీలు"],
    "helper": ["helper", "helpers", "हेल्पर", "హెల్పర్", "హెల్పర్లు"],
    "beldar": ["beldar", "beldaar", "बेलदार"],
    "labour": ["mazdoor", "majdoor", "mazdur", "labour", "labor", "labourer", "labourers",
               "coolie", "kooli", "labours", "labors", "लेबर्स", "मजदूर", "कुली", "కూలీ", "కూలీలు",
               "लेबर", "లేబర్"],
    "carpenter": ["carpenter", "carpenters", "badhai", "barhai", "बढ़ई", "कारपेंटर", "వడ్రంగి"],
    "worker": ["log", "logon", "लोग", "worker", "workers", "people", "మంది",
               "aadmi", "admi", "आदमी", "वर्कर", "वर्कर्स", "వర్కర్", "వర్కర్స్", "వర్కర్లు"],
}
# Speech-to-text mishearings of a trade. Used only right after a number: "2 मौसम" is
# 2 masons, but "aaj mausam kharab hai" is just the weather.
MISHEARD_TRADES = {
    "mason": ["मौसम", "मोसम", "mausam", "mousam", "mosam", "मैसन", "मेशन", "maison"],
}
# "2 mason chale gaye": they left. Not attendance; the app asks how many came.
LEFT_WORDS = ["chale", "chala", "chali", "chalegaye", "चले", "चला", "चली", "left", "went",
              "వెళ్ళిపోయారు", "వెళ్లిపోయారు", "vellipoyaru", "vellaru", "వెళ్ళారు", "వెళ్లారు"]
# "2 mason kam karo", "hazri se 2 helper ghatao": lower a count already marked today.
# SHORT_WORDS ("kam", "less") also say this when a head count is in the sentence.
REDUCE_WORDS = ["ghata", "ghatao", "ghatado", "ghatana", "ghatai", "घटा", "घटाओ", "घटाना", "घटाइए",
                "reduce", "minus", "subtract", "remove", "తగ్గించు", "తగ్గించండి", "tagginchu",
                "tagginchandi", "takkuva", "thakkuva"]
DONT_WORDS = ["mat", "मत", "dont", "వద్దు", "vaddu"]     # "kam mat karo": do not reduce
ATTENDANCE_WORDS = ["aaye", "aae", "aye", "aaya", "aya", "hazir", "haazir", "hajir",
                    "present", "came", "aayi", "aai", "aayee", "ayi",
                    "आए", "आये", "आया", "आई", "आयी", "हाजिर", "हाज़िर",
                    "వచ్చారు", "వచ్చాడు", "వచ్చింది", "హాజరు", "vacharu", "vachcharu", "vachaaru"]

# One named worker, not a trade: "Ramesh aaj aaya", "Lakshmi aaj nahi aayi", "Ramesh aadha din"
HALF_DAY_WORDS = ["aadha", "adha", "aadhe", "adhe", "half", "आधा", "आधे", "అర్ధ", "సగం"]
ABSENT_WORDS = ["absent", "gair", "chutti", "leave", "anupasthit", "अनुपस्थित", "गैर", "छुट्टी", "గైర్హాజరు"]
# "Ramesh ki dihadi 800 hai": his daily rate. Needs a worker's name and no "gave" verb.
COPULA_WORDS = ["hai", "hain", "is", "are", "hota", "hoti", "है", "हैं", "होता", "होती", "ఉంది", "ఉన్నాయి"]
RATE_WORDS = ["rate", "rates", "daily", "rozana", "rojana", "roz", "dihadi", "dihaadi", "dihari",
              "दिहाड़ी", "दिहाडी", "रोज़ाना", "रोजाना", "रोज", "రేటు", "రోజువారీ"]

# ---------------------------------------------------------------- payment

PAYMENT_UPI = ["upi", "gpay", "googlepay", "google", "phonepe", "phonpe", "paytm",
               "online", "यूपीआई", "पेटीएम", "ऑनलाइन", "యూపీఐ", "ఆన్లైన్"]
PAYMENT_CREDIT = ["udhaar", "udhar", "udhaari", "udhari", "baaki", "baki", "credit",
                  "उधार", "उधारी", "बाकी", "క్రెడిట్", "అప్పు", "బాకీ"]

# Paid from the bank, not from the cash box: cheque, NEFT, transfer. Counted like UPI, so cash
# in hand stays right. Not when cash is said too ("bank se 20000 cash nikala").
PAYMENT_BANK = ["bank", "cheque", "cheques", "chek", "neft", "rtgs", "imps", "transfer", "transferred", "atm",
                "बैंक", "चेक", "ट्रांसफर", "एटीएम", "బ్యాంక్", "బ్యాంకు", "చెక్కు", "ట్రాన్స్ఫర్"]
CASH_WORDS = ["cash", "nagad", "naqad", "कैश", "नकद", "నగదు", "క్యాష్", "కాష్"]
WITHDRAW_WORDS = ["nikala", "nikale", "nikaala", "nikaale", "nikali", "withdrew", "withdrawn", "withdraw",
                  "निकाला", "निकाले", "निकाली", "తీశాను", "తీసాను", "తీశా"]

# ---------------------------------------------------------------- did it really happen?
# "nahi diya" (not given) and "dena hai" (still to give) are not ledger entries.

NOT_WORDS = ["nahi", "nahin", "nai", "nhi", "nahee", "not", "never", "didnt", "didn", "hasnt", "hasn", "havent",
             "haven", "wasnt", "wasn", "नहीं", "नही", "నహీ", "లేదు", "ledu", "ivvaledu", "కాదు", "kaadu", "kadu"]
# "diya", "paid", "aaye": something happened. Next to one of NOT_WORDS it did not.
DONE_VERBS = ["diye", "diya", "di", "bheje", "bheja", "kiya", "kiye", "liye", "liya", "li", "mila", "mile", "mili",
              "aaya", "aaye", "aya", "aye", "aae", "aayi", "aayee", "kharida", "kharide", "mangaya", "chukaya",
              "chukaye", "gaya", "gaye", "hua", "gave", "given", "give", "paid", "pay", "received", "receive",
              "bought", "buy", "came", "come", "got", "get",
              "दिए", "दिये", "दिया", "दी", "भेजे", "भेजा", "किया", "किए", "लिए", "लिये", "लिया", "ली", "मिला",
              "मिले", "मिली", "आया", "आए", "आये", "आई", "खरीदा", "चुकाया", "चुकाए", "गया", "हुआ",
              "ఇచ్చాను", "ఇచ్చా", "ఇచ్చాం", "ఇచ్చారు", "వచ్చారు", "వచ్చాడు", "వచ్చింది", "వచ్చాయి", "తీర్చాను",
              "చెల్లించాను", "తెచ్చాం", "తెచ్చాను", "ichanu", "icchanu", "vacharu"]
# "dena hai", "dene padenge": to be given. Only with one of TO_DO_AFTER right after.
TO_GIVE_WORDS = ["dena", "dene", "deni", "chukana", "chukane", "bhejna", "देना", "देने", "देनी", "चुकाना", "चुकाने"]
TO_DO_AFTER = ["hai", "hain", "he", "hoga", "honge", "padega", "padenge", "padegi", "chahiye", "baaki", "baki",
               "है", "हैं", "होगा", "होंगे", "पड़ेगा", "पड़ेंगे", "चाहिए", "बाकी"]
# One word that says it is still to happen
LATER_WORDS = ["denge", "dunga", "doonga", "dungi", "doongi", "dega", "degi", "aayenge", "aaenge", "ayenge", "aayega",
               "chahiye", "देंगे", "दूंगा", "दूंगी", "देगा", "आएंगे", "आयेंगे", "आएगा", "चाहिए",
               "ఇవ్వాలి", "ఇస్తాను", "ఇస్తా", "ఇస్తాం", "చెల్లించాలి", "వస్తారు", "కావాలి",
               "ivvali", "istanu", "istha", "vastaru", "kavali"]
EN_LATER = ["will", "shall", "must", "should", "ll"]      # "will give", "should pay"
EN_LATER_TO = ["have", "has", "need", "needs", "going", "want", "wants"]   # "have to pay"
EN_DO = ["give", "pay", "come", "send", "buy", "get", "be"]

RETURN_WORDS = ["wapas", "vapas", "wapis", "vapis", "waapas", "returned", "refund", "वापस", "वापिस"]
OR_WORDS = ["ya", "or", "या", "లేదా", "leda"]            # "500 ya 600": which one?

# ---------------------------------------------------------------- a price each, not a total
# "10 bag cement 350 per bag" is 3500

EACH_WORDS = ["each", "apiece", "chappuna", "choppuna", "చొప్పున", "చప్పున"]
PER_WORDS = ["per", "prati", "har", "hr", "a", "ek", "प्रति", "हर", "एक", "ఒక్కో", "ఒక్కొక్క", "ప్రతి"]
PER_WORDS_BEFORE = ["per", "prati", "har", "प्रति", "हर", "ఒక్కో", "ఒక్కొక్క", "ప్రతి"]
PRICE_WORDS = ["@", "rate", "bhav", "bhaav", "रेट", "भाव", "రేటు"]

# ---------------------------------------------------------------- questions

# Any of these makes the sentence a question
QUESTION_WORDS = ["kitna", "kitne", "kitni", "kitnaa", "kitana", "how",
                  "कितना", "कितने", "कितनी", "ఎంత", "ఎన్ని", "entha", "enta", "enni"]
# These make it a question only when the sentence has no amount
QUESTION_WORDS_WEAK = ["kya", "batao", "bataiye", "bolo", "what", "tell",
                       "क्या", "बताओ", "बताइए", "ఏమిటి", "చెప్పు",
                       "kaun", "kaunse", "kon", "who", "कौन", "ఎవరు"]

TOPIC_DUE_WORDS = ["baaki", "baki", "udhaar", "udhar", "dena", "due", "owe", "owed", "want", "wants", "payable",
                   "pending", "बाकी", "उधार", "देना", "బాకీ", "ఇవ్వాలి"]
TOPIC_ATTENDANCE_WORDS = ["hazri", "haziri", "haajri", "hajri", "haazri", "attendance",
                          "हाजिरी", "हाज़िरी", "हाजरी", "हाज़री", "हाजिरि", "హాజరు"]
TOPIC_SPEND_WORDS = ["kharcha", "kharch", "kharche", "spent", "spend", "spending",
                     "expense", "expenses", "खर्च", "खर्चा", "खर्चे", "ఖర్చు", "ఖర్చయింది", "ఖర్చైంది", "ఖర్చయ్యింది",
                     "ఖర్చవుతుంది", "ఖర్చయ్యాయి"]
TOPIC_CASH_WORDS = ["cash", "money", "paise", "paisa", "bacha", "bache", "bachi", "balance",
                    "haath", "hand", "galla", "कैश", "पैसे", "पैसा", "बचा", "बचे", "बची",
                    "हाथ", "गल्ला", "నగదు", "డబ్బు", "డబ్బులు", "మిగిలింది", "క్యాష్", "కాష్"]
# In a question, these mean "yesterday" ("kal kitna kharcha hua")
YESTERDAY_WORDS = ["kal", "kel", "yesterday", "कल", "నిన్న", "ninna", "ninnati"]

# Between two entries said in one sentence: "Raju ko 700 aur Suresh ko 300 advance"
# (a comma works too; the parser handles that)
SPLIT_WORDS = ["aur", "और", "and", "tatha", "तथा", "phir", "fir", "फिर", "then", "plus",
               "మరియు", "ఇంకా", "తర్వాత"]

# ---------------------------------------------------------------- commands on the last entry

DELETE_WORDS = ["delete", "del", "remove", "removed", "hatao", "hata", "hatana", "hatado", "hatadi", "hatade",
                "mitao", "mita", "mitado", "mitana",
                "डिलीट", "हटाओ", "हटा", "हटाना", "मिटाओ", "मिटा", "मिटाना",
                "తొలగించు", "తొలగించండి", "డిలీట్", "తీసేయి", "తీసెయ్యి", "తీసివేయి"]
UNDO_WORDS = ["undo", "अनडू", "అన్డు"]
WRONG_WORDS = ["galat", "wrong", "incorrect", "गलत", "తప్పు"]
LAST_WORDS = ["last", "latest", "previous", "prev", "pichhli", "pichli", "pichla", "pichhla", "pichhle",
              "aakhri", "akhri", "aakhiri", "akhiri", "recent",
              "पिछली", "पिछला", "पिछले", "आखिरी", "आख़िरी", "अंतिम", "చివరి", "ఆఖరి", "మునుపటి", "గత"]
ENTRY_WORDS = ["entry", "entri", "entries", "एंट्री", "एन्ट्री", "ఎంట్రీ"]
AMOUNT_WORDS = ["amount", "rakam", "raashi", "rashi", "रकम", "राशि", "अमाउंट", "అమౌంట్", "మొత్తం"]
NO_WORDS_CMD = ["nahi", "nahin", "nai", "no", "nope", "नहीं", "नही", "కాదు", "లేదు"]
# "600 tha", "600 karo", "change it to 600": said about an amount that was wrong
EDIT_CUE_WORDS = ["tha", "thi", "the", "karo", "kar", "kardo", "badlo", "badal", "badlo", "change", "changed",
                  "make", "should", "chahiye", "correct", "set", "actually", "sorry",
                  "था", "थी", "थे", "करो", "कर", "बदलो", "बदल", "चाहिए",
                  "చేయి", "మార్చు", "ఉండాలి", "అని"]

# ---------------------------------------------------------------- more questions
# "is hafte kitna kharcha hua", "12 tarikh ko kitna", "cement pe kitna kharcha hua",
# "Ramesh ka hisaab", "sabse zyada kharcha kis pe hua"

TODAY_WORDS = ["aaj", "aj", "today", "आज", "ఈరోజు", "నేడు", "ivala", "eeroju"]
WEEK_WORDS = ["hafte", "haftey", "week", "weeks", "saptah", "हफ्ते", "हफ़्ते", "सप्ताह", "వారం", "వారంలో"]
DATE_WORDS = ["tarikh", "tareekh", "taareekh", "tarik", "date", "तारीख", "तारीख़", "తేదీ", "తారీఖు"]
MOST_WORDS = ["zyada", "jyada", "zyaada", "jyaada", "most", "biggest", "highest", "largest", "maximum",
              "ज्यादा", "ज़्यादा", "अधिक", "ఎక్కువ", "అత్యధిక"]
HISAAB_WORDS = ["hisaab", "hisab", "khata", "khaata", "account", "statement",
                "हिसाब", "खाता", "ఖాతా", "లెక్క", "లెక్కలు"]
# A kind of money, asked about as a whole: "material kitna aaya"
QUESTION_TYPE_WORDS = {
    "material": ["material", "maal", "samaan", "saman", "सामान", "माल", "मटेरियल", "మెటీరియల్", "సరుకు"],
}

WHO_WORDS = ["kaun", "kaunse", "kon", "who", "कौन", "ఎవరు"]

# ---------------------------------------------------------------- voice navigation
# "ledger kholo", "settings", "summary bhejo", "WhatsApp pe bhejo"

OPEN_WORDS = ["kholo", "khol", "kholiye", "kholna", "dikhao", "dikha", "dikhaiye", "dikhana", "dekho", "dekhna",
              "open", "show", "go", "goto", "jao", "jaao", "chalo", "le",
              "खोलो", "खोल", "खोलिए", "दिखाओ", "दिखा", "दिखाइए", "देखो", "जाओ", "चलो",
              "చూపించు", "చూపించండి", "తెరువు", "తెరవండి", "వెళ్ళు", "చూడు"]
# Screens, by the word that names them. "soft" words also mean other things
# ("Ramesh ka hisaab"), so they only open a screen together with an opening word.
SCREEN_WORDS = {
    "ledger": ["ledger", "लेजर", "లెడ్జర్", "register", "रजिस्टर"],
    "people": ["people", "workers", "worker", "vendors", "vendor", "shops", "logon", "लोगों", "पीपल",
               "పీపుల్", "మనుషులు", "వర్కర్లు"],
    "summary": ["summary", "saaransh", "sarans", "report", "सारांश", "समरी", "రిపోర్ట్", "సారాంశం", "సమ్మరీ"],
    "settings": ["settings", "setting", "सेटिंग", "सेटिंग्स", "సెట్టింగ్స్", "సెట్టింగ్"],
    "home": ["home", "ghar", "होम", "घर", "హోమ్", "మొదటి"],
}
SOFT_SCREEN_WORDS = {
    "ledger": ["hisaab", "hisab", "khata", "khaata", "हिसाब", "खाता", "ఖాతా", "లెక్కలు"],
    "people": ["log", "लोग"],
}
SHARE_WORDS = ["bhejo", "bhej", "bhejna", "send", "share", "sharing", "bhejiye", "भेजो", "भेज", "भेजिए",
               "పంపు", "పంపండి", "షేర్"]
WHATSAPP_WORDS = ["whatsapp", "whatsap", "watsapp", "व्हाट्सएप", "वॉट्सऐप", "व्हाट्सऐप", "వాట్సాప్"]
# Small words that may sit around a screen name without changing what it means
NAV_FILLER_WORDS = ["pe", "par", "per", "mein", "me", "ko", "ka", "ki", "ke", "to", "the", "my", "please",
                    "screen", "page", "ab", "pls", "on", "a", "us", "wapas", "back",
                    "पर", "पे", "में", "को", "का", "की", "के", "स्क्रीन", "पेज", "वापस"]

# ---------------------------------------------------------------- names

PARTICLE_KO = ["ko", "को", "కి", "కు"]          # name before it is the person
PARTICLE_KO_TE_ROMAN = ["ki", "ku"]
PARTICLE_SE = ["se", "से", "నుండి", "నుంచి", "దగ్గర", "nundi", "nunchi", "daggara"]  # vendor / source
PARTICLE_KA = ["ka", "ki", "ke", "का", "की", "के"]  # "Balaji ka kitna baaki"
TELUGU_ATTACHED_SUFFIXES = ["నుండి", "నుంచి", "దగ్గర", "కు", "కి"]
EN_PERSON_BEFORE = ["to", "paid", "gave", "pay"]  # "advance to Ramesh"
EN_VENDOR_BEFORE = ["from"]                     # "cement from Balaji"

# Dropped from names: "Ramesh bhai" -> Ramesh
HONORIFICS = ["bhai", "bhaiya", "bhaiyya", "ji", "jee", "sahab", "saab", "saheb",
              "wale", "wala", "walae", "wali", "वाले", "वाला", "वाली",   # "Sri Sai wale ko 2500 diye"
              "भाई", "भैया", "जी", "साहब", "garu", "gaaru", "గారు", "anna", "అన్న"]

# "mistri ko 900 diye": a trade (not a name) is paid. The app asks who, and advance or wages.
PAYEE_TRADE_WORDS = ["electrician", "plumber", "painter", "driver", "thekedar", "contractor", "welder", "tiler",
                     "इलेक्ट्रीशियन", "प्लंबर", "पेंटर", "ड्राइवर", "ठेकेदार"]

# Never part of a name
STOPWORDS = [
    "aaj", "aj", "kal", "abhi", "total", "kul", "sab", "sabhi", "maine", "mene", "humne",
    "hamne", "hum", "main", "mai", "mera", "meri", "ne", "aur", "and", "the", "a", "an",
    "of", "is", "was", "diya", "diye", "di", "de", "dena", "liya", "liye", "lo", "le",
    "kiya", "kiye", "kar", "karo", "hua", "hue", "hui", "hai", "hain", "tha", "thi",
    "gaya", "gaye", "raha", "rahe", "wala", "wale", "for", "with", "today", "yesterday",
    "ab", "bhi", "to", "toh", "ok", "okay", "please", "save",
    # "cement li Balaji se", "paid Suresh his wages": never part of a name
    "li", "lia", "kharida", "kharide", "kharidi", "khareeda", "khareede", "khareedi",
    "mangaya", "mangaye", "mangwaya", "his", "her", "their", "him",
    "ली", "लिए", "लिये", "खरीदा", "खरीदे", "खरीदी", "मंगाया",
    # fillers people say before the sentence
    "achha", "accha", "acha", "achchha", "suno", "sunno", "sunna", "arre", "arey", "are", "haan", "han",
    "haa", "haanji", "yaar", "dekho", "chalo", "theek", "thik", "matlab", "bas", "hello", "hi", "hey",
    "listen", "so", "well", "um", "uh", "umm", "hmm", "yes", "yeah", "likho", "likh",
    "अच्छा", "सुनो", "अरे", "हाँ", "हां", "यार", "देखो", "चलो", "ठीक", "मतलब",
    "आज", "कल", "अभी", "कुल", "टोटल", "सब", "मैंने", "हमने", "ने", "और", "दिया", "दिए",
    "दी", "दे", "लिया", "किया", "हुआ", "हुए", "है", "हैं", "था", "भी", "तो",
    "ఈరోజు", "నేడు", "మొత్తం", "ఇచ్చాను", "ఇచ్చా", "మరియు", "లో", "నేను", "నాకు", "మేము", "మేం",
]

# Roman words that suggest the sentence is Hindi rather than English
# Common English words: a Roman sentence with these and no Hindi words is English,
# whatever the speech language setting says ("how much cash is left").
ENGLISH_HINT_WORDS = ["how", "much", "many", "what", "is", "are", "was", "the", "did", "does",
                      "we", "our", "you", "left", "today", "yesterday", "given", "gave", "give",
                      "paid", "bought", "spent", "spend", "owe", "came", "for", "to", "from", "of"]
HINDI_ROMAN_HINTS = ["ko", "se", "diya", "diye", "mein", "ka", "ki", "ke", "hai", "aaj",
                     "kitna", "kitne", "mila", "mile", "aur", "hua", "aaye", "rupaye",
                     "udhaar", "baaki", "bhada", "wala", "kharcha", "paise",
                     "nahi", "tha", "thi", "karo", "hatao", "pichhli", "pichli", "galat", "aakhri"]


# ---------------------------------------------------------------- lookups
# Built once from the lists above: normalised word -> value.

# Chrome set to English hears spoken Hindi as English-looking words:
# "Ramesh ko paanch sau diya" -> "Rameshco Pancho Dia". Each such word -> what was said.
ENGLISH_EAR_FIXES = {
    "co": "ko", "coh": "ko", "kho": "ko",
    "dia": "diya", "dea": "diya", "dya": "diya", "deya": "diya", "diyaa": "diya",
    "die": "diye", "dye": "diye", "diey": "diye",
    "pancho": "paanch sau", "panchso": "paanch sau", "punchso": "paanch sau",
    "punch": "paanch", "paunch": "paanch",
    "hazard": "hazaar", "hazards": "hazaar", "hazara": "hazaar", "hazare": "hazaar",
    "rupiya": "rupaye", "rupya": "rupaye", "rupaiya": "rupaye", "rupay": "rupaye",
    "udaar": "udhaar", "odhar": "udhaar",
}
# "so" after a number is "sau" (hundred): "do so" = 200. Elsewhere it stays a filler.
HUNDRED_AFTER_NUMBER = ["so", "sow", "saw", "sou", "sao"]
# Words ending in "ko" that are not a name glued to "ko" ("Rameshko" -> "Ramesh ko")
KO_PRONOUNS = ["unko", "inko", "usko", "isko", "sabko", "mujhko", "humko", "hamko", "tumko",
               "kisko", "kinko", "jisko", "jinko", "aapko", "apko", "unhko", "tobacco", "disco"]


def _rev(groups) -> dict:
    out = {}
    for value, words in groups.items():
        for w in words:
            out.setdefault(norm(w), value)
    return out


def _set(*lists) -> frozenset:
    return frozenset(norm(w) for words in lists for w in words)


NUM_SMALL = _rev(HINDI_NUMBERS) | _rev(ENGLISH_NUMBERS) | _rev(TELUGU_NUMBERS)
NUM_SMALL_TE_ROMAN = _rev(TELUGU_ROMAN_NUMBERS)
NUM_HUNDRED = _set(HUNDRED_WORDS)
NUM_HUNDRED_TE_ROMAN = _set(TELUGU_ROMAN_HUNDRED)
NUM_BIG = _rev(BIG_MULTIPLIERS)
NUM_BIG_TE_ROMAN = _rev(TELUGU_ROMAN_BIG)
NUM_K = _set(K_SUFFIX)
NUM_MOD = _rev(FRACTION_MODIFIERS)
NUM_AMBIGUOUS = _set(AMBIGUOUS_NUMBER_WORDS)

MARK_AFTER = _set(AMOUNT_MARKERS_AFTER)
MARK_BEFORE = _set(AMOUNT_MARKERS_BEFORE)
NOT_AMOUNT = _set(NOT_AMOUNT_AFTER)

ADVANCE = _set(ADVANCE_WORDS)
WAGE = _set(WAGE_WORDS)
SETTLE = _set(SETTLE_WORDS)
SHOP_NAME = _set(SHOP_NAME_WORDS)
NE = _set(PARTICLE_NE)
TOOK = _set(TOOK_VERBS)
GAVE = _set(GAVE_VERBS)
RECEIVED = _set(RECEIVED_WORDS)
GOT = _set(GOT_VERBS)
GOT_MONEY_ONLY = _set(GOT_MONEY_ONLY_WORDS)
MONEY = _set(MONEY_WORDS)
ITEM_OF = _rev(MATERIAL_ITEMS)
UNIT_OF = _rev(UNITS)
HIRE = _set(TRANSPORT_HIRE_WORDS)
VEHICLE_OF = _rev(VEHICLES)
EXPENSE_OF = {}
for _cat, _item, _words in EXPENSE_ITEMS:
    for _w in _words:
        EXPENSE_OF.setdefault(norm(_w), (_cat, _item))
TRADE_OF = _rev(TRADES)
MISHEARD_TRADE_OF = _rev(MISHEARD_TRADES)
LEFT = _set(LEFT_WORDS)
SHORT = _set(SHORT_WORDS)
REDUCE = _set(REDUCE_WORDS)
DONT = _set(DONT_WORDS)
ATTENDANCE = _set(ATTENDANCE_WORDS)
UPI = _set(PAYMENT_UPI)
CREDIT = _set(PAYMENT_CREDIT)
BANK = _set(PAYMENT_BANK)
CASH_SAID = _set(CASH_WORDS)
WITHDRAW = _set(WITHDRAW_WORDS)
NOT = _set(NOT_WORDS)
NOT_THIS = _set(["కాదు", "kaadu", "kadu"])
NOT_FIRST = _set(["nahi", "nahin", "nai", "nhi", "नहीं", "नही", "కాదు"])   # "nahi nahi, ..." opens a correction
DONE = _set(DONE_VERBS)
TO_GIVE = _set(TO_GIVE_WORDS)
TO_DO = _set(TO_DO_AFTER)
LATER = _set(LATER_WORDS)
EN_LATER_WORD = _set(EN_LATER)
EN_LATER_TO_WORD = _set(EN_LATER_TO)
EN_DO_WORD = _set(EN_DO)
RETURNED = _set(RETURN_WORDS)
OR = _set(OR_WORDS)
EACH = _set(EACH_WORDS)
PER = _set(PER_WORDS)
PER_BEFORE = _set(PER_WORDS_BEFORE)
PRICE = _set(PRICE_WORDS)
TE_TENS = frozenset(norm(w) for n in range(20, 100, 10) for g in (TELUGU_NUMBERS, TELUGU_ROMAN_NUMBERS) for w in g.get(n, []))
TE_UNITS = frozenset(norm(w) for n in range(1, 10) for g in (TELUGU_NUMBERS, TELUGU_ROMAN_NUMBERS) for w in g.get(n, []))

QUESTION = _set(QUESTION_WORDS)
QUESTION_WEAK = _set(QUESTION_WORDS_WEAK)
TOPIC_DUE = _set(TOPIC_DUE_WORDS)
HAZRI = _set(TOPIC_ATTENDANCE_WORDS)
# "how many attended": the topic only. "5 labours attended" is still an entry.
TOPIC_ATTENDANCE = _set(TOPIC_ATTENDANCE_WORDS, ["attended", "attend"], ATTENDANCE_WORDS) | frozenset(TRADE_OF)
TOPIC_SPEND = _set(TOPIC_SPEND_WORDS)
TOPIC_CASH = _set(TOPIC_CASH_WORDS)
YESTERDAY = _set(YESTERDAY_WORDS)

KO = _set(PARTICLE_KO)
PEOPLE_NUM = {norm(k): v for k, v in PEOPLE_NUMBERS.items()}
EAR_FIX = {norm(k): v for k, v in ENGLISH_EAR_FIXES.items()}
HUNDRED_AFTER_NUM = _set(HUNDRED_AFTER_NUMBER)
KO_PRONOUN = _set(KO_PRONOUNS)
KO_TE_ROMAN = _set(PARTICLE_KO_TE_ROMAN)
SE = _set(PARTICLE_SE)
KA = _set(PARTICLE_KA)
TE_SUFFIXES = [norm(s) for s in TELUGU_ATTACHED_SUFFIXES]
EN_PERSON = _set(EN_PERSON_BEFORE)
EN_VENDOR = _set(EN_VENDOR_BEFORE)
HONORIFIC = _set(HONORIFICS)
SPLIT = _set(SPLIT_WORDS)
WHO = _set(WHO_WORDS)
PAYEE_TRADE = _set(PAYEE_TRADE_WORDS)
HALF_DAY = _set(HALF_DAY_WORDS)
ABSENT = _set(ABSENT_WORDS)
RATE = _set(RATE_WORDS)
COPULA = _set(COPULA_WORDS)
WEEK = _set(WEEK_WORDS)
TODAY = _set(TODAY_WORDS)
DATE_WORD = _set(DATE_WORDS)
MOST = _set(MOST_WORDS)
HISAAB = _set(HISAAB_WORDS)
QUESTION_TYPE_OF = _rev(QUESTION_TYPE_WORDS)
OPEN = _set(OPEN_WORDS)
SCREEN_OF = _rev(SCREEN_WORDS)
SOFT_SCREEN_OF = _rev(SOFT_SCREEN_WORDS)
SHARE = _set(SHARE_WORDS)
WHATSAPP = _set(WHATSAPP_WORDS)
NAV_FILLER = _set(NAV_FILLER_WORDS)
DELETE = _set(DELETE_WORDS)
UNDO = _set(UNDO_WORDS)
WRONG = _set(WRONG_WORDS)
LAST = _set(LAST_WORDS)
ENTRY_WORD = _set(ENTRY_WORDS)
AMOUNT_WORD = _set(AMOUNT_WORDS)
NO_CMD = _set(NO_WORDS_CMD)
EDIT_CUE = _set(EDIT_CUE_WORDS)
STOP = _set(STOPWORDS)
HINDI_HINTS = _set(HINDI_ROMAN_HINTS)
ENGLISH_HINTS = _set(ENGLISH_HINT_WORDS)

# Item and expense words that may appear inside a shop name ("Sri Sai Sand Supply")
NAME_SAFE_KEYWORDS = frozenset(ITEM_OF) | frozenset(EXPENSE_OF) | frozenset(VEHICLE_OF)

# Everything that can never be (the edge of) a name
ALL_KEYWORDS = (
    frozenset(NUM_SMALL) | frozenset(NUM_SMALL_TE_ROMAN) | NUM_HUNDRED | NUM_HUNDRED_TE_ROMAN
    | frozenset(NUM_BIG) | frozenset(NUM_BIG_TE_ROMAN) | frozenset(NUM_MOD) | frozenset(PEOPLE_NUM)
    | MARK_AFTER | MARK_BEFORE | NOT_AMOUNT | ADVANCE | WAGE | SETTLE | RECEIVED | GOT | MONEY
    | frozenset(ITEM_OF) | frozenset(UNIT_OF) | HIRE | frozenset(VEHICLE_OF)
    | frozenset(EXPENSE_OF) | frozenset(TRADE_OF) | ATTENDANCE | UPI | CREDIT
    | SHORT | LEFT | REDUCE | frozenset(MISHEARD_TRADE_OF)
    | QUESTION | QUESTION_WEAK | TOPIC_DUE | TOPIC_ATTENDANCE | TOPIC_SPEND | TOPIC_CASH
    | BANK | WITHDRAW | OR | NOT | TO_GIVE | LATER | RETURNED | EACH | PRICE | PER_BEFORE
    | KO | SE | KA | EN_PERSON | EN_VENDOR | STOP
    | DELETE | UNDO | WRONG | LAST | ENTRY_WORD | AMOUNT_WORD | NO_CMD
    | frozenset(SCREEN_OF) | frozenset(SOFT_SCREEN_OF) | SHARE | WHATSAPP
    | PAYEE_TRADE | WEEK | DATE_WORD | MOST | HISAAB | frozenset(QUESTION_TYPE_OF) | HALF_DAY | ABSENT | RATE
)
