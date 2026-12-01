from app.services.voice.multilingual import detect_intent

test_cases = [
    "mujhe payroll system chahiye",
    "humare paas 100 karmachari hain",
    "Hello, mujhe payroll system chahiye",
    "Yeh bahut mehnga hai, humein discount chahiye",
    "The annual contract costs 50000 per year",
    "Kya aap 20% discount de sakte hain?",
]

for t in test_cases:
    result = detect_intent(t)
    print(repr(t), '->', repr(result))