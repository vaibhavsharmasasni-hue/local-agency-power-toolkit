from app.services.sales.expert_intelligence import ObjectionHandler
import re
handler = ObjectionHandler()
text = "The price is too high and I'm not sure if the features justify the cost"
text_lower = text.lower()
for obj_type, patterns in handler.OBJECTION_KEYWORDS.items():
    for pattern in patterns:
        if re.search(pattern, text_lower):
            print(f'{obj_type}: matches {pattern}')