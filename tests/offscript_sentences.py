"""Off-script sentence bank: things a munshi or a mentor might really say.

Each row is (category, sentence, expected). "expected" lists only what must be
right; anything it does not mention is not checked:

    {"kind": "entries", "entries": [{"type": "advance", "amount": 500, "person": "Ramesh"}]}
    {"kind": "question", "question": {"topic": "spend_today"}}
    {"kind": "unclear"}

Entry "missing" is compared as a set. A "lang" in the row is the speech
language setting of the phone (the parser may still decide differently).

Run the score with:  python tests/score_offscript.py
"""

# Saved people, the same as the demo data
WORKERS = [
    {"id": 1, "name": "Ramesh", "aliases": "[]"},
    {"id": 2, "name": "Suresh", "aliases": "[]"},
    {"id": 3, "name": "Lakshmi", "aliases": "[]"},
]
VENDORS = [
    {"id": 1, "name": "Balaji Traders", "aliases": '["Balaji"]'},
    {"id": 2, "name": "Sri Sai Sand Supply", "aliases": '["Sri Sai", "Sai Sand"]'},
]

SENTENCES = []


def add(group, text, kind="entries", lang=None, entries=None, question=None, **extra):
    expected = {"kind": kind}
    if entries is not None:
        expected["entries"] = entries
    if question is not None:
        expected["question"] = question
    expected.update(extra)
    SENTENCES.append((group, text, lang, expected))


def entry(type, amount=None, **fields):
    return {"type": type, "amount": amount, **fields}


def one(group, text, type, amount=None, lang=None, **fields):
    add(group, text, lang=lang, entries=[entry(type, amount, **fields)])


def ask(group, text, topic, lang=None, **fields):
    add(group, text, kind="question", lang=lang, question={"topic": topic, **fields})


# ---------------------------------------------------------------- Roman Hindi
C = "roman_hindi"
one(C, "Ramesh ko 500 advance diya", "advance", 500, person="Ramesh")
one(C, "Suresh ko 1000 advance de diya", "advance", 1000, person="Suresh")
one(C, "Raju ko 300 mazdoori di", "wage", 300, person="Raju")
one(C, "Mohan ko 200 rupaye advance diye", "advance", 200, person="Mohan")
one(C, "Lakshmi ko 700 mazdoori de di", "wage", 700, person="Lakshmi")
one(C, "5 bag cement Balaji Traders se 2000 mein liya", "material", 2000,
    item="cement", quantity=5, unit="bag", vendor="Balaji Traders")
one(C, "do trolley ret 5000 mein", "material", 5000, item="sand", quantity=2,
    unit="trolley", missing=["vendor"])
one(C, "tractor ka bhada 1500", "expense", 1500, category="transport")
one(C, "chai 80 rupaye", "expense", 80, category="food")
one(C, "sir se 10000 cash mila", "cash_in", 10000)
one(C, "khana 450", "expense", 450, category="food")
one(C, "Balaji ko 5000 diye", "shop_payment", 5000, vendor="Balaji Traders")
one(C, "Balaji ka udhaar 3000 chukaya", "shop_payment", 3000, vendor="Balaji Traders")
one(C, "10 bori cement 4000 udhaar", "material", 4000, item="cement", quantity=10,
    payment="credit", missing=["vendor"])
one(C, "gitti 3 trolley 6000", "material", 6000, item="stone chips", quantity=3, unit="trolley")
one(C, "auto ka kiraya 150", "expense", 150, category="transport")
one(C, "diesel 2000", "expense", 2000, category="transport", item="diesel")
one(C, "sariya 50 kg 3500 mein", "material", 3500, item="steel rod", quantity=50, unit="kg")
one(C, "paani ke 200 rupaye", "expense", 200)
one(C, "bijli ka bill 1200", "expense", 1200)

# ---------------------------------------------------------------- Devanagari
C = "devanagari"
one(C, "सुरेश को 700 एडवांस दिया", "advance", 700, person="Suresh")
one(C, "लक्ष्मी को 400 मजदूरी दी", "wage", 400, person="Lakshmi")
one(C, "बालाजी ट्रेडर्स से 5 बोरी सीमेंट 2000 में", "material", 2000,
    item="cement", quantity=5, unit="bag")
one(C, "ट्रैक्टर का भाड़ा 1200", "expense", 1200, category="transport")
one(C, "चाय 60 रुपये", "expense", 60, category="food")
one(C, "साहब से 5000 कैश मिला", "cash_in", 5000)
one(C, "रेत एक ट्रॉली 2500 उधार", "material", 2500, item="sand", payment="credit")
ask(C, "आज कितना खर्चा हुआ", "spend_today")
ask(C, "रमेश को कितना एडवांस दिया", "worker_advance", name="Ramesh")
add(C, "आज 4 मिस्त्री और 6 हेल्पर आए",
    entries=[entry("attendance", attendance=[{"trade": "mason", "count": 4},
                                              {"trade": "helper", "count": 6}])])
one(C, "ईंट 1000 नग 8000 में", "material", 8000, item="brick", quantity=1000, unit="piece")
one(C, "रमेश को ढाई हजार एडवांस", "advance", 2500, person="Ramesh")

# ---------------------------------------------------------------- Hinglish
C = "hinglish"
one(C, "Ramesh ko advance 500 de diya", "advance", 500, person="Ramesh")
ask(C, "aaj ka kharcha kitna hua", "spend_today")
ask(C, "cash kitna bacha hai", "cash_in_hand")
one(C, "Suresh ko 500 UPI se advance", "advance", 500, person="Suresh", payment="upi")
one(C, "gpay se Ramesh ko 1000 advance", "advance", 1000, person="Ramesh", payment="upi")
one(C, "cement 20 bag 8000 Balaji Traders se udhaar", "material", 8000, item="cement",
    quantity=20, payment="credit", vendor="Balaji Traders")
one(C, "Ramesh ne 300 liye", "advance", 300, person="Ramesh")
one(C, "mistri ko 800 mazdoori", "wage", 800, missing=["person"])
one(C, "bhai Raju ko 250 advance", "advance", 250, person="Raju")
one(C, "JCB ka 3000 hire", "expense", 3000, category="transport")
one(C, "paise mile 15000", "cash_in", 15000)

# ---------------------------------------------------------------- English
C = "english"
one(C, "Gave Ramesh 500 as advance", "advance", 500, person="Ramesh")
one(C, "advance to Suresh 800", "advance", 800, person="Suresh")
one(C, "paid Lakshmi 600 wages", "wage", 600, person="Lakshmi")
one(C, "bought 10 bags of cement from Balaji Traders for 4000", "material", 4000,
    item="cement", quantity=10, unit="bag", vendor="Balaji Traders")
one(C, "received 20000 cash from owner", "cash_in", 20000)
one(C, "tea 50 rupees", "expense", 50, category="food")
ask(C, "how much did we spend today", "spend_today")
ask(C, "how much cash do we have", "cash_in_hand")
ask(C, "how much advance has Ramesh taken", "worker_advance", name="Ramesh")
ask(C, "how much do we owe Balaji", "vendor_due", name="Balaji Traders")
one(C, "tractor hire 1800", "expense", 1800, category="transport")
add(C, "5 masons and 7 helpers came today",
    entries=[entry("attendance", attendance=[{"trade": "mason", "count": 5},
                                              {"trade": "helper", "count": 7}])])
one(C, "paid 3000 to Balaji Traders", "shop_payment", 3000, vendor="Balaji Traders")
one(C, "lunch for workers 600", "expense", 600, category="food")
one(C, "sand 2 trolley 5000 from Sri Sai Sand Supply", "material", 5000, item="sand",
    quantity=2, unit="trolley", vendor="Sri Sai Sand Supply")
one(C, "diesel 1500 cash", "expense", 1500, category="transport")

# ---------------------------------------------------------------- Telugu
C = "telugu"
one(C, "రమేష్ కు 500 అడ్వాన్స్ ఇచ్చాను", "advance", 500, person="Ramesh")
one(C, "సురేష్ కి 300 కూలి ఇచ్చాను", "wage", 300, person="Suresh")
one(C, "సిమెంట్ 5 బస్తాలు 2000", "material", 2000, item="cement", quantity=5, unit="bag")
one(C, "టీ 40 రూపాయలు", "expense", 40, category="food")
one(C, "ట్రాక్టర్ బాడుగ 1000", "expense", 1000, category="transport")
ask(C, "ఈరోజు ఎంత ఖర్చు అయింది", "spend_today")
ask(C, "క్యాష్ ఎంత ఉంది", "cash_in_hand")
add(C, "ఈరోజు 5 మేస్త్రి 6 హెల్పర్ వచ్చారు",
    entries=[entry("attendance", attendance=[{"trade": "mason", "count": 5},
                                              {"trade": "helper", "count": 6}])])
one(C, "యజమాని నుండి 10000 క్యాష్ వచ్చింది", "cash_in", 10000)
ask(C, "రమేష్ కి ఎంత అడ్వాన్స్ ఇచ్చాం", "worker_advance", name="Ramesh")
one(C, "ఇసుక ఒక ట్రాలీ 2500 అప్పు", "material", 2500, item="sand", payment="credit")
one(C, "Ramesh ki 500 advance ichanu", "advance", 500, lang="te-IN", person="Ramesh")

# ---------------------------------------------------------------- word order
C = "word_order"
one(C, "500 advance Ramesh ko", "advance", 500, person="Ramesh")
one(C, "advance 500 Suresh ko diya", "advance", 500, person="Suresh")
one(C, "2000 mein 5 bag cement Balaji Traders se", "material", 2000, item="cement",
    quantity=5, vendor="Balaji Traders")
one(C, "1200 ka cement 3 bag", "material", 1200, item="cement", quantity=3)
one(C, "800 tractor ka bhada", "expense", 800, category="transport")
one(C, "120 chai", "expense", 120, category="food")
one(C, "diya Ramesh ko 500 advance", "advance", 500, person="Ramesh")
one(C, "udhaar 4000 cement 8 bag", "material", 4000, item="cement", quantity=8, payment="credit")
ask(C, "kitna kharcha hua aaj", "spend_today")
one(C, "5000 mila sir se", "cash_in", 5000)

# ---------------------------------------------------------------- number words
C = "number_words"
one(C, "Ramesh ko paanch sau advance", "advance", 500, person="Ramesh")
one(C, "Suresh ko do hazaar advance", "advance", 2000, person="Suresh")
one(C, "saade teen hazaar ka cement", "material", 3500, item="cement")
one(C, "dedh hazaar tractor bhada", "expense", 1500, category="transport")
one(C, "Raju ko sava sau mazdoori", "wage", 125, person="Raju")
one(C, "pachaas hazaar cash mila", "cash_in", 50000)
one(C, "ek lakh rupaye mile", "cash_in", 100000)
one(C, "Ramesh ko 5k advance", "advance", 5000, person="Ramesh")
one(C, "Ramesh ko 1,500 advance", "advance", 1500, person="Ramesh")
one(C, "Ramesh ko ₹750 advance", "advance", 750, person="Ramesh")
one(C, "do sau chai", "expense", 200, category="food")
one(C, "Mohan ko teen sau pachaas mazdoori", "wage", 350, person="Mohan")
one(C, "fifteen hundred tractor hire", "expense", 1500, category="transport")
one(C, "advance to Suresh two thousand", "advance", 2000, person="Suresh")
one(C, "Ramesh ko ek hazaar paanch sau advance", "advance", 1500, person="Ramesh")

# ---------------------------------------------------------------- speech-engine typos
C = "typos"
one(C, "Ramesh ko 500 advans diya", "advance", 500, person="Ramesh", missing=[])
one(C, "Suresh ko 300 rupay advance diya", "advance", 300, person="Suresh")
one(C, "Ramesh ko 500 rupaiye mazduri di", "wage", 500, person="Ramesh")
one(C, "cemant 5 bag 2000 Balaji Traders se", "material", 2000, item="cement", quantity=5)
one(C, "tracter ka bhada 900", "expense", 900, category="transport")
one(C, "Raju ko 400 advanc", "advance", 400, person="Raju", missing=[])
one(C, "ramesh ko 500 advance diya", "advance", 500, person="Ramesh")
one(C, "RAMESH KO 500 ADVANCE", "advance", 500, person="Ramesh")
one(C, "chaay 30", "expense", 30, category="food")
one(C, "Ramesh ko 500 edvance", "advance", 500, person="Ramesh", missing=[])
one(C, "sement 3 bori 1200 mein Balaji Traders se", "material", 1200, item="cement", quantity=3)

# ---------------------------------------------------------------- honorifics and fillers
C = "fillers"
one(C, "haan toh Ramesh ko 500 advance diya", "advance", 500, person="Ramesh")
one(C, "achha Ramesh bhai ko 500 advance", "advance", 500, person="Ramesh")
one(C, "Ramesh ji ko 700 advance diya", "advance", 700, person="Ramesh")
one(C, "suno bhai, Suresh ko 300 advance diya", "advance", 300, person="Suresh")
one(C, "arre Raju ko 200 mazdoori de di", "wage", 200, person="Raju")
one(C, "Ramesh sahab ko 1000 advance", "advance", 1000, person="Ramesh")
one(C, "ek kaam karo, chai 100 likho", "expense", 100, category="food")
one(C, "please Ramesh ko 500 advance de do", "advance", 500, person="Ramesh")
one(C, "haan haan 500 Ramesh ko advance", "advance", 500, person="Ramesh")
add(C, "toh bhai aaj 5 mistri aaye",
    entries=[entry("attendance", attendance=[{"trade": "mason", "count": 5}])])
one(C, "Suresh bhaiya ko 400 advance", "advance", 400, person="Suresh")
one(C, "ok so advance to Ramesh 500", "advance", 500, person="Ramesh")
one(C, "ji Ramesh ko 500 advance diya hai", "advance", 500, person="Ramesh")
one(C, "maine Ramesh ko 500 advance diya", "advance", 500, person="Ramesh")
one(C, "abhi abhi chai 60 rupaye ki li", "expense", 60, category="food")

# ---------------------------------------------------------------- questions
C = "questions"
ask(C, "aaj kitna kharcha hua", "spend_today")
ask(C, "kal kitna kharcha hua", "spend_today", day="yesterday")
ask(C, "cash kitna hai", "cash_in_hand")
ask(C, "haath mein kitna paisa hai", "cash_in_hand")
ask(C, "Suresh ko kitna advance diya", "worker_advance", name="Suresh")
ask(C, "Balaji ka kitna baaki hai", "vendor_due", name="Balaji Traders")
ask(C, "aaj kitne log aaye", "attendance_today")
ask(C, "aaj kitne mistri aaye hain", "attendance_today")
ask(C, "total kitna udhaar hai", "vendor_due")
ask(C, "kitna paisa bacha", "cash_in_hand")
ask(C, "how many workers came today", "attendance_today")
ask(C, "what is the cash balance", "cash_in_hand")
ask(C, "Sri Sai ko kitna dena hai", "vendor_due", name="Sri Sai Sand Supply")
ask(C, "Lakshmi ka kitna advance hua", "worker_advance", name="Lakshmi")
ask(C, "aaj ka kharcha batao", "spend_today")
ask(C, "aaj kitna kharch hua hai?", "spend_today")

# ---------------------------------------------------------------- attendance
C = "attendance"
add(C, "aaj 10 mazdoor aaye", entries=[entry("attendance", attendance=[{"trade": "labour", "count": 10}])])
add(C, "5 mason 3 helper aaye",
    entries=[entry("attendance", attendance=[{"trade": "mason", "count": 5},
                                              {"trade": "helper", "count": 3}])])
add(C, "aaj 8 log aaye", entries=[entry("attendance", attendance=[{"trade": "worker", "count": 8}])])
add(C, "2 beldar aur 4 mistri hazir",
    entries=[entry("attendance", attendance=[{"trade": "beldar", "count": 2},
                                              {"trade": "mason", "count": 4}])])
add(C, "today 6 helpers came", entries=[entry("attendance", attendance=[{"trade": "helper", "count": 6}])])
add(C, "आज 12 मजदूर आए", entries=[entry("attendance", attendance=[{"trade": "labour", "count": 12}])])
add(C, "3 carpenter aaye aaj", entries=[entry("attendance", attendance=[{"trade": "carpenter", "count": 3}])])
add(C, "aaj do mistri aaye", entries=[entry("attendance", attendance=[{"trade": "mason", "count": 2}])])

# ---------------------------------------------------------------- items and gaps
C = "items_and_gaps"
one(C, "hathoda 250 ka", "expense", 250, category="tools")
one(C, "nashta 300", "expense", 300, category="food")
one(C, "rassi 100 rupaye", "expense", 100, category="tools")
one(C, "tasla 3 piece 450", "expense", 450, category="tools")
one(C, "pipe 10 piece 1500 mein Balaji Traders se", "material", 1500, item="pipe",
    quantity=10, vendor="Balaji Traders")
one(C, "paint 2000 ka", "material", 2000, item="paint")
one(C, "tiles 50 piece 7000", "material", 7000, item="tiles", quantity=50)
one(C, "Ramesh ko 500 diya", "advance", 500, person="Ramesh", missing=["type"])
one(C, "Ramesh ko advance diya", "advance", None, person="Ramesh", missing=["amount"])
one(C, "Balaji Traders se 20 bag cement", "material", None, item="cement", quantity=20,
    vendor="Balaji Traders", missing=["amount"])
one(C, "Mohan ko mazdoori di", "wage", None, person="Mohan", missing=["amount"])
one(C, "tractor bhada", "expense", None, category="transport", missing=["amount"])
one(C, "Suresh ko ₹2,500 advance", "advance", 2500, person="Suresh")
one(C, "Ramesh ko 500 mazdoori UPI se", "wage", 500, person="Ramesh", payment="upi")
one(C, "Lakshmi ko 1500 advance cash mein", "advance", 1500, person="Lakshmi", payment="cash")
one(C, "Raju ko Rs 450 advance", "advance", 450, person="Raju")
one(C, "Suresh ko 450rs advance", "advance", 450, person="Suresh")
one(C, "sir ne 25000 bheje", "cash_in", 25000)
one(C, "owner ne 5000 diye", "cash_in", 5000)
one(C, "Ramesh ne 500 advance liya", "advance", 500, person="Ramesh")

# ---------------------------------------------------------------- harder, messier sentences
C = "messy"
one(C, "Ramesh ko kal 500 advance diya tha", "advance", 500, person="Ramesh")
one(C, "500 rupaye Ramesh ko de diye advance mein", "advance", 500, person="Ramesh")
one(C, "cement ki 10 bori Balaji se aayi 3800 ki", "material", 3800, item="cement", quantity=10,
    vendor="Balaji Traders")
one(C, "sand ka ek trolley 2200 Sri Sai se", "material", 2200, item="sand", quantity=1,
    vendor="Sri Sai Sand Supply")
one(C, "tractor ka diesel 1200 mein bhara", "expense", 1200, category="transport")
add(C, "mazdoor 20 aaye aaj", entries=[entry("attendance", attendance=[{"trade": "labour", "count": 20}])])
one(C, "Ramesh ko 5 hazaar advance diya", "advance", 5000, person="Ramesh")
one(C, "Lakshmi ko saat sau mazdoori", "wage", 700, person="Lakshmi")
one(C, "Balaji Traders ko 10000 UPI kiya", "shop_payment", 10000, vendor="Balaji Traders", payment="upi")
one(C, "Balaji ko paanch hazaar chukaye", "shop_payment", 5000, vendor="Balaji Traders")
one(C, "cash mila sir se 30000", "cash_in", 30000)
one(C, "twenty thousand rupees received", "cash_in", 20000)
one(C, "bought cement 5 bags 2000", "material", 2000, item="cement", quantity=5, unit="bag")
one(C, "Ramesh ko pachaas rupaye advance", "advance", 50, person="Ramesh")
one(C, "सुरेश को पांच सौ मजदूरी", "wage", 500, person="Suresh")
one(C, "लक्ष्मी को एक हजार एडवांस दिया", "advance", 1000, person="Lakshmi")
one(C, "सीमेंट 10 बोरी 4000 बालाजी से", "material", 4000, item="cement", quantity=10)
one(C, "डीजल 1500", "expense", 1500, category="transport")
ask(C, "आज का खर्चा बताओ", "spend_today")
ask(C, "कैश कितना बचा है", "cash_in_hand")
ask(C, "बालाजी का कितना बाकी है", "vendor_due", name="Balaji Traders")
one(C, "రమేష్ కు వెయ్యి అడ్వాన్స్", "advance", 1000, person="Ramesh")
one(C, "ఆటో కిరాయి 200", "expense", 200, category="transport")
one(C, "advance Ramesh 500", "advance", 500, person="Ramesh")
one(C, "Rmesh ko 500 advance", "advance", 500, person="Ramesh")
one(C, "chai pani 200", "expense", 200, category="food")
one(C, "Suresh ko 600 advance UPI se diya", "advance", 600, person="Suresh", payment="upi")

# ---------------------------------------------------------------- not entries at all
C = "not_entries"
for _text in [
    "hello", "namaste", "kya haal hai", "Raju aaj nahi aaya", "good morning",
    "mausam bahut accha hai", "thank you", "testing testing one two", "Ramesh kahan hai",
    "bulao Ramesh ko", "aaj dhoop bahut hai", "kuch nahi", "okay bye",
    "क्या हाल है", "नमस्ते", "राजू आज नहीं आया", "హలో", "ఎలా ఉన్నారు", "ఇవాళ వర్షం వచ్చింది",
    "what is your name", "can you hear me",
]:
    add(C, _text, kind="unclear")

# ---------------------------------------------------------------- two entries in one sentence
C = "two_entries"
add(C, "Raju ko 700 aur Suresh ko 300 advance",
    entries=[entry("advance", 700, person="Raju", missing=[]), entry("advance", 300, person="Suresh", missing=[])])
add(C, "chai 120 aur tractor ka bhada 800",
    entries=[entry("expense", 120, category="food"), entry("expense", 800, category="transport")])
add(C, "Ramesh ko 500 advance, Suresh ko 300 mazdoori",
    entries=[entry("advance", 500, person="Ramesh"), entry("wage", 300, person="Suresh")])
add(C, "Ramesh ko 500 aur Suresh ko 400 mazdoori diya",
    entries=[entry("wage", 500, person="Ramesh"), entry("wage", 400, person="Suresh")])
add(C, "रमेश को 500 और सुरेश को 300 एडवांस",
    entries=[entry("advance", 500, person="Ramesh"), entry("advance", 300, person="Suresh")])
add(C, "chai 60 aur khana 200 aur auto 100",
    entries=[entry("expense", 60), entry("expense", 200), entry("expense", 100, category="transport")])
add(C, "gave Ramesh 500 and Lakshmi 300 as advance",
    entries=[entry("advance", 500, person="Ramesh"), entry("advance", 300, person="Lakshmi")])
add(C, "Ramesh ko 500 advance diya aur chai 50",
    entries=[entry("advance", 500, person="Ramesh"), entry("expense", 50, category="food")])
add(C, "aaj 5 mason aaye aur Ramesh ko 500 advance",
    entries=[entry("attendance", attendance=[{"trade": "mason", "count": 5}]),
             entry("advance", 500, person="Ramesh")])
add(C, "sir se 10000 cash mila aur diesel 1500",
    entries=[entry("cash_in", 10000), entry("expense", 1500, category="transport")])
# one entry, not two: the "aur" or comma does not separate amounts
one(C, "aaj 5 mason aur 8 helper aaye", "attendance", None)
one(C, "Ramesh ko 1,200 advance", "advance", 1200, person="Ramesh")
one(C, "5 bag cement aur 3 bag ret 4000 Balaji Traders se", "material", 4000)
one(C, "Ramesh ko advance 500, haan advance", "advance", 500, person="Ramesh")

# ---------------------------------------------------------------- commands on the last entry
C = "last_entry_commands"
for _text in [
    "last entry delete karo", "pichhli entry hatao", "galat entry", "undo", "delete last",
    "delete the last entry", "remove last entry", "last wali entry hata do", "aakhri entry mita do",
    "पिछली एंट्री हटाओ", "आखिरी एंट्री डिलीट करो", "wrong entry", "undo karo",
    "చివరి ఎంట్రీ తొలగించు", "last entry hatao",
]:
    add(C, _text, kind="command", command={"action": "delete_last"})
for _text, _amount in [
    ("nahi 600 tha", 600), ("amount 600 karo", 600), ("last entry 600 karo", 600),
    ("nahi nahi 1500 tha", 1500), ("no it was 600", 600), ("change it to 750", 750),
    ("make it 800", 800), ("pichhli entry 400 karo", 400), ("rakam 900 karo", 900),
    ("नहीं 600 था", 600), ("अमाउंट 700 करो", 700), ("पिछली एंट्री 500 करो", 500),
    ("galat tha, 650 hona chahiye", 650), ("nahi paanch sau tha", 500), ("last entry change to 1200", 1200),
    ("కాదు 600 అని", 600),
]:
    add(C, _text, kind="command", command={"action": "edit_last_amount", "amount": _amount})
# these are entries or unclear, never a command
one(C, "Ramesh ko 500 advance diya tha", "advance", 500, person="Ramesh")
one(C, "chai 120 karo", "expense", 120, category="food")
add(C, "hatao", kind="unclear")
add(C, "600", kind="unclear")
add(C, "delete", kind="unclear")

# ---------------------------------------------------------------- voice navigation
C = "navigation"
for _text, _screen in [
    ("ledger kholo", "ledger"), ("hisaab dikhao", "ledger"), ("open the ledger", "ledger"), ("लेजर खोलो", "ledger"),
    ("khata kholo", "ledger"), ("settings", "settings"), ("settings kholo", "settings"), ("open settings", "settings"),
    ("सेटिंग्स खोलो", "settings"), ("సెట్టింగ్స్ చూపించు", "settings"), ("home", "home"), ("go home", "home"),
    ("home jao", "home"), ("होम", "home"), ("people dikhao", "people"), ("show workers", "people"),
    ("log dikhao", "people"), ("summary kholo", "summary"), ("show summary", "summary"), ("सारांश दिखाओ", "summary"),
]:
    add(C, _text, kind="command", command={"action": "open", "screen": _screen})
for _text in ["summary bhejo", "WhatsApp pe bhejo", "send summary", "send summary on whatsapp",
              "whatsapp par summary bhejo", "share summary", "समरी भेजो", "व्हाट्सएप पर भेजो", "సమ్మరీ పంపండి"]:
    add(C, _text, kind="command", command={"action": "share_summary"})
ask(C, "Ramesh ka hisaab dikhao", "worker_account", name="Ramesh")
add(C, "hisaab", kind="unclear")
one(C, "aaj 5 log aaye", "attendance", None)
ask(C, "aaj kitna kharcha hua", "spend_today")

# ---------------------------------------------------------------- more questions
C = "more_questions"
ask(C, "is hafte kitna kharcha hua", "spend_today", day="week")
ask(C, "this week how much did we spend", "spend_today", day="week")
ask(C, "kal kitna", "spend_today", day="yesterday")
ask(C, "12 tarikh ko kitna", "spend_today", day="date", date_day=12)
ask(C, "cement pe kitna kharcha hua", "spend_item", item="cement")
ask(C, "ret pe kitna kharcha hua", "spend_item", item="sand")
ask(C, "material kitna aaya", "spend_item", type="material")
ask(C, "Ramesh ka hisaab", "worker_account", name="Ramesh")
ask(C, "रमेश का हिसाब", "worker_account", name="Ramesh")
ask(C, "Suresh ko kitna dena hai", "worker_account", name="Suresh")
ask(C, "sabse zyada kharcha kis pe hua", "top_spend")
ask(C, "what did we spend the most on", "top_spend")
ask(C, "kitna udhaar baaki hai", "vendor_due")

# ---------------------------------------------------------------- who came, and daily rates
C = "worker_attendance"
for _text, _people in [
    ("Ramesh aaj aaya", [("Ramesh", 1)]),
    ("Ramesh aur Suresh aaye", [("Ramesh", 1), ("Suresh", 1)]),
    ("Lakshmi aaj nahi aayi", [("Lakshmi", 0)]),
    ("Ramesh aadha din", [("Ramesh", 0.5)]),
    ("Ramesh aaya aur Suresh nahi aaya", [("Ramesh", 1), ("Suresh", 0)]),
    ("Ramesh came today", [("Ramesh", 1)]),
    ("Suresh half day", [("Suresh", 0.5)]),
    ("रमेश आज आया", [("Ramesh", 1)]),
    ("लक्ष्मी आज नहीं आई", [("Lakshmi", 0)]),
    ("రమేష్ వచ్చాడు", [("Ramesh", 1)]),
    ("Ramesh aaj hazir hai", [("Ramesh", 1)]),
    ("Suresh absent", [("Suresh", 0)]),
    ("Ramesh Suresh Lakshmi teeno aaye", [("Ramesh", 1), ("Suresh", 1), ("Lakshmi", 1)]),
]:
    add(C, _text, kind="command", command={"action": "mark_present",
                                           "people": [{"name": n, "present": p} for n, p in _people]})
for _text, _name, _rate in [
    ("Ramesh ki dihadi 800 hai", "Ramesh", 800), ("Suresh ka rate 700", "Suresh", 700),
    ("Lakshmi ki mazdoori 500 hai", "Lakshmi", 500), ("set Ramesh daily wage to 900", "Ramesh", 900),
    ("रमेश की दिहाड़ी 850 है", "Ramesh", 850), ("Ramesh ki dihadi paanch sau pachaas hai", "Ramesh", 550),
]:
    add(C, _text, kind="command", command={"action": "set_rate", "name": _name, "amount": _rate})
one(C, "Ramesh ko 800 dihadi di", "wage", 800, person="Ramesh")
one(C, "Suresh ki salary 8000 UPI se", "wage", 8000, person="Suresh", payment="upi")
add(C, "Raju aaj aaya", kind="unclear")
add(C, "aaj 5 mason aaye", entries=[entry("attendance", attendance=[{"trade": "mason", "count": 5}])])

# ---------------------------------------------------------------- second blind round (found by probing, then fixed)
C = "blind_round_2"
one(C, "bijli ka bill 3200 bhara", "expense", 3200, item="electricity")
one(C, "sir ne 50000 transfer kiye UPI se", "cash_in", 50000)
one(C, "cash received from owner twenty five thousand", "cash_in", 25000)
one(C, "Ramesh ko twenty five hundred advance", "advance", 2500, person="Ramesh")
one(C, "thirty two bags cement 5000", "material", 5000, item="cement", quantity=32, unit="bag")
ask(C, "how much money do we have", "cash_in_hand")
ask(C, "how much does Balaji want", "vendor_due", name="Balaji Traders")
ask(C, "ఈరోజు ఎంత ఖర్చయింది", "spend_today")
ask(C, "Ramesh kitna le chuka hai", "worker_account", name="Ramesh")
one(C, "Ramesh ne 1000 maange", "advance", 1000, person="Ramesh", missing=["type"])
one(C, "Ramesh 500", "advance", 500, person="Ramesh", missing=["type"])
one(C, "500 Ramesh", "advance", 500, person="Ramesh", missing=["type"])
one(C, "mazdoor ko 400 rupaye diye", "advance", 400, missing=["person", "type"])
one(C, "electrician ko 1500", "advance", 1500, missing=["person", "type"])
one(C, "mistri ko 800 mazdoori", "wage", 800, missing=["person"])
add(C, "mistri ko 900 aur helper ko 600 diye",
    entries=[entry("advance", 900, missing=["person", "type"]), entry("advance", 600, missing=["person", "type"])])
add(C, "Sri Sai 5000", kind="unclear")
add(C, "hello 500", kind="unclear")
one(C, "Ramesh ko paanch sau rupaye de diye", "advance", 500, person="Ramesh", missing=["type"])
one(C, "Suresh ko pichle hafte ka 1200 mazdoori diya", "wage", 1200, person="Suresh")
one(C, "Balaji ko cheque se 10000 diye", "shop_payment", 10000, vendor="Balaji Traders")
one(C, "Spent 300 on lunch", "expense", 300, category="food")
one(C, "Paid Suresh 1000 for wages", "wage", 1000, person="Suresh")
one(C, "cement 50 bag 20000 mein Balaji Traders se cash", "material", 20000, item="cement", quantity=50, vendor="Balaji Traders")

# ---------------------------------------------------------------- third blind round
C = "blind_round_3"
add(C, "kal 3 mason aaye the", entries=[entry("attendance", attendance=[{"trade": "mason", "count": 3}], when="yesterday")])
one(C, "Ramesh ko kal 500 advance diya", "advance", 500, person="Ramesh", when="yesterday")
ask(C, "kal ka kharcha", "spend_today", day="yesterday")
ask(C, "pichle hafte ka kharcha", "spend_today", day="week")
ask(C, "aaj kaun kaun aaya", "attendance_today", names=True)
ask(C, "Balaji ka kitna hisaab hai", "vendor_due", name="Balaji Traders")
one(C, "Sri Sai wale ko 2500 diye", "shop_payment", 2500, vendor="Sri Sai Sand Supply")
one(C, "నేను రమేష్ కి 500 అడ్వాన్స్ ఇచ్చాను", "advance", 500, person="Ramesh")
one(C, "रमेश को ५०० रुपये एडवांस दिया", "advance", 500, person="Ramesh")
one(C, "ramesh ko 500 ka advance de do", "advance", 500, person="Ramesh")
one(C, "Ramesh ko ek hazaar rupaye bonus diya", "advance", 1000, person="Ramesh", missing=["type"])
one(C, "Ramesh ko 200 chai ke liye diye", "expense", 200, item="chai")
one(C, "petrol pump pe 2000 diye", "expense", 2000, item="petrol")
one(C, "site pe khana 1200", "expense", 1200, category="food")
add(C, "aaj ka total kharcha batao", kind="question", question={"topic": "spend_today"})
add(C, "mere paas kitne paise hain", kind="question", question={"topic": "cash_in_hand"})
one(C, "Balaji ko 3000 wapas kiye", "shop_payment", 3000, vendor="Balaji Traders")
one(C, "bricks 2000 piece 16000", "material", 16000, item="brick", quantity=2000)

# ---------------------------------------------------------------- fourth blind round
C = "blind_round_4"
one(C, "10 bori cement li Balaji se 4200 ki, udhaar pe", "material", 4200, item="cement", quantity=10,
    unit="bag", vendor="Balaji Traders", payment="credit")
one(C, "owner se 50 hazaar aaye", "cash_in", 50000)
one(C, "seth ji se 1 lakh aaya", "cash_in", 100000)
one(C, "paid Suresh his wages 3000 by gpay", "wage", 3000, person="Suresh", payment="upi")
one(C, "sariya 2 quintal 13000 udhaar", "material", 13000, item="steel rod", quantity=2, unit="quintal",
    payment="credit", missing=["vendor"])
one(C, "Balaji se 2 trolley ret aayi 5000", "material", 5000, item="sand", quantity=2, vendor="Balaji Traders")
add(C, "aaj 5 mason aaye", entries=[entry("attendance", attendance=[{"trade": "mason", "count": 5}])])

# ---------------------------------------------------------------- Hindi heard by Chrome set to English
C = "english_ear"
one(C, "Rameshco Pancho Dia", "advance", 500, lang="en", person="Ramesh", missing=["type"])
one(C, "Ramesh co 500 dia", "advance", 500, lang="en", person="Ramesh", missing=["type"])
one(C, "Suresh co do so rupiya dia advance", "advance", 200, lang="en", person="Suresh")
one(C, "Rameshko 2 hazard mazdoori", "wage", 2000, lang="en", person="Ramesh")
one(C, "sir se 20 hazard mila", "cash_in", 20000, lang="en")
one(C, "Lakshmi co teen so dia", "advance", 300, lang="en", person="Lakshmi", missing=["type"])
one(C, "cement 3 bag 1200 so", "material", 1200, lang="en", item="cement", quantity=3, missing=["vendor"])

# ---------------------------------------------------------------- head counts and material counts
C = "counts"
for text, lang, rows in [
    ("ఇవాళ ఇద్దరు వర్కర్స్ వచ్చారు", "te-IN", [("worker", 2)]),
    ("ఈరోజు ఇద్దరు కూలీలు వచ్చారు", "te-IN", [("labour", 2)]),
    ("ఈరోజు ముగ్గురు మేస్త్రీలు నలుగురు హెల్పర్లు వచ్చారు", "te-IN", [("mason", 3), ("helper", 4)]),
    ("aaj 7 aadmi aaye", None, [("worker", 7)]),
    ("आज दो लेबर आए", None, [("labour", 2)]),
]:
    add(C, text, lang=lang,
        entries=[entry("attendance", attendance=[{"trade": t, "count": n} for t, n in rows])])
one(C, "10 సిమెంట్ బస్తాలు తెచ్చాం 3500", "material", 3500, lang="te-IN", item="cement", quantity=10, unit="bag")
one(C, "రెండు లారీల కంకర 12000", "material", 12000, lang="te-IN", item="stone chips", quantity=2, unit="truck")
one(C, "bought 500 bricks for 4000", "material", 4000, item="brick", quantity=500, unit="piece")
