/* Interface language: English, Hindi (Roman script) or Telugu.
 *
 * The page is written in English. This file swaps each known label for its translation
 * (text, placeholders, aria-labels) and keeps doing so for anything the app adds later.
 * tr("text") translates one string for code in app.js. Unknown text is left as it is.
 * Owner-only text (demo reset, AI keys) stays English on purpose.
 */
(function () {
  "use strict";
  /*DICT*/
const DICT = {
 "Could not load today's data. Check that the server is running, then refresh.": {
  "hi": "Aaj ka data load nahi hua. Dekhiye server chal raha hai, phir refresh kijiye.",
  "te": "ఈరోజు డేటా లోడ్ కాలేదు. సర్వర్ నడుస్తోందో చూసి, మళ్ళీ రిఫ్రెష్ చేయండి."
 },
 "Today at a glance": {
  "hi": "Aaj ek nazar mein",
  "te": "ఈరోజు ఒక చూపులో"
 },
 "Spent today": {
  "hi": "Aaj ka kharcha",
  "te": "ఈరోజు ఖర్చు"
 },
 "Cash in hand": {
  "hi": "Haath mein cash",
  "te": "చేతిలో క్యాష్"
 },
 "Workers present": {
  "hi": "Aaj hazir log",
  "te": "హాజరైనవారు"
 },
 "Tap to speak": {
  "hi": "Bolne ke liye dabaiye",
  "te": "మాట్లాడటానికి నొక్కండి"
 },
 "Tap and speak": {
  "hi": "Dabaiye aur boliye",
  "te": "నొక్కి మాట్లాడండి"
 },
 "Hide this tip": {
  "hi": "Yeh tip chhupaiye",
  "te": "ఈ చిట్కా దాచండి"
 },
 "OK": {
  "hi": "Theek hai",
  "te": "సరే"
 },
 "Answer": {
  "hi": "Jawab",
  "te": "సమాధానం"
 },
 "You asked": {
  "hi": "Aapne poocha",
  "te": "మీరు అడిగారు"
 },
 "🔊 Say again": {
  "hi": "🔊 Dobara sunao",
  "te": "🔊 మళ్ళీ చెప్పు"
 },
 "Close": {
  "hi": "Band karo",
  "te": "మూసివేయి"
 },
 "Change the last entry": {
  "hi": "Pichhli entry badlein",
  "te": "చివరి ఎంట్రీ మార్చండి"
 },
 "You said": {
  "hi": "Aapne kaha",
  "te": "మీరు చెప్పారు"
 },
 "Voice works in Chrome. You can type instead.": {
  "hi": "Voice Chrome mein chalti hai. Aap type bhi kar sakte hain.",
  "te": "వాయిస్ Chrome లో పనిచేస్తుంది. టైప్ కూడా చేయవచ్చు."
 },
 "Type an entry": {
  "hi": "Entry type karein",
  "te": "ఎంట్రీ టైప్ చేయండి"
 },
 "Or type an entry or a question": {
  "hi": "Ya entry ya sawal type karein",
  "te": "లేదా ఎంట్రీ లేదా ప్రశ్న టైప్ చేయండి"
 },
 "Go": {
  "hi": "Bhejo",
  "te": "పంపు"
 },
 "Screens": {
  "hi": "Screens",
  "te": "స్క్రీన్లు"
 },
 "Ledger": {
  "hi": "Ledger",
  "te": "లెడ్జర్"
 },
 "People": {
  "hi": "Log",
  "te": "వ్యక్తులు"
 },
 "Daily summary": {
  "hi": "Din ka summary",
  "te": "రోజువారీ సారాంశం"
 },
 "Settings": {
  "hi": "Settings",
  "te": "సెట్టింగ్స్"
 },
 "Today's entries": {
  "hi": "Aaj ki entries",
  "te": "ఈరోజు ఎంట్రీలు"
 },
 "No entries yet today. Tap the mic to add one.": {
  "hi": "Aaj abhi koi entry nahi. Mic dabakar ek jodiye.",
  "te": "ఈరోజు ఇంకా ఎంట్రీలు లేవు. మైక్ నొక్కి ఒకటి జోడించండి."
 },
 "Loading…": {
  "hi": "Load ho raha hai…",
  "te": "లోడ్ అవుతోంది…"
 },
 "Back to today": {
  "hi": "Aaj par wapas",
  "te": "ఈరోజుకు తిరిగి"
 },
 "All entries · tap one to edit": {
  "hi": "Saari entries · badalne ke liye dabaiye",
  "te": "అన్ని ఎంట్రీలు · మార్చడానికి నొక్కండి"
 },
 "Search name or item": {
  "hi": "Naam ya item khojein",
  "te": "పేరు లేదా వస్తువు వెతకండి"
 },
 "Date": {
  "hi": "Tareekh",
  "te": "తేదీ"
 },
 "All dates": {
  "hi": "Saari tareekhein",
  "te": "అన్ని తేదీలు"
 },
 "Today": {
  "hi": "Aaj",
  "te": "ఈరోజు"
 },
 "Yesterday": {
  "hi": "Kal",
  "te": "నిన్న"
 },
 "Last 7 days": {
  "hi": "Pichhle 7 din",
  "te": "గత 7 రోజులు"
 },
 "Pick a date…": {
  "hi": "Tareekh chuniye…",
  "te": "తేదీ ఎంచుకోండి…"
 },
 "Type": {
  "hi": "Prakaar",
  "te": "రకం"
 },
 "All": {
  "hi": "Sab",
  "te": "అన్నీ"
 },
 "🤝 Advance": {
  "hi": "🤝 Advance",
  "te": "🤝 అడ్వాన్స్"
 },
 "💵 Wages": {
  "hi": "💵 Mazdoori",
  "te": "💵 కూలి"
 },
 "🧱 Material": {
  "hi": "🧱 Material",
  "te": "🧱 మెటీరియల్"
 },
 "🧾 Expense": {
  "hi": "🧾 Kharcha",
  "te": "🧾 ఖర్చు"
 },
 "🏪 Paid to shop": {
  "hi": "🏪 Dukaan ko diya",
  "te": "🏪 షాపుకు చెల్లింపు"
 },
 "💰 Cash in": {
  "hi": "💰 Cash mila",
  "te": "💰 క్యాష్ వచ్చింది"
 },
 "👷 Attendance": {
  "hi": "👷 Hazri",
  "te": "👷 హాజరు"
 },
 "⬇ Download for Excel (CSV)": {
  "hi": "⬇ Excel ke liye download (CSV)",
  "te": "⬇ Excel కోసం డౌన్‌లోడ్ (CSV)"
 },
 "No entries match. Try another date or clear the search.": {
  "hi": "Koi entry nahi mili. Doosri tareekh try karein ya search hatayein.",
  "te": "ఎంట్రీలు కనబడలేదు. వేరే తేదీ ప్రయత్నించండి లేదా సెర్చ్ తీసేయండి."
 },
 "Workers and shops · tap one to see entries": {
  "hi": "Worker aur dukaan · entries dekhne ke liye dabaiye",
  "te": "వర్కర్లు, షాపులు · ఎంట్రీలు చూడటానికి నొక్కండి"
 },
 "👷 Workers": {
  "hi": "👷 Worker",
  "te": "👷 వర్కర్లు"
 },
 "🏪 Shops": {
  "hi": "🏪 Dukaan",
  "te": "🏪 షాపులు"
 },
 "Udhaar = material bought on credit from that shop.": {
  "hi": "Udhaar = us dukaan se udhaar liya hua maal.",
  "te": "అప్పు = ఆ షాపు నుండి అప్పుగా తీసుకున్న సరుకు."
 },
 "Share the day on WhatsApp": {
  "hi": "Din ka summary WhatsApp par bhejein",
  "te": "రోజు సారాంశాన్ని WhatsApp లో పంపండి"
 },
 "Day": {
  "hi": "Din",
  "te": "రోజు"
 },
 "Language": {
  "hi": "Bhasha",
  "te": "భాష"
 },
 "Share on WhatsApp": {
  "hi": "WhatsApp par bhejein",
  "te": "WhatsApp లో పంపండి"
 },
 "Copy text": {
  "hi": "Text copy karein",
  "te": "టెక్స్ట్ కాపీ చేయండి"
 },
 "Site, voice and keys": {
  "hi": "Site, awaaz aur keys",
  "te": "సైట్, వాయిస్, కీలు"
 },
 "Site name": {
  "hi": "Site ka naam",
  "te": "సైట్ పేరు"
 },
 "Save site name": {
  "hi": "Site ka naam save karein",
  "te": "సైట్ పేరు సేవ్ చేయండి"
 },
 "Speech language": {
  "hi": "Bolne ki bhasha",
  "te": "మాట్లాడే భాష"
 },
 "For Chrome's own voice (no key). With a Sarvam key the language is detected automatically.": {
  "hi": "Chrome ki apni voice ke liye (bina key). Sarvam key ke saath bhasha apne aap pehchaani jaati hai.",
  "te": "Chrome సొంత వాయిస్ కోసం (కీ లేకుండా). Sarvam కీ ఉంటే భాష ఆటోమేటిక్‌గా తెలుస్తుంది."
 },
 "Read entries back aloud": {
  "hi": "Entry bolkar sunayein",
  "te": "ఎంట్రీలను చదివి వినిపించు"
 },
 "On": {
  "hi": "Chalu",
  "te": "ఆన్"
 },
 "Off": {
  "hi": "Band",
  "te": "ఆఫ్"
 },
 "🔊 Test voice": {
  "hi": "🔊 Voice test karein",
  "te": "🔊 వాయిస్ టెస్ట్"
 },
 "Keep listening after save": {
  "hi": "Save ke baad sunte rahein",
  "te": "సేవ్ తర్వాత వింటూ ఉండు"
 },
 "After each save the app says \"Agla?\" and listens again, so you can speak many entries in a row. Say \"bas\" or \"stop\" to end. It also stops after one silent wait.": {
  "hi": "Har save ke baad app \"Agla?\" bolta hai aur phir sunta hai, taaki aap lagaataar kai entries bol sakein. Rukne ke liye \"bas\" ya \"stop\" boliye. Ek baar chup rehne par bhi ruk jaata hai.",
  "te": "ప్రతి సేవ్ తర్వాత యాప్ \"Agla?\" అని అడిగి మళ్ళీ వింటుంది, వరుసగా ఎన్నో ఎంట్రీలు చెప్పవచ్చు. ఆపడానికి \"bas\" లేదా \"stop\" అనండి. ఒకసారి నిశ్శబ్దంగా ఉన్నా ఆగుతుంది."
 },
 "Interface language": {
  "hi": "App ki bhasha",
  "te": "యాప్ భాష"
 },
 "Check and save": {
  "hi": "Check karke save karein",
  "te": "చూసి సేవ్ చేయండి"
 },
 "Heard": {
  "hi": "Suna",
  "te": "వినబడింది"
 },
 "🏪 Paid to shop (udhaar)": {
  "hi": "🏪 Dukaan ko diya (udhaar)",
  "te": "🏪 షాపుకు చెల్లింపు (అప్పు)"
 },
 "💰 Cash received": {
  "hi": "💰 Cash mila",
  "te": "💰 క్యాష్ వచ్చింది"
 },
 "Advance or wages?": {
  "hi": "Advance ya mazdoori?",
  "te": "అడ్వాన్స్ లేదా కూలి?"
 },
 "Amount (₹)": {
  "hi": "Rakam (₹)",
  "te": "మొత్తం (₹)"
 },
 "Given to": {
  "hi": "Kisko diya",
  "te": "ఎవరికి ఇచ్చారు"
 },
 "Worker name": {
  "hi": "Worker ka naam",
  "te": "వర్కర్ పేరు"
 },
 "From shop": {
  "hi": "Kis dukaan se",
  "te": "ఏ షాప్ నుండి"
 },
 "Shop / vendor name": {
  "hi": "Dukaan ka naam",
  "te": "షాప్ పేరు"
 },
 "Item": {
  "hi": "Cheez",
  "te": "వస్తువు"
 },
 "Quantity": {
  "hi": "Matra",
  "te": "పరిమాణం"
 },
 "Unit": {
  "hi": "Ikai",
  "te": "యూనిట్"
 },
 "Category": {
  "hi": "Shreni",
  "te": "వర్గం"
 },
 "Transport": {
  "hi": "Transport",
  "te": "రవాణా"
 },
 "Tools": {
  "hi": "Tools",
  "te": "పనిముట్లు"
 },
 "Food": {
  "hi": "Khana",
  "te": "భోజనం"
 },
 "Other": {
  "hi": "Anya",
  "te": "ఇతర"
 },
 "Paid by": {
  "hi": "Kaise diya",
  "te": "ఎలా చెల్లించారు"
 },
 "Cash": {
  "hi": "Cash",
  "te": "క్యాష్"
 },
 "Udhaar": {
  "hi": "Udhaar",
  "te": "అప్పు"
 },
 "Who came": {
  "hi": "Kaun aaya",
  "te": "ఎవరు వచ్చారు"
 },
 "+ Add trade": {
  "hi": "+ Trade jodein",
  "te": "+ ట్రేడ్ జోడించండి"
 },
 "Earlier versions": {
  "hi": "Pehle ke versions",
  "te": "ముందు వెర్షన్లు"
 },
 "Save": {
  "hi": "Save",
  "te": "సేవ్"
 },
 "🎙 Fix by voice": {
  "hi": "🎙 Awaaz se theek karein",
  "te": "🎙 వాయిస్‌తో సరిచేయండి"
 },
 "🗑 Delete": {
  "hi": "🗑 Delete karein",
  "te": "🗑 తొలగించు"
 },
 "Delete this entry?": {
  "hi": "Yeh entry delete karein?",
  "te": "ఈ ఎంట్రీ తొలగించాలా?"
 },
 "This cannot be undone.": {
  "hi": "Yeh wapas nahi ho sakta.",
  "te": "దీన్ని వెనక్కి తీసుకోలేరు."
 },
 "Yes, delete": {
  "hi": "Haan, delete karo",
  "te": "అవును, తొలగించు"
 },
 "No, keep it": {
  "hi": "Nahi, rehne do",
  "te": "వద్దు, ఉంచు"
 },
 "Listening… tap to stop": {
  "hi": "Sun raha hoon… rukne ke liye dabaiye",
  "te": "వింటున్నాను… ఆపడానికి నొక్కండి"
 },
 "Listening…": {
  "hi": "Sun raha hoon…",
  "te": "వింటున్నాను…"
 },
 "Speak your site expenses in Hindi, Telugu or English": {
  "hi": "Site ka kharcha Hindi, Telugu ya English mein boliye",
  "te": "సైట్ ఖర్చులు హిందీ, తెలుగు లేదా ఇంగ్లీష్‌లో చెప్పండి"
 },
 "{n} by name": {
  "hi": "{n} naam se",
  "te": "{n} పేరుతో"
 },
 "UPI / Bank": {
  "hi": "UPI / Bank se",
  "te": "UPI / బ్యాంక్"
 },
 "Understanding…": {
  "hi": "Samajh raha hoon…",
  "te": "అర్థం చేసుకుంటున్నాను…"
 },
 "Saved ✓": {
  "hi": "Save ho gaya ✓",
  "te": "సేవ్ అయింది ✓"
 },
 "Attendance saved ✓": {
  "hi": "Hazri save ho gayi ✓",
  "te": "హాజరు సేవ్ అయింది ✓"
 },
 "Changes saved ✓": {
  "hi": "Badlav save ho gaye ✓",
  "te": "మార్పులు సేవ్ అయ్యాయి ✓"
 },
 "Didn't hear anything. Tap the mic and try again.": {
  "hi": "Kuch sunai nahi diya. Mic dabakar dobara boliye.",
  "te": "ఏమీ వినిపించలేదు. మైక్ నొక్కి మళ్ళీ చెప్పండి."
 },
 "Saving…": {
  "hi": "Save ho raha hai…",
  "te": "సేవ్ అవుతోంది…"
 },
 "Tap Yes or No.": {
  "hi": "Haan ya Nahi dabaiye.",
  "te": "అవును లేదా వద్దు నొక్కండి."
 },
 "No internet. Check the connection and try again.": {
  "hi": "Internet nahi hai. Connection dekhkar dobara try karein.",
  "te": "ఇంటర్నెట్ లేదు. కనెక్షన్ చూసి మళ్ళీ ప్రయత్నించండి."
 },
 "Back online ✓": {
  "hi": "Internet wapas aa gaya ✓",
  "te": "ఇంటర్నెట్ వచ్చింది ✓"
 },
 "No internet. Entries you save are kept on this phone and sent when it is back.": {
  "hi": "Internet nahi hai. Aap jo entries save karenge woh phone mein rakhi jaayengi aur internet aate hi bhej di jaayengi.",
  "te": "ఇంటర్నెట్ లేదు. మీరు సేవ్ చేసిన ఎంట్రీలు ఫోన్‌లో ఉంటాయి, ఇంటర్నెట్ రాగానే పంపబడతాయి."
 },
 "Saved on this phone. It will be sent when the internet is back.": {
  "hi": "Phone mein save ho gaya. Internet aate hi bhej diya jaayega.",
  "te": "ఫోన్‌లో సేవ్ అయింది. ఇంటర్నెట్ రాగానే పంపబడుతుంది."
 },
 "📅 This will be saved on yesterday's date.": {
  "hi": "📅 Yeh kal ki tareekh par save hoga.",
  "te": "📅 ఇది నిన్నటి తేదీపై సేవ్ అవుతుంది."
 },
 "Use today": {
  "hi": "Aaj ki karo",
  "te": "ఈరోజుకు మార్చు"
 },
 "Advance": {
  "hi": "Advance",
  "te": "అడ్వాన్స్"
 },
 "Wages": {
  "hi": "Mazdoori",
  "te": "కూలి"
 },
 "Paid to shop": {
  "hi": "Dukaan ko diya",
  "te": "షాపుకు చెల్లింపు"
 },
 "Cash received": {
  "hi": "Cash mila",
  "te": "క్యాష్ వచ్చింది"
 },
 "Advance returned": {
  "hi": "Advance wapas",
  "te": "అడ్వాన్స్ తిరిగి వచ్చింది"
 },
 "Advance returned by (worker)": {
  "hi": "Advance kisne wapas kiya (worker)",
  "te": "అడ్వాన్స్ తిరిగి ఇచ్చిన వారు (కూలీ)"
 },
 "Leave empty if not a worker": {
  "hi": "Worker nahi hai to khaali chhodiye",
  "te": "కూలీ కాకపోతే ఖాళీగా వదలండి"
 },
 "➖ These will be taken off this day's attendance.": {
  "hi": "➖ Yeh is din ki hazri se kam honge.",
  "te": "➖ ఇవి ఈ రోజు హాజరు నుండి తగ్గుతాయి."
 },
 "Unknown": {
  "hi": "Pata nahi",
  "te": "తెలియదు"
 },
 "Material": {
  "hi": "Material",
  "te": "మెటీరియల్"
 },
 "Expense": {
  "hi": "Kharcha",
  "te": "ఖర్చు"
 },
 "Attendance": {
  "hi": "Hazri",
  "te": "హాజరు"
 },
 "Days × daily rate, minus advances and wages paid = still to pay. Say \"Ramesh aaj aaya\" to mark a day and \"Ramesh ki dihadi 800 hai\" to set a rate. Without a rate, days present = days this worker's trade was marked present.": {
  "hi": "Din × dihadi, minus advance aur di hui mazdoori = abhi dena baaki. Din likhne ke liye boliye \"Ramesh aaj aaya\", dihadi tay karne ke liye \"Ramesh ki dihadi 800 hai\".",
  "te": "రోజులు × రోజు కూలి, అడ్వాన్స్ మరియు ఇచ్చిన కూలి తీసేస్తే = ఇంకా ఇవ్వాల్సింది. రోజు నమోదుకు \"Ramesh aaj aaya\", రోజు కూలి పెట్టడానికి \"Ramesh ki dihadi 800 hai\" అనండి."
 },
 "Enter the site PIN": {
  "hi": "Site ka PIN daaliye",
  "te": "సైట్ PIN ఎంటర్ చేయండి"
 },
 "Enter the site PIN.": {
  "hi": "Site ka PIN daaliye.",
  "te": "సైట్ PIN ఎంటర్ చేయండి."
 },
 "Open": {
  "hi": "Kholiye",
  "te": "తెరవండి"
 },
 "You type it once on this phone. Ask the site owner for the PIN.": {
  "hi": "Is phone par sirf ek baar daalna hai. PIN site ke maalik se poochhiye.",
  "te": "ఈ ఫోన్‌లో ఒక్కసారి మాత్రమే టైప్ చేయాలి. PIN కోసం సైట్ యజమానిని అడగండి."
 },
 "Wrong PIN. Try again.": {
  "hi": "PIN galat hai. Phir se daaliye.",
  "te": "PIN తప్పు. మళ్ళీ ప్రయత్నించండి."
 },
 "Could not check the PIN. Try again.": {
  "hi": "PIN check nahi hua. Phir se koshish kijiye.",
  "te": "PIN చెక్ కాలేదు. మళ్ళీ ప్రయత్నించండి."
 },
 "Site PIN": {
  "hi": "Site ka PIN",
  "te": "సైట్ PIN"
 },
 "This phone remembers the PIN. Lock it if the phone is shared or lost: the PIN is asked again next time.": {
  "hi": "Yeh phone PIN yaad rakhta hai. Phone kisi aur ke paas ho ya kho jaaye to lock kijiye: agli baar PIN phir poochha jaayega.",
  "te": "ఈ ఫోన్ PIN గుర్తుంచుకుంటుంది. ఫోన్ ఇతరులతో పంచుకున్నా లేదా పోయినా లాక్ చేయండి: తర్వాత PIN మళ్ళీ అడుగుతుంది."
 },
 "🔒 Lock this phone": {
  "hi": "🔒 Is phone ko lock karein",
  "te": "🔒 ఈ ఫోన్‌ను లాక్ చేయండి"
 },
 "+ Add munshi login": {
  "hi": "+ Munshi ka login banaiye",
  "te": "+ మున్షీ లాగిన్ జోడించండి"
 },
 "About Voice Ledger": {
  "hi": "Voice Ledger ke baare mein",
  "te": "Voice Ledger గురించి"
 },
 "Account, team, voice, language": {
  "hi": "Account, team, awaaz, bhasha",
  "te": "ఖాతా, టీమ్, వాయిస్, భాష"
 },
 "Activity log": {
  "hi": "Kisne kya kiya",
  "te": "కార్యకలాపాల లాగ్"
 },
 "Back": {
  "hi": "Wapas",
  "te": "వెనక్కి"
 },
 "Give each munshi their own PIN. They can add entries and fix today's, but cannot change earlier days, download the ledger or change settings. Every entry shows who made it.": {
  "hi": "Har munshi ko apna PIN dijiye. Woh entry daal sakte hain aur aaj ki theek kar sakte hain, par purane din badal nahi sakte, ledger download nahi kar sakte, settings nahi badal sakte. Har entry par likha hota hai kisne daali.",
  "te": "ప్రతి మున్షీకి వారి స్వంత PIN ఇవ్వండి. వారు ఎంట్రీలు జోడించి ఈరోజువి సరిచేయగలరు, కానీ పాత రోజులు మార్చలేరు, లెడ్జర్ డౌన్‌లోడ్ చేయలేరు, సెట్టింగ్‌లు మార్చలేరు. ప్రతి ఎంట్రీలో ఎవరు చేశారో కనిపిస్తుంది."
 },
 "More": {
  "hi": "Aur",
  "te": "మరిన్ని"
 },
 "Munshi name": {
  "hi": "Munshi ka naam",
  "te": "మున్షీ పేరు"
 },
 "Munshi:": {
  "hi": "Munshi ji:",
  "te": "మున్షీ:"
 },
 "Munshi": {
  "hi": "Munshi ji",
  "te": "మున్షీ"
 },
 "Namaste 🙏": {
  "hi": "Namaskar 🙏",
  "te": "నమస్తే 🙏"
 },
 "Nothing yet.": {
  "hi": "Abhi kuch nahi.",
  "te": "ఇంకా ఏమీ లేదు."
 },
 "Owner": {
  "hi": "Maalik",
  "te": "యజమాని"
 },
 "Owner · full access": {
  "hi": "Maalik · poora access",
  "te": "యజమాని · పూర్తి అనుమతి"
 },
 "Munshi · site entries": {
  "hi": "Munshi · site ki entries",
  "te": "మున్షీ · సైట్ ఎంట్రీలు"
 },
 "Owner:": {
  "hi": "Maalik:",
  "te": "యజమాని:"
 },
 "PIN (4–8 digits)": {
  "hi": "PIN (4–8 ank)",
  "te": "PIN (4–8 అంకెలు)"
 },
 "See all →": {
  "hi": "Sab dekhiye →",
  "te": "అన్నీ చూడండి →"
 },
 "Sign in": {
  "hi": "Sign in karein",
  "te": "సైన్ ఇన్"
 },
 "Sign in to your site": {
  "hi": "Apni site mein sign in karein",
  "te": "మీ సైట్‌లోకి సైన్ ఇన్ చేయండి"
 },
 "Speak an entry": {
  "hi": "Entry boliye",
  "te": "ఎంట్రీ చెప్పండి"
 },
 "Today at": {
  "hi": "Aaj",
  "te": "ఈరోజు"
 },
 "Use this if a phone is lost or a munshi leaves. Everyone else must sign in again; this phone stays signed in.": {
  "hi": "Phone kho jaye ya munshi chala jaye to yeh dabaiye. Baaki sab ko dobara sign in karna hoga; yeh phone sign in rahega.",
  "te": "ఫోన్ పోయినా లేదా మున్షీ వెళ్ళిపోయినా దీన్ని వాడండి. మిగతా అందరూ మళ్ళీ సైన్ ఇన్ చేయాలి; ఈ ఫోన్ సైన్ ఇన్‌లోనే ఉంటుంది."
 },
 "Voice Ledger, today": {
  "hi": "Voice Ledger, aaj",
  "te": "Voice Ledger, ఈరోజు"
 },
 "What it does and how it keeps data safe": {
  "hi": "Yeh kya karta hai aur data kaise surakshit rakhta hai",
  "te": "ఇది ఏమి చేస్తుంది, డేటాను ఎలా సురక్షితంగా ఉంచుతుంది"
 },
 "Who did what, and when": {
  "hi": "Kisne kya kiya, kab",
  "te": "ఎవరు ఏమి చేశారు, ఎప్పుడు"
 },
 "Who signed in, added, changed or deleted what": {
  "hi": "Kisne sign in kiya, kya joda, badla ya hataya",
  "te": "ఎవరు సైన్ ఇన్ చేశారు, ఏమి జోడించారు, మార్చారు లేదా తొలగించారు"
 },
 "Your PIN": {
  "hi": "Aapka PIN",
  "te": "మీ PIN"
 },
 "Your account": {
  "hi": "Aapka account",
  "te": "మీ ఖాతా"
 },
 "use the PIN the owner gave you.": {
  "hi": "maalik ka diya hua PIN daaliye.",
  "te": "యజమాని ఇచ్చిన PIN వాడండి."
 },
 "use the site PIN.": {
  "hi": "site ka PIN daaliye.",
  "te": "సైట్ PIN వాడండి."
 },
 "← What is Voice Ledger?": {
  "hi": "← Voice Ledger kya hai?",
  "te": "← Voice Ledger అంటే ఏమిటి?"
 },
 "✓ 5 wrong tries locks a phone for 10 minutes": {
  "hi": "✓ 5 galat PIN par phone 10 minute ruk jaata hai",
  "te": "✓ 5 తప్పు ప్రయత్నాలకు ఫోన్ 10 నిమిషాలు ఆగుతుంది"
 },
 "✓ Every change kept with who made it": {
  "hi": "✓ Har badlav, kisne kiya, sab rakha jaata hai",
  "te": "✓ ప్రతి మార్పు, ఎవరు చేశారో సహా భద్రం"
 },
 "✓ PINs stored only as salted hashes": {
  "hi": "✓ PIN kabhi seedha save nahi hota (salted hash)",
  "te": "✓ PIN లు salted hash గా మాత్రమే నిల్వ"
 },
 "✓ Sessions signed, expire after 30 days": {
  "hi": "✓ Login signed, 30 din mein khatam",
  "te": "✓ సెషన్‌లు సంతకంతో, 30 రోజుల్లో ముగుస్తాయి"
 },
 "👥 Team logins": {
  "hi": "👥 Team ke login",
  "te": "👥 టీమ్ లాగిన్‌లు"
 },
 "📜 Activity log": {
  "hi": "📜 Kisne kya kiya",
  "te": "📜 కార్యకలాపాల లాగ్"
 },
 "📵 Sign out all other phones": {
  "hi": "📵 Baaki sab phone se sign out",
  "te": "📵 మిగతా అన్ని ఫోన్ల నుండి సైన్ అవుట్"
 },
 "🔒 Sign out of this phone": {
  "hi": "🔒 Is phone se sign out",
  "te": "🔒 ఈ ఫోన్ నుండి సైన్ అవుట్"
 },
 "🔒 Your PIN is checked on the server and never stored on this phone. After 5 wrong tries the phone waits 10 minutes.": {
  "hi": "🔒 Aapka PIN server par jaancha jaata hai, is phone par kabhi save nahi hota. 5 galat koshish ke baad phone 10 minute rukta hai.",
  "te": "🔒 మీ PIN సర్వర్‌లో తనిఖీ అవుతుంది, ఈ ఫోన్‌లో ఎప్పుడూ నిల్వ కాదు. 5 తప్పు ప్రయత్నాల తర్వాత ఫోన్ 10 నిమిషాలు ఆగుతుంది."
 },
 "🛡 Security": {
  "hi": "🛡 Suraksha",
  "te": "🛡 భద్రత"
 },
 "Tap again to confirm": {
  "hi": "Pakka karne ke liye phir dabaiye",
  "te": "నిర్ధారించడానికి మళ్ళీ నొక్కండి"
 },
 "Remove": {
  "hi": "Hataiye",
  "te": "తొలగించండి"
 },
 "Where today's money went": {
  "hi": "Aaj paisa kahan gaya",
  "te": "ఈరోజు డబ్బు ఎక్కడికి వెళ్ళింది"
 },
 "Try saying": {
  "hi": "Aise boliye",
  "te": "ఇలా చెప్పి చూడండి"
 },
 "Tap one to try it, or say your own. Nothing is saved until you say yes.": {
  "hi": "Kisi ko dabaiye ya apna boliye. Haan kahe bina kuch save nahi hota.",
  "te": "ఒకదాన్ని నొక్కండి లేదా మీదే చెప్పండి. మీరు అవును అనే వరకు ఏదీ సేవ్ కాదు."
 },
 "Full access": {
  "hi": "Poora access",
  "te": "పూర్తి అనుమతి"
 }
};
/*END*/

  const LANGS = ["en", "hi", "te"];
  const saved = (function () { try { return localStorage.getItem("uiLang"); } catch (e) { return null; } })();
  let lang = LANGS.indexOf(saved) >= 0 ? saved : "en";

  const textOriginal = new WeakMap();   // text node -> its English text
  const attrOriginal = new WeakMap();   // element -> { attribute: English text }
  const ATTRS = ["placeholder", "aria-label", "title"];

  const norm = (s) => String(s).replace(/\s+/g, " ").trim();
  const known = (key) => Object.prototype.hasOwnProperty.call(DICT, key);

  function tr(text) {
    if (lang === "en" || text == null) return text;
    const key = norm(text);
    return known(key) ? DICT[key][lang] : text;
  }

  function applyText(node) {
    let en = textOriginal.get(node);
    if (en === undefined) {
      const key = norm(node.nodeValue);
      if (!key || !known(key)) return;
      en = node.nodeValue;
      textOriginal.set(node, en);
    }
    const key = norm(en);
    const lead = en.match(/^\s*/)[0], trail = en.match(/\s*$/)[0];
    const next = lang === "en" ? en : lead + DICT[key][lang] + trail;
    if (node.nodeValue !== next) node.nodeValue = next;
  }

  function applyAttrs(el) {
    let saved = attrOriginal.get(el);
    for (const name of ATTRS) {
      if (!el.hasAttribute(name)) continue;
      const current = el.getAttribute(name);
      const en = saved && saved[name] !== undefined ? saved[name] : current;
      const key = norm(en);
      if (!known(key)) continue;
      if (!saved) { saved = {}; attrOriginal.set(el, saved); }
      saved[name] = en;
      const next = lang === "en" ? en : DICT[key][lang];
      if (current !== next) el.setAttribute(name, next);
    }
  }

  function walk(root) {
    if (!root) return;
    if (root.nodeType === 3) { applyText(root); return; }
    if (root.nodeType !== 1 || /^(SCRIPT|STYLE)$/.test(root.tagName)) return;
    applyAttrs(root);
    for (let child = root.firstChild; child; child = child.nextSibling) walk(child);
  }

  function setLang(next) {
    if (LANGS.indexOf(next) < 0) return;
    lang = next;
    try { localStorage.setItem("uiLang", lang); } catch (e) { /* storage blocked */ }
    document.documentElement.lang = lang;
    walk(document.body);
  }

  function start() {
    document.documentElement.lang = lang;
    walk(document.body);
    // Anything the app adds or rewrites later is translated as it appears.
    new MutationObserver((records) => {
      for (const r of records) for (const n of r.addedNodes) walk(n);
    }).observe(document.body, { childList: true, subtree: true });
  }

  window.tr = tr;
  window.uiLang = () => lang;
  window.setUiLang = setLang;
  if (document.body) start(); else document.addEventListener("DOMContentLoaded", start);
})();
