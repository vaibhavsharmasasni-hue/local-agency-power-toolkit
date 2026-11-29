text = "Namaste, Mujipirul system Shahi Ghi"
t = text.lower()
negation_words = [
    "not", "no", "nahi", "नहीं", "मत", "mat", "ना", "na",
    "don't", "do not", "cannot", "can't", "won't", "will not",
    "refuse", "refusal", "mna kar", "मना करना", "inkaar", "इंकार",
    "uninterested", "not interested", "nahi chahiye", "नहीं चाहिए",
    "mat karo", "मत करो", "na karo", "ना करो",
]
for w in negation_words:
    if w in t:
        print(f'Found negation word: {repr(w)}')
print(f'Full text lowercase: {repr(t)}')