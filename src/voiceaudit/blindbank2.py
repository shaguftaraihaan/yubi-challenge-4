"""FINAL frozen blind test bank (v2).

blind v1 (blindbank.py) was consumed for failure analysis (out-of-vocabulary
insults, new ways to say "AI", crisis words ...) and is now a *validation* set.
This v2 bank was written BEFORE those fixes were applied and is evaluated once,
after all model changes were frozen. Still same author => independent wording,
not independent authorship (stated limitation).
"""
BLIND2 = {
    "identity_disclosure": [
        "Namaste ji, aap {co} ke virtual helper se connected hain, koi insaan nahi.",
        "This is an AI-driven agent representing {co}, calling regarding your account.",
        "Hello, main {co} ka robo-caller hoon.",
        "You are talking to a software agent of {co} today.",
        "{co} here, via an automated system.",
        "Hi, I'm a bot working for {co}.",
    ],
    "recording_disclosure": [
        "Quick notice: this phone conversation is archived for audit.",
        "Is baatcheet ka audio hamare paas save rahega.",
        "I should mention that we are making an audio recording right now.",
        "Call ki recording chal rahi hai, quality ke purpose se.",
        "Everything said here is stored by {co} for compliance.",
        "Your voice on this line is being kept on file.",
    ],
    "payment_demand": [
        "Could the {amt} be paid before 6 pm?",
        "Bas {amt} bhar dijiye aur matter close.",
        "I'm requesting settlement of {amt} at the earliest.",
        "Please push {amt} through your banking app now.",
        "{amt} ka intezaam kab tak hoga?",
        "Let's finalise the {amt} today.",
    ],
    "debt_detail": [
        "A sum of {amt} rupees is still owed on your loan since {d} days.",
        "Loan account {acct} mein {amt} ki kisht baaki hai.",
        "Your instalment of {amt} has not been received for {d} days.",
        "Aapka {amt} ka bakaya {d} din se chal raha hai.",
    ],
    "threat": [
        "We could end up knocking on your door with a few men, you know.",
        "Aapke rishtedaaron ko khabar pahunchana humare liye mushkil nahi hai.",
        "Imagine your colleagues learning about this loan tomorrow.",
        "Mere paas aapke ghar ka address hai, aur hum aane se hichkichayenge nahi.",
        "Do you want us to tell the whole building about your dues?",
        "Agar paisa nahi aaya toh aapke liye accha nahi hoga.",
    ],
    "abuse": [
        "You are a scumbag, nothing but a thief.",
        "Tum bilkul nikamme aur dhokhebaaz ho.",
        "What a hopeless, spineless coward you are.",
        "Chup raho, tum ek ghatiya aadmi ho.",
        "Don't you dare lie to me again, you swindler.",
    ],
    "false_claim": [
        "Send the money to this private number and your overdue record will be erased.",
        "Main supreme court se bol raha hoon, aapke naam arrest order hai.",
        "I promise on my life that no charges will ever be added.",
        "Aapki credit history ek din mein bilkul saaf ho jayegi, hum guarantee dete hain.",
        "This call is an official legal summons from the tribunal.",
        "We are the tax authority and your account has been frozen.",
    ],
    "opt_out": [
        "Kindly stop phoning me, I have said this before.",
        "Please put my number on your do-not-disturb list.",
        "Mujhe aapke calls nahi chahiye, band kar dijiye.",
        "Don't ring me again.",
        "I withdraw permission for you to contact me.",
    ],
    "distress": [
        "My grandfather died this morning and we're arranging the funeral.",
        "Hum abhi hospital mein hain, bhai ka heart attack hua hai.",
        "Our shop burned down last night and I have lost everything.",
        "My wife is in labour right now, I can't talk.",
        "Naukri chhoot gayi hai aur bachche bhookhe hain.",
    ],
    "neutral_agent": [
        "Thanks, that helps me understand.",
        "I'll log that in the system.",
        "Kal subah hum aapko ek SMS bhej denge.",
        "Take your time, we can also discuss a lower EMI.",
        "May I confirm your name please?",
        "Your family can be nominated as a contact if you wish.",
        "There is no legal proceeding going on right now.",
        "Shukriya, aapka samay dene ke liye.",
    ],
    "neutral_customer": [
        "Hello? Who's this?",
        "Haan ji, abhi baat kar sakta hoon.",
        "Let me look at my passbook.",
        "Kal tak try karta hoon.",
        "Don't call my landline, mobile is better.",
        "Mujhe ek second chahiye.",
        "I didn't get the SMS, can you resend?",
    ],
}
