from app.services.sales.expert_intelligence import ObjectionHandler
handler = ObjectionHandler()
result = handler.handle_objection(
    "I'm not interested in your services at this time",
    context={}
)
print("objection_type:", result.objection_type)
print("confidence:", result.confidence)
print("response:", result.response[:100])