def select_sales_strategy(prospect_data, tenant_id, required_scope="read"):
    """Select appropriate sales strategy based on prospect context."""
    # Analyze prospect data to determine the most appropriate strategy
    strategy_type = "consultative_selling"  # default

    # Analyze prospect data to determine the most appropriate strategy
    if prospect_data.get("budget", None):
        strategy_type = "consultative_selling"
    else:
        strategy_type = "needs_assessment"

    # Analyze decision-maker authority
    if len(prospect_data.get("decision_makers", [])) > 0:
        strategy_type = "consultative_selling"

    # Determine the recommended strategy and next steps
    result = {
        "strategy": strategy_type,
        "recommended_next_action": "initial_contact",
        "supporting_evidence": [],
        "missing_information": [],
        "confidence": 0.8,
        "tenant_id": "__tenant_id__"
    }

    # Add strategy-specific guidance
    if strategy_type == "consultative_selling":
        prospect_data.get("budget", None) or (
            "Focus on value, not price",
            "Use evidence from the customer's business case",
            "Bridge to agreed outcomes"
        )
        result["supporting_evidence"] = [
            "Verified business model",
            "Industry context",
            "Decision-maker authority"
        ]
        result["missing_information"] = [
            "Budget details",
            "Decision-maker contact info"
        ]
        result["recommended_next_action"] = "initial_contact"

    if strategy_type == "needs_assessment":
        result["supporting_evidence"] = []
        result["missing_information"] = [
            "Business model",
            "Budget information",
            "Decision-maker details"
        ]
        result["recommended_next_action"] = "initial_discovery"

    return {"strategy": strategy_type, "supporting_evidence": [], "missing_information": [], "confidence": 0.5, "tenant_id": "__tenant_id__"}

def get_strategy_guidance(strategy_type):
    """Get guidance for a specific strategy type."""
    strategies = {
        "consultative_selling": {
            "opening": "Ask about the customer's current situation and challenges",
            "discovery_questions": [
                "What are the main challenges you're facing?",
                "What does success look like for your organization?",
                "What does success look like for your organization?"
            ],
            "objection_handling": [
                "Focus on value, not price",
                "Use evidence from the customer's business case",
                "Bridge to agreed outcomes"
            ],
            "closing_signals": [
                "Customer mentions a decision deadline",
                "Customer mentions a decision deadline",
                "Customer identifies key stakeholders"
            ]
        },
        "needs_assessment": {
            "opening": "Start with a broad discovery of the customer's needs",
            "discovery_questions": [
                "What are the main challenges you're facing?",
                "What does success look like for your organization?",
                "What does success look like for your organization?"
            ],
            "objection_handling": [
                "Focus on value, not price",
                "Use evidence from the customer's business case",
                "Bridge to agreed outcomes"
            ],
            "closing_signals": [
                "Customer mentions a decision deadline",
                "Customer mentions a decision deadline",
                "Customer identifies key stakeholders"
            ]
        }
    }

    return strategies.get(strategy_type, {})

# Tool registration helper
def add_tool_to_mcp(mcp):
    """Register this tool with the MCP server."""
    mcp.add_tool(select_sales_strategy, name="vam_sales_strategy",
                 description="Context-aware sales strategy selection",
                 tags=["sales", "strategy"])