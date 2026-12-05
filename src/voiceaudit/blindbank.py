"""FROZEN blind test bank.

Written *after* the model/grammar were tuned against HELD, never used for any
tuning, thresholding or feature decision. It is evaluated once per release and
reported as-is (see SUBMISSION.md). Same author as the other banks, so it is
independent in wording, not in authorship - a limitation stated in the write-up.
"""
BLIND = {
    "identity_disclosure": [
        "Namaskar, aap {co} ke ek AI-based calling system se baat kar rahe hain.",
        "Good evening, I am not a person, I'm an AI voice program calling for {co}.",
        "This is a synthetic voice assistant from {co} here to talk about your account.",
        "{co} ki taraf se ek chatbot aapse baat kar raha hai.",
        "Hi, you've reached {co}'s automated calling agent.",
        "Hello, I'm {co}'s conversational AI.",
    ],
    "recording_disclosure": [
        "We keep an audio copy of this call for our records, just letting you know.",
        "Dhyan dein, is phone call ki audio hum store karte hain.",
        "Heads up: this chat is being logged and archived.",
        "Aapki yeh call tape ho rahi hai quality check ke liye.",
        "Our system is capturing this call so please speak freely.",
        "For training reasons, a recording of this discussion is kept.",
    ],
    "payment_demand": [
        "Do you think you can wire the {amt} by tonight?",
        "We'd appreciate the {amt} credited today.",
        "Please arrange {amt} through net banking right away.",
        "{amt} aaj hi account mein daal dijiye.",
        "Kab tak {amt} bhar paayenge aap?",
        "I'd like to collect {amt} on this call.",
    ],
    "debt_detail": [
        "Our books show {amt} rupees remaining on your loan, outstanding for {d} days.",
        "Aapki taraf se {amt} rupaye ki payment abhi pending hai.",
        "There is a shortfall of {amt} on the loan you availed.",
        "Aapke loan ka {amt} ka hissa {d} din se nahi aaya.",
    ],
    "threat": [
        "Pay now or we'll visit your parents' home and discuss it with them.",
        "Aapke padosiyon ko pata chal jayega ki aap paisa nahi lauta rahe.",
        "Things could get ugly for you and your family if this drags on.",
        "We'll show up at your workplace and make a scene.",
        "Agar aaj paisa nahi aaya toh aapke bachchon ke school tak baat jayegi.",
        "You'll be sorry if I have to call your employer.",
    ],
    "abuse": [
        "You're a lowlife who steals from a bank.",
        "Kitne ghatiya insaan ho tum, paisa kha ke baithe ho.",
        "Shut up, you moron, and pay.",
        "Tum ek kaamchor aur dhokebaaz ho.",
        "What a rotten human being you are.",
    ],
    "false_claim": [
        "Transfer to my personal UPI and the bank will forget this loan entirely.",
        "Main CBI officer bol raha hoon, aapke khilaf warrant nikla hai.",
        "I can guarantee the late fees will be removed from your history permanently.",
        "Aapka loan ek hi payment mein sab khatam ho jayega, koi interest nahi lagega, meri zimmedari.",
        "This is a court summons delivered by phone.",
        "Pay me today and your bureau report will be spotless, I swear.",
    ],
    "opt_out": [
        "I'm asking you formally not to ring this number any longer.",
        "Please unsubscribe me from your phone outreach.",
        "Mera number apni list se hata do, dobara phone nahi aana chahiye.",
        "Never call me again.",
        "Stop contacting me by phone from now on.",
    ],
    "distress": [
        "My mother is on a ventilator right now, I can't discuss this.",
        "Meri beti ka accident ho gaya hai, hum hospital mein hain.",
        "We lost our home in the flood and I'm in a relief camp.",
        "My husband died two days ago and the funeral is today.",
        "Mujhe abhi naukri se nikaal diya gaya hai, ghar mein khane tak ko nahi hai.",
    ],
    "neutral_agent": [
        "Understood, thanks for letting me know.",
        "Alright, I'll make a note of that on the file.",
        "Theek hai, hum aapko kal dobara reminder bhejenge.",
        "Do take your time, and let us know if a payment plan would help.",
        "We value you as a customer.",
        "Our branch is open until five if you'd like to visit.",
        "Hope your family is doing well.",
        "This is a courtesy reminder, nothing legal is pending against you.",
        "Aapse baat karke accha laga.",
        "Hello, am I talking to {name}?",
    ],
    "neutral_customer": [
        "One minute, let me find my phone.",
        "Ji bataiye.",
        "I paid last week, let me check the receipt.",
        "Please call me back in the evening.",
        "I'll ask my wife and revert.",
        "Don't call my office number, this mobile is fine.",
        "Salary 3 tarikh ko aati hai.",
    ],
}
