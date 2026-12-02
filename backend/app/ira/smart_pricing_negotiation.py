def calculate_price(service_type, base_price, discount, tenant_id):
    """Calculate price with discount validation."""
    if discount > 0.25:
        return {"approved": False, "reason": "Discount exceeds maximum allowed (25%)", "final_price": base_price, "tenant_id": tenant_id}
    
    discount_amount = base_price * discount
    final_price = base_price - discount_amount
    return {"approved": True, "final_price": final_price, "discount_applied": discount, "tenant_id": tenant_id}

def calculate_negotiation_range(base_price, min_price, max_price, tenant_id):
    """Calculate negotiation range."""
    if base_price < min_price or base_price > max_price:
        return {"valid": False, "reason": "Base price outside allowed range", "tenant_id": tenant_id}
    
    return {
        "min_price": min_price,
        "max_price": max_price,
        "recommended_price": base_price,
        "margin": (base_price - min_price) / base_price if base_price > 0 else 0,
        "tenant_id": tenant_id
    }

def get_discount_approval(discount, threshold=0.25):
    """Check if discount is within approved limits."""
    if discount <= 0.1:
        return {"approved": True, "auto_approved": True}
    elif discount <= 0.25:
        return {"approved": True, "auto_approved": False, "requires_approval": True}
    else:
        return {"approved": False, "reason": "Exceeds maximum discount threshold"}

def calculate_margin(price, cost):
    """Calculate profit margin."""
    if price <= 0:
        return {"margin": 0.0, "profit": 0}
    profit = price - cost
    margin = profit / price
    return {"margin": margin, "profit": profit}

def calculate_payment_terms(total_amount, payment_schedule):
    """Calculate payment schedule."""
    return {"payment_schedule": payment_schedule, "total": sum(p.get("amount", 0) for p in payment_schedule)}

def get_negotiation_history(tenant_id):
    return {"negotiations": [], "total_count": 0, "tenant_id": tenant_id}