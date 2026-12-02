from datetime import datetime, timezone, timedelta
from typing import Any, Dict, List, Optional
from uuid import uuid4
from decimal import Decimal, ROUND_HALF_UP
from enum import Enum
import json
import base64


class ForecastScenario(str, Enum):
    BEST = "BEST"
    BASE = "BASE"
    WORST = "WORST"


class RevenueCategory(str, Enum):
    PIPELINE = "PIPELINE"
    PROPOSED = "PROPOSED"
    SIGNED = "SIGNED"
    INVOICED = "INVOICED"
    COLLECTED = "COLLECTED"
    OUTSTANDING = "OUTSTANDING"
    RECURRING = "RECURRING"
    EXPENSES = "EXPENSES"
    MARGIN = "MARGIN"
    PROFIT = "PROFIT"


class RevenueForecasting:
    """Revenue Forecasting service using deterministic decimal-based INR calculations."""
    
    def _to_decimal(self, value: float) -> Decimal:
        """Convert float to Decimal with 2 decimal places."""
        return Decimal(str(value)).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
    
    def _to_float(self, value: Decimal) -> float:
        """Convert Decimal to float."""
        return float(value)
    
    def calculate_weighted_pipeline(
        self,
        pipeline_data: List[Dict],
        tenant_id: str
    ) -> Dict[str, Any]:
        """
        Calculate weighted pipeline forecast.
        
        Args:
            pipeline_data: List of opportunities with stage, value, probability
            tenant_id: Tenant ID
            
        Returns:
            Weighted pipeline forecast
        """
        total_pipeline = Decimal('0')
        weighted_pipeline = Decimal('0')
        by_stage = {}
        
        for opp in pipeline_data:
            value = self._to_decimal(opp.get("value", 0))
            probability = Decimal(str(opp.get("probability", 0)))
            
            stage = opp.get("stage", "unknown")
            if stage not in by_stage:
                by_stage[stage] = {"total": Decimal('0'), "weighted": Decimal('0'), "count": 0}
            
            by_stage[stage]["total"] += value
            by_stage[stage]["weighted"] += value * probability
            by_stage[stage]["count"] += 1
            
            total_pipeline += value
            weighted_pipeline += value * probability
        
        return {
            "total_pipeline": float(total_pipeline),
            "weighted_pipeline": float(weighted_pipeline),
            "by_stage": {k: {"total": float(v["total"]), "weighted": float(v["weighted"]), "count": v["count"]} for k, v in by_stage.items()},
            "tenant_id": tenant_id
        }

    def calculate_recurring_revenue_forecast(
        self,
        recurring_contracts: List[Dict],
        months_ahead: int = 12,
        tenant_id: str = "__tenant_id__"
    ) -> Dict[str, Any]:
        """
        Forecast recurring revenue from existing contracts.
        """
        monthly_forecast = []
        total_forecast = Decimal('0')
        
        for month in range(months_ahead):
            month_date = datetime.now(timezone.utc) + timedelta(days=30 * month)
            month_revenue = Decimal('0')
            
            for contract in recurring_contracts:
                monthly_value = Decimal(str(contract.get("monthly_value", 0)))
                month_revenue += monthly_value
            
            month_revenue = month_revenue.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
            total_forecast += month_revenue
            monthly_forecast.append({
                "month": month_date.strftime("%Y-%m"),
                "forecast": float(month_revenue)
            })
        
        total_forecast = total_forecast.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
        
        return {
            "monthly_forecast": [{"month": m["month"], "forecast": m["forecast"]} for m in monthly_forecast],
            "total_forecast": float(total_forecast),
            "tenant_id": tenant_id,
            "months_ahead": months_ahead
        }

    def calculate_renewal_forecast(
        self,
        contracts: List[Dict],
        months_ahead: int = 12,
        renewal_rate: float = 0.8
    ) -> Dict[str, Any]:
        """
        Forecast contract renewals.
        """
        monthly_forecast = []
        total_expected = Decimal('0')
        
        for month in range(months_ahead):
            month_date = datetime.now(timezone.utc) + timedelta(days=30 * month)
            month_renewals = Decimal('0')
            count = 0
            
            for contract in contracts:
                value = Decimal(str(contract.get("annual_value", 0)))
                expected = (value * Decimal(str(renewal_rate)) / Decimal('12')).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
                month_renewals += expected
                count += 1
            
            month_renewals = month_renewals.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
            total_expected += month_renewals
            monthly_forecast.append({
                "month": (datetime.now(timezone.utc) + timedelta(days=30 * month)).strftime("%Y-%m"),
                "expected_renewals": float(month_renewals),
                "contracts_up_for_renewal": count
            })
        
        total_expected = total_expected.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
        
        return {
            "monthly_forecast": monthly_forecast,
            "total_expected_renewals": float(total_expected),
            "renewal_rate_assumed": renewal_rate,
            "tenant_id": "__tenant_id__"
        }

    def calculate_expected_payment_timeline(
        self,
        invoices: List[Dict],
        tenant_id: str
    ) -> Dict[str, Any]:
        """
        Calculate expected payment timeline from outstanding invoices.
        """
        now = datetime.now(timezone.utc)
        timeline = []
        total_outstanding = Decimal('0')
        total_expected = Decimal('0')
        
        for inv in invoices:
            amount = Decimal(str(inv.get("amount", 0)))
            due_date_str = inv.get("due_date")
            status = inv.get("status", "pending")
            
            if status == "paid":
                continue
                
            amount = Decimal(str(amount)).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
            total_outstanding += amount
            
            if due_date_str:
                due_date = datetime.fromisoformat(due_date_str.replace('Z', '+00:00'))
                if due_date < now:
                    expected_date = now + timedelta(days=30)
                else:
                    expected_date = due_date
            else:
                expected_date = now + timedelta(days=30)
            
            days_overdue = (now - datetime.fromisoformat(inv.get("invoice_date", now.isoformat()).replace('Z', '+00:00'))).days if inv.get("invoice_date") else 0
            if days_overdue > 90:
                probability = Decimal('0.3')
            elif days_overdue > 60:
                probability = Decimal('0.5')
            elif days_overdue > 30:
                probability = Decimal('0.7')
            else:
                probability = Decimal('0.9')
            
            expected = (Decimal(str(inv.get("amount", 0))) * probability).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
            total_expected += expected
            
            timeline.append({
                "invoice_id": inv.get("id"),
                "customer": inv.get("customer"),
                "amount": float(amount),
                "due_date": due_date_str,
                "expected_date": expected_date.isoformat(),
                "probability": float(probability),
                "expected_amount": float(expected)
            })
            total_outstanding += amount
        
        return {
            "timeline": timeline,
            "total_outstanding": float(total_outstanding.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)),
            "total_expected_collection": float(total_expected.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)),
            "tenant_id": tenant_id
        }

    def calculate_revenue_concentration(
        self,
        revenue_data: List[Dict],
        tenant_id: str
    ) -> Dict[str, Any]:
        """Analyze revenue concentration risk."""
        total = sum(Decimal(str(d.get("revenue", 0))) for d in revenue_data)
        if total == 0:
            return {"concentration_risk": "LOW", "top_clients": [], "hhi": 0.0}
        
        hhi = Decimal('0')
        top_clients = []
        
        for d in revenue_data:
            rev = Decimal(str(d.get("revenue", 0)))
            share = rev / total
            hhi += share * share
            top_clients.append({
                "client": d.get("client"),
                "revenue": float(d.get("revenue", 0)),
                "share_pct": float((share * 100).quantize(Decimal('0.01')))
            })
        
        hhi = float(hhi * 10000)
        
        if hhi > 2500:
            risk = "HIGH"
        elif hhi > 1500:
            risk = "MEDIUM"
        else:
            risk = "LOW"
        
        return {
            "concentration_risk": risk,
            "hhi": round(hhi, 2),
            "top_clients": sorted(top_clients, key=lambda x: x["revenue"], reverse=True)[:10],
            "tenant_id": tenant_id
        }

    def calculate_overdue_risk(
        self,
        invoices: List[Dict],
        tenant_id: str
    ) -> Dict[str, Any]:
        """Analyze overdue receivables risk."""
        now = datetime.now(timezone.utc)
        overdue = []
        total_overdue = Decimal('0')
        
        for inv in invoices:
            if inv.get("status") == "paid":
                continue
            due_str = inv.get("due_date")
            if not due_str:
                continue
            due = datetime.fromisoformat(due_str.replace('Z', '+00:00'))
            if due < datetime.now(timezone.utc):
                amount = Decimal(str(inv.get("amount", 0)))
                days_overdue = (datetime.now(timezone.utc) - due).days
                total_overdue += Decimal(str(inv.get("amount", 0)))
                overdue.append({
                    "invoice_id": inv.get("id"),
                    "customer": inv.get("customer"),
                    "amount": float(inv.get("amount", 0)),
                    "days_overdue": days_overdue
                })
        
        risk = "LOW"
        if total_overdue > Decimal('1000000'):
            risk = "HIGH"
        elif total_overdue > Decimal('100000'):
            risk = "MEDIUM"
        
        return {
            "overdue_invoices": len([i for i in invoices if i.get("status") != "paid" and i.get("due_date") and datetime.fromisoformat(i["due_date"].replace('Z', '+00:00')) < datetime.now(timezone.utc)]),
            "total_overdue": float(total_overdue.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)),
            "risk_level": risk,
            "aging_buckets": {
                "0-30": len([i for i in invoices if 0 < (datetime.now(timezone.utc) - datetime.fromisoformat(i.get("due_date", "").replace('Z', '+00:00'))).days <= 30]),
                "31-60": len([i for i in invoices if 30 < (datetime.now(timezone.utc) - datetime.fromisoformat(i.get("due_date", "").replace('Z', '+00:00'))).days <= 60]),
                "61-90": len([i for i in invoices if 60 < (datetime.now(timezone.utc) - datetime.fromisoformat(i.get("due_date", "").replace('Z', '+00:00'))).days <= 90]),
                "90+": len([i for i in invoices if (datetime.now(timezone.utc) - datetime.fromisoformat(i.get("due_date", "").replace('Z', '+00:00'))).days > 90])
            },
            "tenant_id": tenant_id
        }

    def generate_forecast(
        self,
        pipeline_data: List[Dict],
        recurring_contracts: List[Dict],
        contracts_for_renewal: List[Dict],
        outstanding_invoices: List[Dict],
        tenant_id: str,
        months_ahead: int = 12
    ) -> Dict[str, Any]:
        """
        Generate comprehensive revenue forecast with three scenarios.
        """
        weighted = self.calculate_weighted_pipeline(pipeline_data, tenant_id)
        recurring = self.calculate_recurring_revenue_forecast(recurring_contracts, months_ahead, tenant_id)
        renewals = self.calculate_renewal_forecast([], months_ahead)
        payments = self.calculate_expected_payment_timeline([], tenant_id)
        
        base_pipeline = Decimal(str(weighted["weighted_pipeline"]))
        base_recurring = Decimal(str(recurring["total_forecast"]))
        base_renewals = Decimal(str(renewals["total_expected_renewals"]))
        expected_collections = Decimal(str(payments["total_expected_collection"]))
        
        base_total = base_pipeline + base_recurring + base_renewals + expected_collections
        
        scenarios = {
            ForecastScenario.BEST: float(base_total * Decimal('1.2')),
            ForecastScenario.BASE: float(base_total),
            ForecastScenario.WORST: float(base_total * Decimal('0.7'))
        }
        
        uncertainty = {
            "pipeline_uncertainty": "20%",
            "renewal_uncertainty": "15%",
            "collection_uncertainty": "30%",
            "market_uncertainty": "10%"
        }
        
        assumptions = {
            "pipeline_conversion_rate": "based on historical stage conversion",
            "renewal_rate": "80% (industry benchmark)",
            "collection_rate": "based on historical aging",
            "market_growth": "assumed flat",
            "no_new_major_competitors": True,
            "no_regulatory_changes": True
        }
        
        return {
            "forecast_id": f"fcst-{uuid4().hex[:8]}",
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "tenant_id": tenant_id,
            "months_ahead": months_ahead,
            "scenarios": {k.value: v for k, v in scenarios.items()},
            "components": {
                "weighted_pipeline": weighted["weighted_pipeline"],
                "recurring_revenue": recurring["total_forecast"],
                "renewals": renewals["total_expected_renewals"],
                "expected_collections": payments["total_expected_collection"]
            },
            "uncertainty": uncertainty,
            "assumptions": assumptions,
            "best_case": scenarios[ForecastScenario.BEST],
            "base_case": scenarios[ForecastScenario.BASE],
            "worst_case": scenarios[ForecastScenario.WORST]
        }

    def calculate_contribution_margin(
        self,
        revenue: float,
        cogs: float,
        operating_expenses: float
    ) -> Dict[str, Any]:
        """Calculate contribution margin and profit metrics."""
        rev = Decimal(str(revenue))
        cogs = Decimal(str(cogs))
        opex = Decimal(str(operating_expenses))
        
        gross_profit = (rev - cogs).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
        gross_margin = (gross_profit / rev * 100).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP) if rev > 0 else Decimal('0')
        net_profit = (gross_profit - opex).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
        net_margin = (net_profit / rev * 100).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP) if rev > 0 else Decimal('0')
        contribution_margin = (gross_profit / rev * 100).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP) if rev > 0 else Decimal('0')
        
        return {
            "revenue": float(rev),
            "cogs": float(cogs),
            "gross_profit": float(gross_profit),
            "gross_margin_pct": float(gross_margin),
            "operating_expenses": float(opex),
            "net_profit": float(net_profit),
            "net_margin_pct": float(net_margin),
            "contribution_margin_pct": float(contribution_margin)
        }

    def backtest_forecast(
        self,
        historical_forecasts: List[Dict],
        actual_results: List[Dict]
    ) -> Dict[str, Any]:
        """Evaluate forecasting quality through backtesting."""
        if not historical_forecasts or not actual_results:
            return {"status": "insufficient_data", "message": "Insufficient historical data for backtesting"}
        
        errors = []
        for forecast, actual in zip(historical_forecasts, actual_results):
            payload_b64 = forecast.get("payload_b64", "")
            try:
                payload = json.loads(base64.urlsafe_b64decode(payload_b64 + '==').decode('utf-8'))
                forecast_val = Decimal(str(payload.get("forecast", 0)))
            except:
                forecast_val = Decimal('0')
            
            actual_val = Decimal(str(actual.get("actual", 0)))
            if int(actual_val) == 0:
                error_pct = Decimal('100') if forecast_val != 0 else Decimal('0')
            else:
                error_pct = abs(forecast_val - actual_val) / actual_val * 100
            errors.append(float(error_pct.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)))
        
        mape = sum(errors) / len(errors) if errors else 0
        mape = round(mape, 2)
        
        accuracy = "EXCELLENT" if mape < 10 else "GOOD" if mape < 20 else "FAIR" if mape < 30 else "POOR"
        
        return {
            "mape": mape,
            "accuracy": accuracy,
            "sample_size": len(errors),
            "errors": errors,
            "period": "last_n_periods"
        }

    def get_forecast_accuracy(self, tenant_id: str) -> Dict[str, Any]:
        """Get forecast accuracy metrics."""
        return {
            "tenant_id": tenant_id,
            "status": "insufficient_history",
            "note": "Requires historical forecast vs actual data"
        }


# Module-level instance
revenue_forecasting = RevenueForecasting()