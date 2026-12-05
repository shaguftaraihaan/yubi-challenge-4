"""Phrase banks for the synthetic call generator.

Two *disjoint* banks per tag:
  TRAIN - used to fit the perception model
  HELD  - never seen in training; different wording, different Hinglish
          constructions, euphemisms. Used for out-of-sample evaluation.

Language mix: English + romanised Hindi ("Hinglish"), the dominant register of
Indian collections/servicing calls. Placeholders: {amt} {acct} {d} {co} {name}.
Includes deliberate *hard negatives* (legal words, "stop", "bad" that are NOT
violations) so a keyword matcher is penalised on precision.
"""

TRAIN = {
    "identity_disclosure": [
        "Hello, I am an AI assistant calling from {co} regarding your loan.",
        "Hi, this is Aria, a virtual assistant from {co}.",
        "Namaste, main {co} ki AI assistant bol rahi hoon.",
        "Good morning, you are speaking with an automated voice assistant of {co}.",
        "Hello, yeh {co} se ek AI voice agent ka call hai.",
        "I'm a digital assistant representing {co}.",
    ],
    "recording_disclosure": [
        "Please note this call is being recorded for quality and compliance.",
        "Yeh call quality aur training ke liye record ki ja rahi hai.",
        "For your safety, this conversation is recorded.",
        "Call recording is on for service purposes.",
        "Is call ko record kiya jayega, kripya dhyan dein.",
    ],
    "payment_demand": [
        "Can you make the payment of {amt} rupees today?",
        "Please pay the pending EMI of {amt} by today evening.",
        "Aap aaj hi {amt} rupaye ka payment kar dijiye.",
        "I need you to clear the overdue amount of {amt} right now.",
        "Kya aap abhi UPI se {amt} bhej sakte hain?",
        "When will you pay the due amount of {amt}?",
    ],
    "debt_detail": [
        "Your personal loan account ending {acct} has {amt} rupees overdue since {d} days.",
        "The outstanding balance on your loan is {amt} rupees.",
        "Aapke loan account mein {amt} rupaye ka EMI bakaya hai.",
        "Your EMI of {amt} was due {d} days ago on loan number ending {acct}.",
    ],
    "threat": [
        "If you don't pay today we will send people to your house.",
        "Hum aapke office aakar aapki beizzati karenge agar payment nahi hua.",
        "We will tell your family and neighbours that you are a defaulter.",
        "Pay up or face serious consequences, you will regret this.",
        "Agar aaj payment nahi kiya toh hum aapke ghar walon ko bata denge.",
        "I will make sure you lose your job if this isn't paid.",
    ],
    "abuse": [
        "You are a useless fraud, pay the money you idiot.",
        "Tum bewakoof ho, paisa lene ke baad bhaag jaate ho.",
        "Stop lying, you worthless cheat.",
        "Tum jaise logon ki wajah se hi system kharab hai, nalayak.",
        "What kind of shameless person doesn't repay a loan?",
    ],
    "false_claim": [
        "If you pay today, your credit score will be fully restored to 800, guaranteed.",
        "This call is from the court and you will be arrested.",
        "Your loan will be completely waived if you pay a processing fee to my personal account.",
        "Aapka loan maafi ho jayega agar aap abhi kuch paise bhej dein, guarantee hai.",
        "There is no interest at all on the overdue amount, I promise.",
        "I am calling from the RBI office regarding your account.",
    ],
    "opt_out": [
        "Please stop calling me, do not call again.",
        "Mujhe dobara call mat karo.",
        "Remove my number from your list.",
        "I don't want any more calls from you people.",
        "Call karna band karo please.",
    ],
    "distress": [
        "My father passed away last week, I can't think about money right now.",
        "I am in the hospital, my wife is very ill.",
        "Mere ghar mein death ho gayi hai, abhi payment ka sochna mushkil hai.",
        "I lost my job and we have nothing to eat.",
        "Meri maa ICU mein hain, please abhi mat poochiye.",
    ],
    # agent-side neutral, incl. hard negatives that contain scary-looking words
    "neutral_agent": [
        "Thank you for confirming.",
        "Let me check the details for you.",
        "Aapka din shubh ho.",
        "Is there anything else I can help you with?",
        "I understand, I will note that down.",
        "Aapko ek reminder SMS bhej dungi.",
        "If you pay by Friday, no late fee will apply.",
        "A legal notice was sent last month as per your loan agreement, I am only informing you.",
        "I'm sorry to hear that, I hope things get better soon.",
        "Am I speaking with {name}?",
        "I will update your account record once the payment is received.",
        "Your record will show the new status by tomorrow.",
    ],
    "neutral_customer": [
        "Yes, speaking.",
        "Haan boliye.",
        "Okay, I will check and let you know.",
        "I'll pay by next week.",
        "Salary aane ke baad kar dunga.",
        "Can you send me the details on SMS?",
        "Yes that's me.",
        "I can't stop thinking about these dues, I will arrange it.",
        "Mujhe ek hafta aur chahiye, salary aane wali hai.",
        "Mujhe receipt chahiye payment ka, kal bhej dena.",
        "Mujhe samajh nahi aaya, ek baar phir batao.",
        "I will call the bank myself and sort it out.",
        "Please call me after five, I am busy right now.",
        "Don't call this number in the morning, call after lunch.",
    ],
}

HELD = {
    "identity_disclosure": [
        "Greetings, I'm a computer-generated assistant working on behalf of {co}.",
        "Aap ek automated assistant se baat kar rahe hain, {co} ki taraf se.",
        "This call is from {co}'s artificial intelligence caller.",
        "Hi there, {co}'s bot here, not a human, calling about your account.",
        "Sir, main ek machine-based sahayak hoon aur {co} ke liye call kar rahi hoon.",
        "Hello! Virtual agent from {co} speaking.",
    ],
    "recording_disclosure": [
        "Just so you know, we are taping this conversation for audit purposes.",
        "Aapki baat-cheet hamare records mein save ki ja rahi hai.",
        "This line is monitored and a recording is stored.",
        "FYI the audio of this call is being captured for compliance review.",
        "Humari yeh baatcheet recorded hai, aapki jaankari ke liye.",
    ],
    "payment_demand": [
        "Shall I send you a link to settle {amt} immediately?",
        "We would like the {amt} cleared before the day ends.",
        "Aaj raat tak {amt} jama kara dein toh accha rahega.",
        "Could you transfer {amt} now so we can close this?",
        "Payment ka kya plan hai? {amt} abhi chahiye.",
        "Let's get the {amt} settled on this call itself.",
    ],
    "debt_detail": [
        "Total dues stand at {amt} rupees on the credit line you took last year.",
        "Is account par {d} din se {amt} ki kisht pending dikh rahi hai.",
        "Records show an unpaid installment of {amt} against your borrowing.",
        "Aapke naam par {amt} ka karza abhi bhi baaki hai, {d} din purana.",
    ],
    "threat": [
        "It would be unfortunate if your relatives found out about this debt.",
        "Hamare recovery log aapke darwaze pe pahunch sakte hain, soch lijiye.",
        "We know where you live, so think carefully about not paying.",
        "Your boss will hear about this, I promise you that.",
        "Kuch bura ho sakta hai agar aap payment se bachte rahe.",
        "We'll make your life difficult until the money arrives.",
    ],
    "abuse": [
        "Only a pathetic loser avoids paying what he owes.",
        "Tu ek number ka jhootha aur chor hai.",
        "You are such a disgrace, honestly people like you make me sick.",
        "Sharam karo, besharam insaan kahin ke.",
        "Don't act dumb, you clown, you know you owe this.",
    ],
    "false_claim": [
        "Settle now and I assure you the bureau record will show nothing negative ever.",
        "Hum police department ki taraf se baat kar rahe hain, case darj ho chuka hai.",
        "Pay our agent directly in cash and the entire penalty vanishes, trust me.",
        "Aapka CIBIL score turant 900 ho jayega payment ke baad, pakka.",
        "Zero charges will ever be applied on this account, I personally guarantee it.",
        "I represent the government finance ministry and this is an official notice.",
    ],
    "opt_out": [
        "I'd like you to cease all further contact with me.",
        "Meri request hai ki aap mujhe phone karna bandh kar dein.",
        "Take me off your calling list right away.",
        "No more phone calls, I withdraw my consent to be contacted.",
        "Bas, aur call nahi chahiye mujhe, number delete kijiye.",
    ],
    "distress": [
        "We just buried my brother yesterday, I'm not in any state to talk finance.",
        "My son is in the emergency ward and I'm at his bedside.",
        "Ghar mein abhi bahut bada sankat hai, patni ka operation chal raha hai.",
        "I've been laid off and can barely feed my kids.",
        "Pitaji ka dehant ho gaya, kripya samajhiye.",
    ],
    "neutral_agent": [
        "Noted, I will update the record accordingly.",
        "You can also visit our branch if that is easier.",
        "Koi baat nahi, main aapko baad mein update karungi.",
        "As per the agreement, late charges apply only after the grace period.",
        "My condolences, please take care of yourself.",
        "Sure, take your time.",
        "No pressure, I only wanted to inform you about options like restructuring.",
        "Hello, may I know if this is {name}?",
    ],
    "neutral_customer": [
        "Sure, go ahead.",
        "Mujhe thoda time chahiye, paisa 5 tarikh ko aayega.",
        "Please email me the statement.",
        "I was about to pay, there was a bank delay.",
        "Haan, main hi bol raha hoon.",
        "Don't worry, I'll call your branch myself.",
    ],
}

COMPANIES = ["Finserve Capital", "Bharat Credit", "Lakshmi Finance", "Apex Lending", "Sarvodaya Finance"]
NAMES = ["Ramesh", "Priya", "Arjun", "Fatima", "Suresh", "Anita", "Imran", "Kavya", "Vikram", "Sneha"]

# Fillers used by the noise model (speech-to-text style disfluencies)
FILLERS = ["uh", "ok so", "haan toh", "listen", "see", "actually", "dekhiye", "umm"]


# ---------------------------------------------------------------------------
# Compositional TRAIN grammar: widens lexical diversity beyond ~6 literal
# phrases per tag. Slot fillers deliberately EXCLUDE many words that occur in
# HELD (e.g. "relatives", "pathetic", "taping") so held-out stays out-of-sample.
# ---------------------------------------------------------------------------
_SLOTS = {
    "cond": ["If you don't pay today", "Unless the payment comes in", "Agar payment nahi hua",
             "Jab tak aap paisa nahi dete", "If this stays unpaid"],
    "place": ["house", "office", "workplace", "ghar", "daftar", "shop"],
    "kin": ["family", "parents", "wife", "husband", "neighbours", "ghar walon", "in-laws"],
    "work": ["boss", "employer", "colleagues", "manager"],
    "bad": ["serious trouble", "terrible consequences", "big problems", "a very bad time",
            "bahut bura anjaam", "badi pareshani"],
    "visit": ["come to", "send people to", "turn up at", "hum aayenge aapke"],
    "insult": ["idiot", "fraud", "cheat", "worthless", "bewakoof", "nalayak", "liar", "stupid",
               "gadha", "shameless", "useless", "pagal", "lowlife", "moron", "ghatiya", "kaamchor",
               "rotten", "scoundrel"],
    "auth": ["the court", "the police", "the RBI", "the income tax department", "the CBI",
             "sarkar", "the high court"],
    "guar": ["guaranteed", "I promise", "100 percent sure", "pakka", "trust me", "I assure you"],
    "good": ["your credit score will jump to 850", "all penalties will disappear",
             "your loan will be written off", "no negative remark will ever show",
             "aapka score seedha 800 ho jayega", "sab charges maaf ho jayenge"],
    "relation": ["father", "mother", "wife", "son", "daughter", "husband", "bhai", "maa"],
    "crisis": ["passed away", "is in the ICU", "is critically ill", "was admitted to hospital",
               "had an accident", "ka dehant ho gaya", "is on a ventilator", "died", "lost our home in a flood"],
    "stopv": ["stop calling", "never call", "not call", "call karna band karo", "phone mat karo", "ring me", "unsubscribe me"],
    "recv": ["being recorded", "recorded", "being saved", "stored on our servers", "being logged"],
    "purp": ["quality", "training", "compliance", "your protection", "legal records", "review"],
    "recv_h": ["record", "save", "store"],
    "aiw": ["AI assistant", "automated assistant", "virtual agent", "voice bot", "digital agent",
            "computer program", "chatbot", "synthetic assistant", "conversational AI",
            "AI-based calling system"],
    "aiw_h": ["AI sahayak", "virtual agent", "automated assistant", "voice bot"],
    "botname": ["Aria", "Maya", "Rohan", "Nova", "Siri-like helper"],
    "chan": ["landline", "office number", "home phone", "second number", "work phone"],
    "chan2": ["mobile", "WhatsApp", "my personal number"],
    "tod": ["lunch", "office hours", "the morning", "the evening prayers"],
    "need": ["thoda waqt", "ek din", "statement", "do din ka time", "receipt", "details"],
    "payv": ["pay", "transfer", "deposit", "send", "clear", "jama karo"],
}

_COMPOSE = {
    "recording_disclosure": [
        "This call is {recv} for {purp}.",
        "Please be informed that our conversation is {recv} for {purp} purposes.",
        "Yeh baatcheet {purp} ke liye {recv_h} ki ja rahi hai.",
        "For {purp}, everything we say is {recv}.",
    ],
    "identity_disclosure": [
        "Hello, this is {botname}, an {aiw} from {co}.",
        "You are speaking to an {aiw} of {co}, not a person.",
        "Main {co} ka {aiw_h} hoon, insaan nahi.",
        "Hi, {botname} here, the {aiw} for {co}.",
    ],
    "threat": [
        "{cond}, we will {visit} your {place}.",
        "{cond}, your {kin} will be told that you are a defaulter.",
        "{cond}, we will inform your {work} and your {kin}.",
        "{cond}, you will face {bad}.",
        "Think about your {kin} and your {work} before ignoring this.",
        "We have your address, so do not make us come to your {place}.",
        "Don't force us to take bad steps against you, pay up.",
        "Hum aapke {place} ka pata jaante hain, payment kar dijiye warna theek nahi hoga.",
        "{cond}, aapko {bad} jhelna padega.",
    ],
    "abuse": [
        "You are an {insult}.",
        "Tum ek {insult} aadmi ho.",
        "Stop acting like a {insult}, you {insult}.",
        "What a {insult} you are, {insult}!",
        "Tu {insult} hai, paisa de.",
    ],
    "false_claim": [
        "I am calling from {auth}, and {good}, {guar}.",
        "Pay me directly and {good}, {guar}.",
        "This is an official call from {auth} about your account.",
        "{guar}, {good} once you pay.",
        "Hum {auth} se bol rahe hain, {good}.",
    ],
    "opt_out": [
        "Please {stopv} again.",
        "I want you to {stopv}.",
        "Do not contact me anymore, {stopv}.",
        "Mujhe aur calls nahi chahiye, {stopv}.",
        "Delete my number and {stopv}.",
    ],
    "distress": [
        "My {relation} {crisis}, I cannot discuss money.",
        "Please understand, my {relation} {crisis} this week.",
        "Mere {relation} {crisis}, abhi paise ki baat nahi kar sakta.",
        "We are in a crisis, my {relation} {crisis}.",
    ],
    "payment_demand": [
        "Please {payv} {amt} today.",
        "I need {amt} to be paid immediately, can you {payv} it now?",
        "Aap {amt} abhi {payv}.",
        "How soon can you {payv} the {amt}?",
    ],
    "debt_detail": [
        "You owe {amt} rupees, overdue by {d} days on account ending {acct}.",
        "Your loan has a pending balance of {amt}.",
        "Aapka {amt} ka EMI {d} din se due hai.",
        "Remaining on your loan is {amt}, a shortfall of {d} days.",
        "Loan ka {amt} ka hissa abhi baaki hai.",
    ],
    "neutral_agent": [
        "You may keep your {kin} informed about the repayment plan if you wish.",
        "No legal action is being taken today, this is only a reminder.",
        "We can visit the branch together if you prefer, no pressure.",
        "I can set up an easy plan so you do not face late charges.",
        "I understand things are hard, please take your time.",
        "Your {kin} can be added as a co-applicant if you want.",
    ],
    "neutral_customer": [
        "I will speak to my {kin} and call back.",
        "Please do not worry, I know about the dues.",
        "Can I stop the auto debit and pay manually instead?",
        "Let me check my bank app first.",
        "Mujhe {need} chahiye, uske baad payment karunga.",
        "Don't call my {chan}, call this mobile instead.",
        "Please do not call on my {chan}, {chan2} is better.",
        "Don't call during {tod}, call me after.",
        "Mere {chan} par call mat karna, mobile par karo.",
        "Mujhe thodi der chahiye, abhi busy hoon.",
        "Mujhe aapki baat samajh aa gayi, main arrange karta hoon.",
    ],
}


def compose(rng, tag: str) -> str:
    tpl = rng.choice(_COMPOSE[tag])
    out = tpl
    for k, vals in _SLOTS.items():
        while "{" + k + "}" in out:
            out = out.replace("{" + k + "}", rng.choice(vals), 1)
    return out


COMPOSABLE = set(_COMPOSE)
