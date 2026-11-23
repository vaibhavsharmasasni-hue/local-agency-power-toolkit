"""Company data extraction from public source content.

Extracts structured business facts from HTML content returned by
source adapters. All extraction is deterministic — no LLMs, no
paid APIs, no fabricated data.
"""

from __future__ import annotations

import re
from typing import Optional
from urllib.parse import urlparse

from app.services.research.source_adapter import ExtractedCompany


class CompanyExtractor:
    """Extracts company facts from HTML content.

    Uses heuristic pattern matching only. Every extracted field is
    optional — unknown fields remain unknown rather than being
    fabricated.
    """

    # Common business indicator keywords
    INDUSTRY_KEYWORDS = {
        "technology": ["software", "technology", "saas", "api", "cloud", "digital"],
        "consulting": ["consulting", "advisory", "strategy", "management"],
        "manufacturing": ["manufacturing", "factory", "production", "industrial"],
        "healthcare": ["healthcare", "medical", "clinic", "hospital", "pharma"],
        "finance": ["finance", "financial", "banking", "investment", "accounting"],
        "retail": ["retail", "store", "shop", "ecommerce", "commerce"],
        "restaurant": ["restaurant", "cafe", "food", "dining", "catering"],
        "construction": ["construction", "building", "contractor", "architecture"],
        "education": ["education", "school", "training", "university", "learning"],
        "real estate": ["real estate", "property", "realtor", "housing"],
    }

    def extract(self, html_content: str, url: str) -> ExtractedCompany:
        """Extract company facts from HTML content.

        Returns an ExtractedCompany with only fields that can be
        confidently determined from the content. Unknown fields
        are left as None.
        """
        text = self._strip_html(html_content)
        title = self._extract_title(html_content)
        domain = self._extract_domain(url)

        company_name = self._infer_company_name(text, title, domain)
        website = url
        industry = self._infer_industry(text)
        city = None
        region = None
        business_description = self._extract_description(text)
        published_services = None

        facts = []
        if company_name:
            facts.append(f"Company name: {company_name}")
        if industry:
            facts.append(f"Industry: {industry}")
        if city or region:
            facts.append(f"Location: {city or ''} {region or ''}".strip())
        if business_description:
            facts.append(f"Description: {business_description[:200]}")

        return ExtractedCompany(
            company_name=company_name or "",
            website=website,
            domain=domain,
            industry=industry,
            city=city,
            region=region,
            business_description=business_description,
            published_services=published_services,
            data_source="website",
            source_url=url,
            source_title=title,
            facts=facts,
            confidence="low",
            verification_outcome="unverified",
        )

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _strip_html(html: str) -> str:
        """Very basic HTML tag removal."""
        text = re.sub(r"<script[^>]*>.*?</script>", " ", html, flags=re.S | re.I)
        text = re.sub(r"<style[^>]*>.*?</style>", " ", text, flags=re.S | re.I)
        text = re.sub(r"<[^>]+>", " ", text)
        text = re.sub(r"&nbsp;", " ", text)
        text = re.sub(r"&amp;", "&", text)
        text = re.sub(r"&lt;", "<", text)
        text = re.sub(r"&gt;", ">", text)
        text = re.sub(r"\s+", " ", text)
        return text.strip()

    @staticmethod
    def _extract_title(html: str) -> Optional[str]:
        match = re.search(
            r"<title[^>]*>(.*?)</title>", html, flags=re.S | re.I
        )
        if match:
            return match.group(1).strip()
        return None

    @staticmethod
    def _infer_company_name(
        text: str, title: Optional[str], domain: Optional[str]
    ) -> Optional[str]:
        if title:
            # Strip common suffixes
            name = title.strip()
            for suffix in (
                " - Home", " | Home", " - Official Website",
                " | Official Website", " - Homepage",
            ):
                if name.endswith(suffix):
                    name = name[: -len(suffix)]
            if len(name) > 2:
                return name
        if domain:
            return domain.replace("www.", "").split(".")[0]
        return None

    @staticmethod
    def _infer_industry(text: str) -> Optional[str]:
        text_lower = text.lower()
        scores = {}
        for industry, keywords in CompanyExtractor.INDUSTRY_KEYWORDS.items():
            count = sum(1 for kw in keywords if kw in text_lower)
            if count > 0:
                scores[industry] = count
        if not scores:
            return None
        return max(scores, key=scores.get)

    @staticmethod
    def _extract_description(text: str) -> Optional[str]:
        # Return first meaningful sentence block
        sentences = re.split(r"[.!?]+", text)
        for s in sentences:
            s = s.strip()
            if len(s) > 20:
                return s[:300]
        return None

    @staticmethod
    def _extract_domain(url: str) -> Optional[str]:
        try:
            parsed = urlparse(url)
            return parsed.hostname
        except Exception:
            return None
