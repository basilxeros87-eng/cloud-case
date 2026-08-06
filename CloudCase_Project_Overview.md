# CloudCase — Project Overview

Master reference for the CloudCase concept, decisions, and current build state. Other files in this folder (the methodology doc, the `cloudcase_engine` code folder) are the detailed, working artifacts this document ties together.

## Positioning

**CloudCase is the independent, open-source second opinion on cloud cost claims — it audits the assumptions that vendor tools omit or bury, with SQL Server licensing as the highest-dollar proof point.**

CloudCase is not a migration platform, a TCO calculator, or a FinOps dashboard. It takes a cloud cost claim — a migration business case, a vendor proposal, a savings estimate — and independently validates it by recalculating the numbers, filling the gaps the vendor tools leave, and showing exactly where the real figure differs from the claimed one.

The problem is structural: AWS Migration Evaluator and Azure Migrate, the free tools that generate most cloud migration business cases, omit entire cost categories by design. They assume discounts (Reserved Instances, Azure Hybrid Benefit) that fewer than half of organizations actually use. They bury licensing assumptions in default calculations rather than surfacing them as contestable lines. No existing tool — FinOps platform, SAM product, or vendor calculator — independently audits someone else's business case for these gaps. CloudCase does.

### The Five Specific Gaps CloudCase Fills

Vendor tools don't just "leave things out" generically — they omit five specific, validated cost categories:

1. **Migration labor** — Azure Migrate's calculation logic has zero line item for one-time migration labor ([Microsoft Learn](https://learn.microsoft.com/en-us/azure/migrate/concepts-business-case-calculation?view=migrate)). CloudCase estimates it from benchmark data and flags it as a missing cost.
2. **Dual-running/bubble costs** — The overlap period where both old and new infrastructure run concurrently is never accounted for in vendor business cases.
3. **Egress pricing** — Vendor tools use flat estimates. CloudCase calculates region-accurate data transfer costs across AWS, Azure (3 zones), and GCP.
4. **Uncontracted discounts** — Vendor tools assume Reserved Instance/Savings Plan discounts (up to 72% for Azure 3yr) that the customer hasn't actually purchased. CloudCase only counts a discount if it's contractually confirmed.
5. **SQL Server licensing errors** — Azure Migrate silently applies Azure Hybrid Benefit by default; AWS Migration Evaluator buries the BYOL vs License Included assumption behind a "requires active Software Assurance" note. CloudCase validates AHB eligibility, BYOL vs LI cost impact, dual-use rights timing, and SA status.

These aren't packaging claims — they're the core product. Each gap is a specific, checkable line item where the vendor's number differs from reality.

## Who It's For

CloudCase serves the professionals who already review cloud cost claims for a living:

- **MSPs and cloud advisers** doing client assessments, migration reviews, and ongoing cost optimization
- **FinOps consultants** performing cost assessments ($15k–$75k per engagement at $150–$400/hr)
- **Fractional CTOs** reviewing cloud decisions for non-technical founders and boards ($150–$500/hr)
- **Technology due-diligence advisers** validating cloud cost claims during M&A ($15k–$500k per engagement)
- **PE tech operating partners** assessing portfolio company cloud spend

CloudCase gives these professionals a faster, more rigorous tool — not a replacement for their judgment. The tool provides the calculation, the evidence trail, and the formatted report. Every number traces to either a customer-supplied input, a cited primary source, or an explicitly labeled assumption. Unknowns stay visibly unknown, never silently defaulted.

## Business Model

### Current Plan: Open-Source Engine + Per-Report Hosted Page

**The engine is open-source on GitHub. The hosted page is a simple upload-and-pay flow. No subscription infrastructure, no user accounts, no dashboard.**

| Layer | Price | What it is | Status |
|---|---|---|---|
| Open-source engine (GitHub) | Free | Full calculation engine, CLI, all rules and pricing data, 26 tests. Anyone can inspect the math, run it locally, verify the calculations. | Ready to push |
| Hosted page | Per-report fee | A single web page: upload a proposal JSON or SQL Server inventory CSV, pay via Stripe Checkout, receive a formatted PDF report. No login, no accounts. Server runs the existing Python engine and returns the output. | Not yet built |
| LLC + ToS + E&O insurance | Business expense | Legal wrapper required before taking payment. LLC separates personal from business liability. ToS limits liability. Errors-and-omissions insurance covers actual errors. | Required before hosted page goes live |

The open-source repo is the trust mechanism. The hosted page is the convenience layer. The same engine powers both — someone can run it locally for free, or pay for the convenience of a web interface and a formatted PDF.

This mirrors the model used by Infracost (open-source CLI, paid CI integration) and Prowler (open-source CLI, $99/mo hosted platform). The key difference: CloudCase starts simpler — a single hosted page with per-report payment, not a full subscription platform.

### Why Per-Report, Not Subscription (For Now)

A migration proposal audit is episodic — triggered by a specific event (a vendor hands someone a business case). An MSP might do 2–10 migration assessments per year. No one pays a monthly subscription for something they use twice a year.

A subscription model requires a recurring use case. The strongest candidate is **SQL Server license assurance** — ongoing validation of SQL Server licensing position ahead of Microsoft EA true-ups (which are annual, but the preparation is continuous). This is a deferred possibility, not the current plan. It only becomes viable if the GitHub release generates interest in the SQL licensing module specifically.

**The subscription is deferred, not abandoned.** If the open-source release validates that advisers and MSPs want ongoing SQL Server license tracking, the subscription path reopens. Until then, per-report payment is the model.

### The SQL Server License Assurance Angle (Deferred)

Not the current build, but the most promising path to recurring revenue. Documented here so the strategic context isn't lost.

**The pain point:** Every organization with a Microsoft EA does an annual true-up — reconciling actual SQL Server deployments against enrolled core counts. Mid-size enterprises see true-up demands of $500K–$2M ([UMSOL](https://www.umsol.com/resources/sql-server-true-up/)). Average audit settlements range from $500K–$5M ([SAM Expert](https://samexpert.com/why-sam-tools-fail-microsoft-audits/)). SQL Server core growth is the #1 true-up trigger ([VendorBenchmark](https://vendorbenchmark.com/blog/microsoft-true-up-cost-benchmark-data)).

**The timing hook:** Microsoft deprecated SCOM Management Packs for SQL Server in January 2026, with end of support January 2027. Migration to Azure Monitor requires Azure Arc registration, which creates a complete inventory of SQL Server deployments that Microsoft's auditors can access. Organizations need to audit their own SQL Server licensing position before Microsoft can see it ([byteiota](https://byteiota.com/microsoft-scom-deprecation-the-hidden-licensing-trap/)).

**The automation boundary:** Azure Resource Graph can auto-discover SQL Server instances, editions, core counts, and AHB toggle status. It cannot see EA-enrolled core counts or SA expiration — those live in the Volume Licensing Service Center and require manual input. So the true-up report is a hybrid: half auto-discovered, half manually supplied. This is consistent with how the engine already works (SA status is a customer-supplied input, not something the engine discovers). Any public-facing description must be precise about this: "CloudCase auto-discovers your deployed SQL Server estate and validates it against the license position you supply." Not "CloudCase scans your environment."

**Why no tool does this today:** SAM tools (Flexera, Snow) are enterprise-only, agent-based, expensive, and [fail in audits](https://samexpert.com/why-sam-tools-fail-microsoft-audits/). Consulting services (Fortified Data, Reveal Compliance) deliver assessments as human engagements, not tools. SPLA tools (Octopus Cloud) cover service provider licensing, not enterprise EA true-ups. FinOps platforms track spend, not license compliance. The gap: no lightweight, open-source, MSP-friendly tool for ongoing SQL Server license compliance.

**This is deferred pending validation.** If the GitHub release generates interest in the SQL licensing module, this becomes the subscription product. If it doesn't, the per-report model stands on its own.

## What's Different About CloudCase

**Every existing tool either builds a business case or monitors spend after migration. CloudCase is the only tool that audits someone else's business case.**

| What CloudCase does | Who else does it |
|---|---|
| Audits someone else's migration business case for gaps | Nobody — AWS Migration Evaluator and Azure Migrate build the case, they don't audit it |
| Validates SQL Server licensing assumptions (AHB, BYOL, SA, core counts) | Nobody in the cloud cost space — SAM tools do this but enterprise-only, agent-based, not open-source |
| Fills the gap between "free biased vendor tool" and "$15K+ consulting engagement" | Nobody — Fortified Data charges consulting fees for the same SQL licensing assessment CloudCase automates |
| Makes the calculation logic open-source and auditable | Nobody — every other tool is closed-source, including the free vendor tools |

This gap exists regardless of whether delivery is via CLI, hosted page, or full platform. The engine is the product. The delivery method is just the interface.

### Competitive Landscape (5 Categories)

1. **Free vendor TCO tools** (AWS Migration Evaluator, Azure Migrate) — build the business case, biased, omit transition costs
2. **FinOps platforms** (Vantage $30–$200/mo, CloudHealth ~3.6% of spend, Cloudability ~$60k–$200k/yr, Kubecost, ProsperOps) — monitor spend post-migration, not pre-commitment validation
3. **SAM tools** (Flexera One/Snow, LicenseFortress ArxAware) — enterprise-only, agent-based, post-deployment compliance, not open-source
4. **White-label assessment platforms** (ARGOS $1,100/assessment, Prowler $99/acct/mo, Nuronus $99–$1,999/mo) — same channel, different domain (security/compliance, not cost validation)
5. **Cloud migration assessment tools** (AI Architecture Audit, G2-listed tools) — build the business case, don't audit someone else's

Full competitive analysis with pricing and sources is in the research reports.

## SQL Server Licensing — The Headline Feature

SQL Server licensing is CloudCase's highest-dollar, most differentiated module. It is a core feature, not an add-on.

The evidence:
- In AWS's own published sample business case, flipping the SQL Server assumption from License Included to BYOL moves the annual bill by **$224,064** and the savings claim from 47% to 56% — conditioned on "requires active Software Assurance" ([AWS sample business case, v2.5.0](https://d1.awsstatic.com/asset-repository/tso-logic/MigrationEvaluator_TSOLogic_AWS_BusinessCaseSample.pdf))
- Azure Migrate silently computes all SQL compute "with Azure Hybrid Benefit" by default — an assumption buried in the calculation, not a contestable line item ([Microsoft Learn](https://learn.microsoft.com/en-us/azure/migrate/concepts-business-case-calculation?view=migrate))
- SQL Server findings account for **40–55% of total Microsoft audit exposure** at enterprises ([Reveal Compliance](https://revealcompliance.com/blog/microsoft-sql-server-licensing))
- Documented AHB misapplication cases range from **$78K** (single audit finding) to **$735K** (SQL Server Enterprise component of a $1.3M true-up) ([LicenseFortress](https://licensefortress.com/resource-library/energy-provider-saves-over-1m-after-microsoft-true-up-error-found/))
- SQL Server 2022 Enterprise costs **$15,123 per 2-core pack**, with a minimum of **4 cores per processor** (2 packs) — that's **$30,246 minimum** to license a single production database server ([Microsoft pricing](https://www.microsoft.com/en-us/sql-server/sql-server-2022-pricing), [Licensing School](https://www.licensingschool.co.uk/wp-content/uploads/2023/05/SQL-2022-v23.40.pdf))
- Average true-up bills for 10K–25K user orgs: **$2.8M–$7M**, running 19% above forecast. Top trigger: SQL Server core growth. Cost per core: $3,500–$7,200 per pair ([VendorBenchmark](https://vendorbenchmark.com/blog/microsoft-true-up-cost-benchmark-data))
- Mid-size enterprise true-up demands: **$500K–$2M** are common ([UMSOL](https://www.umsol.com/resources/sql-server-true-up/))

No FinOps tool (Vantage, CloudHealth, Cloudability, Kubecost) validates SQL Server licensing assumptions. No SAM tool does it pre-migration. This is genuine white space.

## Product Decisions

### Current (What We're Building Now)

- **Open-source engine on GitHub (MIT license).** The engine, CLI, all rules, all pricing data, 26 tests. Free to inspect, run, modify, and commercialize. This is the trust mechanism — anyone can verify the math before paying for the hosted version. MIT is the right license for a solo developer building credibility: permissive, simple, maximum adoption. The competitive moat isn't the code — it's the maintained pricing data, the SQL licensing rules kept current as Microsoft changes them, the hosted convenience layer, and the brand as the independent auditor.
- **Per-report payment via hosted page.** A single web page: upload a proposal JSON or SQL Server inventory CSV, pay via Stripe Checkout, receive a formatted PDF. No login, no accounts, no dashboard. The server runs the existing Python engine and returns the output. This is days of build on top of the engine, not weeks.
- **Confidence scoring is built in.** Every finding is labeled certain vs. estimated, sourced vs. assumed. The report shows the adjusted savings figure, then breaks down what drove the change and how certain each input is. This is the liability protection — the tool explicitly shows its work and flags uncertainty, so no one can claim they relied on a black-box number.
- **The CLI stays available for data-sensitive environments.** The hosted page is for convenience. The CLI is for organizations that won't upload infrastructure data to a third party. Both run the same engine. The open-source repo means anyone can verify exactly what happens to their data — a better privacy story than AWS Migration Evaluator (which runs a discovery agent in your environment) or Azure Migrate (which requires full portal access).

### Deferred (Validated by Research, Not Yet Built)

- **Subscription tiers ($99–$1,999/mo).** Deferred because migration audits are episodic. Only viable with a recurring use case (SQL Server license assurance / true-up prep). If the GitHub release generates interest in the SQL module specifically, this path reopens.
- **White-label reports.** MSPs and advisers branding reports with their own logo. This is what the MSP channel pays for (ARGOS $1,100/assessment, Prowler $99/acct/mo, Nuronus $99–$1,999/mo). Build when there are paying customers who ask for it.
- **SQL Server license assurance / true-up prep.** The recurring product that would justify subscription pricing. Auto-discovers deployed SQL Server estate via Azure Resource Graph, validates against EA-enrolled counts (manually supplied from VLSC), generates true-up prep reports. Deferred pending validation that advisers and MSPs want this.
- **Hosted platform with dashboard, client management, API.** The full SaaS. Only build if per-report demand exceeds what a single hosted page can handle.

### Explicitly Out of Scope

- CloudCase does not provide professional judgment or recommendations. The tool does the math, cites the sources, flags the uncertainty. The user takes responsibility for what they do with the output.
- CloudCase does not compete with FinOps dashboards (Vantage, CloudHealth). Those monitor spend after migration. CloudCase validates business cases before commitment.
- CloudCase does not build migration business cases. It audits someone else's.

## Legal and Business Structure

Required before taking payment. Not needed for the GitHub push (open-source code has zero legal risk).

- **LLC** — separates personal assets from business liability. ~$200–$500 to set up depending on state. Low maintenance once established.
- **Terms of Service** — the "fine print" users agree to before using the hosted page. States that the tool provides an automated estimate based on inputs, the user is responsible for decisions made from the output, and CloudCase is not liable for reliance on the report. Boilerplate, not invented from scratch.
- **Errors & Omissions (E&O) insurance** — professional liability insurance. Covers actual errors if the tool is wrong in a way that costs someone money. A ToS clause limits exposure but doesn't cover it. E&O insurance does. ~$500–$1,500/year for a solo operation. Especially important given the marketing hook ("we caught a $224K error") sets an accuracy expectation someone could rely on for a real financial decision.

These are not needed today. They become relevant when the hosted page goes live and money changes hands. The GitHub push has none of these requirements.

## Current Build State

**Calculation engine**: `cloudcase_engine/` — a working Python implementation of the methodology. On-prem/cloud cost models, discount handling, SQL licensing rule checks, egress pricing (AWS/Azure/GCP, region-aware), migration labor estimation, NPV/payback calculations, a rule-based confidence scorer, and a scenario engine producing best/expected/downside cases. **26 automated tests, all passing**, each checked against a hand-calculated expected value.

**Demo scenario**: `examples/sample_proposal.json` models a vendor proposal claiming $900,000 in five-year savings from a 40-server migration to Azure. Running it through the engine produces an adjusted estimate of $621,934 — a $278,066 gap from the claim, driven by an uncontracted 40% Azure discount, an AHB dual-use period exceeding the 180-day allowance, and migration labor ($220,000) that was never stated in the proposal.

**Pricing verification**: Azure egress pricing (3 zones) confirmed against primary source. SQL Server AHB rules confirmed against Microsoft Learn. GCP egress pricing confirmed via secondary sources. AWS egress free tier confirmed on AWS's own page. Azure discount "up to 72%" at 3yr confirmed on Azure's pricing page.

**Research completed**: Three parallel research subagents (77 fetched sources, all re-verified) covering: cloud advisory market and adviser populations, proposal formats and pain points, pricing benchmarks and comparable tools. Full findings saved as:
- `cloud_advisory_market_research_findings.md`
- `cloud_migration_proposal_pain_points_research.md`
- `pricing_benchmarks_cloud_advisory_and_tools.md`

**Verification history**: Three real errors were caught and fixed during development — a wrong SQL Server Standard Edition licensing ratio, an incorrect GCP egress free-tier assumption, and an incomplete Azure egress table (missing region-based pricing). All logged in the engine README.

## Open Next Steps (In Sequence)

1. **Push the engine to GitHub (MIT license).** Zero cost, zero legal risk, can be done today. README leads with the SQL licensing wedge and the $224K AWS sample swing. Includes LICENSE and .gitignore. This is the only step that needs no prerequisites.

2. **Set up LLC + ToS + E&O insurance.** Required before taking any payment. ~$500–$2,000 total, a few days of paperwork. Can be done in parallel with step 3.

3. **Build the single hosted page.** Upload form, Stripe Checkout (per-report fee), server endpoint running the existing engine, PDF report output. No login, no accounts, no dashboard. Days of build, not weeks. Can be done in parallel with step 2.

4. **Post on Hacker News (Show HN).** Link to both the GitHub repo and the hosted page. Title: "Show HN: Open-source tool that found a $224K SQL licensing error in AWS's own sample business case."

5. **If the GitHub release generates interest in SQL licensing specifically:** Build the SQL Server license assurance module — true-up prep, AHB validation, SA tracking, deployed-vs-enrolled comparison. This is the product that could justify subscription pricing.

6. **If per-report demand exceeds what a single hosted page can handle:** Build the full hosted platform — dashboard, client management, white-label reports, API, subscription billing.

**The biggest open question:** Nobody has confirmed a single person would pay for this. The research validates the pain point, the gap, and the pricing territory. It does not validate willingness to pay. The GitHub push is the first real test of whether anyone cares.
