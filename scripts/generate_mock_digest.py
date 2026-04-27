"""Generate a mock digest with hand-crafted items for layout preview.

Useful before the API key is wired up - lets you eyeball the format,
categories, severity buckets, and tone of "why it matters" / "action".

Run:
    python scripts/generate_mock_digest.py

Outputs:
    samples/sample_digest.html   - the actual rendered email
    samples/SAMPLE_DIGEST.md     - markdown twin (GitHub mobile renders this)
"""
from __future__ import annotations

import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src.digest import _group, _render

WINDOW_HOURS = 24

MOCK_ITEMS = [
    {
        "id": 1,
        "severity": 5,
        "category": "supplier_risk",
        "region": "APAC",
        "title": "AWS confirms 4-hour outage in Singapore ap-southeast-1 region",
        "url": "https://example.com/aws-singapore-outage",
        "source": "BleepingComputer",
        "published_at": "2026-04-27 02:14 UTC",
        "why_it_matters": (
            "AWS Singapore is the primary region for our Murex trading-analytics "
            "workloads in APAC. Confirm that failover to Sydney ran cleanly and "
            "quantify SLA credits before quarter-end."
        ),
        "suggested_action": (
            "Open ticket with AWS TAM; check Murex incident bridge; "
            "brief APAC CIO before 09:00 SGT market open."
        ),
    },
    {
        "id": 2,
        "severity": 5,
        "category": "cyber_vendor",
        "region": "GLOBAL",
        "title": "Okta confirms breach of customer support system, 200+ enterprise tenants exposed",
        "url": "https://example.com/okta-breach",
        "source": "The Register - Security",
        "published_at": "2026-04-26 18:40 UTC",
        "why_it_matters": (
            "Okta is our SSO provider across APAC and ME. Even read-only access "
            "to support tickets can leak session tokens, tenant IDs, and HAR files "
            "containing in-flight authentication data."
        ),
        "suggested_action": (
            "Force admin credential rotation; pull last 90d of Okta admin audit "
            "logs; engage Group CISO and request third-party forensics summary."
        ),
    },
    {
        "id": 3,
        "severity": 4,
        "category": "supplier_risk",
        "region": "APAC",
        "title": "TCS to acquire UK fintech in $2.1B deal, expanding banking practice",
        "url": "https://example.com/tcs-acquisition",
        "source": "Economic Times - Markets",
        "published_at": "2026-04-26 10:05 UTC",
        "why_it_matters": (
            "TCS is our managed-services partner for KYC/AML in 6 APAC markets. "
            "Large M&A typically triggers staffing churn and price renegotiation "
            "within 6-12 months."
        ),
        "suggested_action": (
            "Ask TCS account team for retention plan covering our named delivery "
            "team; flag to next Sourcing Committee."
        ),
    },
    {
        "id": 4,
        "severity": 4,
        "category": "regulation_compliance",
        "region": "ME",
        "title": "SAMA issues binding cyber framework update for outsourced banking services",
        "url": "https://example.com/sama-cyber-update",
        "source": "Arab News - Business",
        "published_at": "2026-04-26 14:22 UTC",
        "why_it_matters": (
            "SAMA's revised framework sets a 90-day compliance window for all "
            "bank outsourcing arrangements in KSA. Affects our Riyadh ops and "
            "any KSA-resident vendor we currently use."
        ),
        "suggested_action": (
            "Map current ME vendor contracts to the new control catalog; brief "
            "KSA Country Manager and Group Compliance."
        ),
    },
    {
        "id": 5,
        "severity": 4,
        "category": "commodities_logistics_fx",
        "region": "ME",
        "title": "Houthi strikes resume; Red Sea container rates jump 35% week-on-week",
        "url": "https://example.com/red-sea-rates",
        "source": "The Loadstar",
        "published_at": "2026-04-25 22:11 UTC",
        "why_it_matters": (
            "Affects pricing on hardware shipments and corporate-travel routing "
            "into ME hubs. Expect 10-15% IT-hardware cost increase for Q3 deliveries "
            "if rates hold for two weeks."
        ),
        "suggested_action": (
            "Re-quote pending Q3 hardware POs; review travel-vendor "
            "force-majeure clauses for ME staff movements."
        ),
    },
    {
        "id": 6,
        "severity": 3,
        "category": "geopolitics_sanctions",
        "region": "APAC",
        "title": "China announces tighter export controls on gallium and germanium effective May 1",
        "url": "https://example.com/china-export-controls",
        "source": "Nikkei Asia",
        "published_at": "2026-04-25 09:30 UTC",
        "why_it_matters": (
            "Indirect cost driver for IT hardware (semiconductor packaging). "
            "Procurement impact is 4-8 weeks out, not immediate."
        ),
        "suggested_action": (
            "Flag for next quarterly hardware sourcing review; no action today."
        ),
    },
    {
        "id": 7,
        "severity": 3,
        "category": "regulation_compliance",
        "region": "EU",
        "title": "EU CSRD scope-3 reporting consultation closes June 12",
        "url": "https://example.com/csrd-scope3",
        "source": "FT Companies",
        "published_at": "2026-04-25 11:18 UTC",
        "why_it_matters": (
            "Will require collecting scope-3 emissions data from all Tier-1 "
            "vendors. Sequence with the EcoVadis renewal cycle to avoid two "
            "vendor data calls within a quarter."
        ),
        "suggested_action": (
            "Forward to Group ESG lead; align timing with EcoVadis renewal."
        ),
    },
    {
        "id": 8,
        "severity": 3,
        "category": "natixis_peers",
        "region": "GLOBAL",
        "title": "BNP Paribas signs 7-year strategic cloud deal with Microsoft Azure",
        "url": "https://example.com/bnp-azure-deal",
        "source": "Reuters Business",
        "published_at": "2026-04-24 16:42 UTC",
        "why_it_matters": (
            "Peer benchmark on cloud commercial structure. Useful reference for "
            "our next AWS / Azure renewal negotiation."
        ),
        "suggested_action": (
            "Request commercial summary via market-intelligence feed."
        ),
    },
    {
        "id": 9,
        "severity": 2,
        "category": "esg_sustainability",
        "region": "APAC",
        "title": "EcoVadis adds new forced-labour indicators for South Asia textile sourcing",
        "url": "https://example.com/ecovadis-forced-labour",
        "source": "Spend Matters",
        "published_at": "2026-04-24 13:20 UTC",
        "why_it_matters": (
            "Affects scoring of our uniform and PPE suppliers in Bangladesh "
            "and Sri Lanka."
        ),
        "suggested_action": (
            "Review at next vendor scorecard cycle; no immediate action."
        ),
    },
    {
        "id": 10,
        "severity": 1,
        "category": "banking_infra",
        "region": "GLOBAL",
        "title": "DTCC launches phase-2 of T+1 settlement enhancements",
        "url": "https://example.com/dtcc-t1-phase2",
        "source": "WSJ Business",
        "published_at": "2026-04-24 08:00 UTC",
        "why_it_matters": (
            "Background context. No direct procurement action; useful for "
            "operations awareness."
        ),
        "suggested_action": "",
    },
]


SEVERITY_LABEL = {5: "SEV 5", 4: "SEV 4", 3: "SEV 3", 2: "SEV 2", 1: "SEV 1", 0: "SEV 0"}


def to_markdown(items: list[dict], subject: str, generated_at: str) -> str:
    lines = [
        f"# Procurement news digest - APAC & Middle East",
        "",
        f"_Mock preview - {generated_at} - {len(items)} items from the last {WINDOW_HOURS}h._",
        "",
        f"**Subject line you would receive:** `{subject}`",
        "",
        "---",
        "",
    ]
    for section in _group(items):
        if not section["items"]:
            continue
        lines.append(f"## {section['heading']} ({len(section['items'])})")
        lines.append("")
        for it in section["items"]:
            lines.append(
                f"### [{SEVERITY_LABEL[it['severity']]}] [{it['title']}]({it['url']})"
            )
            lines.append("")
            meta = [
                f"**Category:** `{it['category']}`",
                f"**Region:** {it['region']}",
                f"**Source:** {it['source']}",
            ]
            if it.get("published_at"):
                meta.append(f"**Published:** {it['published_at']}")
            lines.append(" - ".join(meta))
            lines.append("")
            if it.get("why_it_matters"):
                lines.append(f"**Why it matters:** {it['why_it_matters']}")
                lines.append("")
            if it.get("suggested_action"):
                lines.append(f"**Action:** {it['suggested_action']}")
                lines.append("")
            lines.append("---")
            lines.append("")
    lines.append(
        "_Generated by `scripts/generate_mock_digest.py`. "
        "Tune categories in `config/keywords.yml`, suppliers in `config/suppliers.yml`._"
    )
    return "\n".join(lines)


def main() -> int:
    samples_dir = ROOT / "samples"
    samples_dir.mkdir(exist_ok=True)

    subject, html, _text = _render(MOCK_ITEMS, WINDOW_HOURS)
    generated_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

    html_path = samples_dir / "sample_digest.html"
    md_path = samples_dir / "SAMPLE_DIGEST.md"
    html_path.write_text(html, encoding="utf-8")
    md_path.write_text(to_markdown(MOCK_ITEMS, subject, generated_at), encoding="utf-8")

    print(f"Wrote {html_path}")
    print(f"Wrote {md_path}")
    print(f"Subject: {subject}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
