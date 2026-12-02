def get_battle_cards_for_customer(preferences, history, tenant_id):
    return {"battle_cards": [], "preferences": preferences, "history": history, "confidence": 0.5, "tenant_id": tenant_id}

def get_battle_cards_for_scenario(scenario_type, tenant_id):
    return {"battle_cards": [], "total_count": 1, "tenant_id": tenant_id}

def get_battle_cards_for_intent(intent_type, tenant_id):
    return {"battle_cards": [], "intent_type": intent_type, "tenant_id": tenant_id}

def get_battle_cards_for_deal(deal_id, reason, tenant_id):
    return {"battle_cards": [], "deal_id": deal_id, "reason": reason, "confidence": 0.5, "tenant_id": tenant_id}

def get_battle_cards_for_successful_deal(deal_id, outcome, tenant_id):
    return {"battle_cards": [], "deal_id": deal_id, "outcome": outcome, "confidence": 0.9, "tenant_id": tenant_id}