from app.services.sales.expert_intelligence import ObjectionHandler
handler = ObjectionHandler()
result = handler.handle_objection(
    "The price is too high and I'm not sure if the features justify the cost",
    context={}
)
print("objection_type:", result.objection_type)
print("confidence:", result.confidence)