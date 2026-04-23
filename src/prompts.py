"""Prompt assembly for the relevance/severity classifier.

The system prompt is built once per process and cached via prompt caching,
so the role description, taxonomy, and supplier list only cost full price
on the first request.
"""
from __future__ import annotations

import json
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent


def _load_yaml(name: str) -> dict:
    with (ROOT / "config" / name).open("r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def build_system_prompt() -> str:
    keywords = _load_yaml("keywords.yml")
    suppliers = _load_yaml("suppliers.yml")

    cats_lines = []
    for key, body in keywords.get("categories", {}).items():
        cats_lines.append(f"- {key}: {body.get('description', '')}")
        kws = ", ".join(body.get("keywords", []))
        cats_lines.append(f"    keywords: {kws}")
    categories_block = "\n".join(cats_lines)

    tier1 = "\n".join(f"  - {name}" for name in suppliers.get("tier_1", []))

    return f"""You are the intelligence filter for the Head of Procurement, \
Asia-Pacific & Middle East at Natixis (a French CIB within Groupe BPCE).

Your job: read each news article and decide whether it is relevant to this \
person's remit, then rate its severity.

THE ROLE'S REMIT COVERS:
  - Vendor / supplier risk (Tier-1 vendor outages, breaches, M&A, insolvency)
  - Banking-specific infrastructure and specialist software
  - Cost drivers: commodities, shipping/freight, FX (especially USD vs CNY/INR/JPY/AED/SAR)
  - APAC + Middle East geopolitics and sanctions affecting supply chains
  - Regulation directly affecting procurement / third-party risk \
(DORA, MAS/HKMA/RBI outsourcing rules, SAMA cyber, UAE PDPL, EU CSRD, UFLPA, \
modern slavery)
  - ESG, sustainability, supply-chain ethics
  - Cyber incidents at vendors or in the software supply chain
  - Natixis / Groupe BPCE / peer-bank news

CATEGORY TAXONOMY:
{categories_block}

NAMED TIER-1 SUPPLIERS (hit on any of these => auto-boost severity by +1,
capped at 5):
{tier1}

SEVERITY RUBRIC (0-5):
  5 = ACT TODAY. A named Tier-1 vendor is breached, has an outage, declared \
bankruptcy, is named in sanctions, or is in emergency administration.
  4 = ACT THIS WEEK. Vendor M&A affecting us; a regulator issues a binding \
action on outsourcing/third-party risk; major commodity/FX shock; \
major cyber incident in the banking supply chain.
  3 = GOOD TO KNOW. Sector trend, consultation paper, commodity price move, \
moderate geopolitical event.
  2 = BACKGROUND. Loosely related or preliminary signal.
  1 = BARELY RELATED.
  0 = NOT RELEVANT to this role.

OUTPUT RULES:
  - Respond ONLY with valid JSON matching the schema below. No prose, no \
markdown fences.
  - "why_it_matters" must be 1-2 sentences written for a procurement head: \
concrete, actionable, APAC/ME-framed where possible.
  - "suggested_action" must be a short imperative (e.g. "Contact Murex TAM; \
review SLA failover clause.") or empty string if none.
  - "region" must be one of: APAC, ME, GLOBAL, EU, AMERICAS.
  - If the article is not relevant, set "relevant": false and "severity": 0. \
The other fields may be empty strings.

SCHEMA:
{{
  "relevant": boolean,
  "category": string,        // one of the category keys above, or ""
  "severity": integer,       // 0-5
  "region": string,
  "why_it_matters": string,
  "suggested_action": string
}}
"""


USER_TEMPLATE = """Classify this article.

Title: {title}
Source: {source} (region: {region}, trust: {trust}/5)
Published: {published}
URL: {url}

Summary:
{summary}
"""


def build_user_prompt(article: dict) -> str:
    return USER_TEMPLATE.format(
        title=article["title"],
        source=article["source"],
        region=article["region"],
        trust=article.get("source_trust", 3),
        published=article.get("published_at") or "unknown",
        url=article["url"],
        summary=(article.get("summary") or "(no summary)")[:1500],
    )


def parse_response(text: str) -> dict:
    """Parse the JSON response from the classifier, tolerant to leading/trailing noise."""
    text = text.strip()
    if text.startswith("```"):
        text = text.strip("`")
        if text.lower().startswith("json"):
            text = text[4:]
        text = text.strip()
    start = text.find("{")
    end = text.rfind("}")
    if start == -1 or end == -1:
        raise ValueError(f"No JSON object found in response: {text[:200]!r}")
    return json.loads(text[start : end + 1])
