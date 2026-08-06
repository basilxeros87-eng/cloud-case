# CloudCase

**The independent, open-source second opinion on cloud cost claims.**

CloudCase audits the assumptions that vendor tools omit or bury in cloud migration
business cases and cost estimates. It takes a proposal — "move these servers to Azure,
save $900,000 over five years" — independently recalculates it, and shows exactly where
the real number differs from the claimed one.

No existing tool independently audits someone else's business case for these gaps.
CloudCase does.

## What CloudCase Checks

Vendor tools like AWS Migration Evaluator and Azure Migrate don't just "leave things out"
generically — they omit five specific, validated cost categories:

1. **Migration labor** — Azure Migrate's calculation logic has [zero line item](https://learn.microsoft.com/en-us/azure/migrate/concepts-business-case-calculation?view=migrate) for one-time migration labor. CloudCase estimates it from benchmark data and flags it as a missing cost.
2. **Dual-running/bubble costs** — The overlap period where both old and new infrastructure run concurrently is never accounted for in vendor business cases.
3. **Egress pricing** — Vendor tools use flat estimates. CloudCase calculates region-accurate data transfer costs across AWS, Azure (3 zones), and GCP.
4. **Uncontracted discounts** — Vendor tools assume Reserved Instance/Savings Plan discounts (up to 72% for Azure 3yr) that the customer hasn't actually purchased. CloudCase only counts a discount if it's contractually confirmed.
5. **SQL Server licensing errors** — Azure Migrate silently applies Azure Hybrid Benefit by default; AWS Migration Evaluator buries the BYOL vs License Included assumption behind a "requires active Software Assurance" note. CloudCase validates AHB eligibility, BYOL vs LI cost impact, dual-use rights timing, and SA status.

## SQL Server Licensing — Headline Feature

SQL Server licensing is CloudCase's highest-dollar, most differentiated module. In AWS's
own published sample business case, flipping the SQL Server assumption from License
Included to BYOL moves the annual bill by **$224,064** and the savings claim from 47% to
56% — conditioned on "requires active Software Assurance"
([AWS sample business case, v2.5.0](https://d1.awsstatic.com/asset-repository/tso-logic/MigrationEvaluator_TSOLogic_AWS_BusinessCaseSample.pdf)).
Azure Migrate silently computes all SQL compute "with Azure Hybrid Benefit" by default
— an assumption buried in the calculation, not a contestable line item
([Microsoft Learn](https://learn.microsoft.com/en-us/azure/migrate/concepts-business-case-calculation?view=migrate)).

CloudCase validates AHB eligibility, BYOL vs License Included cost impact, dual-use rights
timing, and Software Assurance status — the exact errors that drive six-figure
miscalculations. SQL Server findings account for 40–55% of total Microsoft audit exposure
at enterprises ([Reveal Compliance](https://revealcompliance.com/blog/microsoft-sql-server-licensing)).
SQL Server 2022 Enterprise costs $15,123 per 2-core pack, with a minimum of 4 cores per
processor — $30,246 minimum per server
([Microsoft pricing](https://www.microsoft.com/en-us/sql-server/sql-server-2022-pricing),
[Licensing School](https://www.licensingschool.co.uk/wp-content/uploads/2023/05/SQL-2022-v23.40.pdf)).

No FinOps tool (Vantage, CloudHealth, Cloudability, Kubecost) validates SQL Server
licensing assumptions. No SAM tool does it pre-migration. This is genuine white space.

## Structure

```
cloudcase/
  data/                     Pricing/licensing facts as YAML, not hardcoded — each entry tagged with
                             source_tier (primary_source / secondary_benchmark / design_choice),
                             source_url, region, and last-verified date.
    egress_pricing.yaml
    discount_ranges.yaml
    migration_labor_benchmarks.yaml
    sql_licensing_rules.yaml
  models.py         Input data structures (on-prem, cloud, migration, financials, proposal claim)
  pricing_data.py    Loader — reads the YAML files above, exposes the same lookup tables the rest
                     of the code already used, plus *_SOURCE_INFO metadata for tagging findings
  findings.py         Finding dataclass — the structured audit-trail record (category, message,
                       source_tier, confirmed, dollar_impact, region, timestamp) that replaced
                       plain warning strings everywhere in the engine
  onprem.py          On-premises annual cost model
  discounts.py        Reserved Instance / Savings Plan / CUD handling — only counts a discount if contracted
  egress.py            Tiered data-transfer cost calculation, region-aware for Azure
  sql_licensing.py     Azure Hybrid Benefit + License Mobility rule checks
  migration.py          One-time labor cost + dual-running ("bubble") cost
  financials.py          NPV, nominal payback, discounted payback period
  confidence.py           Rule-based confidence scoring — keys off Finding.category/source_tier/
                          confirmed directly, not string-matching
  engine.py                Orchestrator — runs everything, produces best/expected/downside scenarios,
                            stamps every report with methodology_version + pricing_snapshot_date
  report.py                 Formats a Report as JSON (full Finding metadata) or plain text
cli.py              Command-line entry point
tests/test_cloudcase.py    26 acceptance tests, hand-calculated expected values
examples/sample_proposal.json   Demo scenario
requirements.txt    pyyaml (config loading), pytest (tests)
```

## Running the engine

```bash
pip install -r requirements.txt --break-system-packages
python3 -m pytest tests/ -v                  # 26 tests, all passing
python3 cli.py examples/sample_proposal.json
python3 cli.py examples/sample_proposal.json --json   # full structured audit trail per finding
```

## What the demo scenario shows

`examples/sample_proposal.json` models a vendor proposal claiming $900,000 in five-year
savings from a 40-server migration to Azure. Running it through the engine:

- **CloudCase adjusted estimate: $621,934** — a $278,066 gap from the claim, driven by:
  a 40% Azure discount assumed but not contractually confirmed (base case correctly falls
  back to on-demand pricing); an Azure Hybrid Benefit dual-use period (270 days) that
  exceeds the actual 180-day migration allowance; and migration labor that was never stated
  in the proposal, so the engine estimates it from benchmark data ($220,000) rather than
  silently treating it as free.
- **Confidence: Low** — correctly, since two major inputs are estimates rather than
  customer-confirmed figures, exactly the situation that should produce low confidence.
- **Best / Expected / Downside** scenarios move in the right direction relative to each
  other, and the downside case is genuinely different from the expected case.

## Business Model

**The engine is open-source (MIT license). A simple hosted page for per-report PDF output
is planned but not yet built.**

- **Free (this repo)**: the full calculation engine, CLI, all rules, all pricing data, 26
  tests. Anyone can inspect the math, run it locally, and verify the calculations. This is
  the trust mechanism — the same model used by [Infracost](https://github.com/infracost/infracost)
  (open-source CLI, paid CI integration) and [Prowler](https://github.com/prowler-cloud/prowler)
  (open-source CLI, paid hosted platform).
- **Planned (not yet built)**: a single hosted page — upload a proposal JSON or SQL Server
  inventory CSV, pay a per-report fee via Stripe Checkout, receive a formatted PDF report.
  No login, no accounts, no dashboard. Same engine, same math, just doesn't require
  installing Python.
- **Deferred (pending validation)**: subscription tiers for MSPs and advisers, SQL Server
  license assurance / true-up prep, white-label reports, full hosted platform. These only
  get built if the open-source release proves people want this.

See `CloudCase_Project_Overview.md` for full details on the business model, legal
requirements (LLC, ToS, E&O insurance), and the deferred SQL Server license assurance
product.

## License

MIT. See `LICENSE`. Permissive, simple, maximum adoption. The competitive moat isn't the
code — it's the maintained pricing data, the SQL licensing rules kept current as Microsoft
changes them, the hosted convenience layer, and the brand as the independent auditor.

## Known limitations (honest, not hidden)

- **Annual granularity**: costs are modeled in yearly buckets. Migration cost and a full
  year of year-0 operating savings both land in the same bucket, which can make break-even
  look artificially fast (or exactly 0) when year-0 savings alone exceed the migration cost.
  A future version should model month-by-month cash flow for at least the first 12–24
  months to get a precise break-even date.
- **Pricing tables are a snapshot** (Aug 2026), not live data. The production tool needs to
  fetch current cloud pricing rather than rely on `pricing_data.py`.
- **No live vCore pricing for Azure SQL** yet — the SQL Server module validates licensing
  *rules* (is the claim even valid, is the conversion ratio right) but doesn't yet price out
  the resulting Azure SQL Database/Managed Instance cost in dollars. That's a v0.2 item.
- **Confidence scoring is a design choice**, not an external standard — flagged as such in
  the methodology doc, and should be validated against real adviser feedback.
- **Dual-running duration has no benchmark to estimate from** when unknown — unlike labor
  cost, there's no sourced industry-typical overlap length, so the engine flags it as
  unknown rather than inventing a number.

## Known issues already caught and fixed during development

1. The Azure Hybrid Benefit conversion ratio for SQL Server Standard Edition on the
   Business Critical tier was initially missing from the methodology doc (a web search
   summary had compressed the real table). Caught by fetching Microsoft's documentation
   directly; now correct (4 on-prem cores → 1 vCore, not the 1-for-1 ratio Enterprise gets)
   and covered by a dedicated test.
2. Unknown migration labor cost was originally defaulted to $0, which silently biased the
   adjusted estimate to look more favorable to the cloud migration than reality — the
   opposite of what an independent auditor should do. Fixed to use a benchmark-based
   estimate instead, clearly labeled as an estimate.
3. The downside stress-test scenario originally only stressed customer-*stated* costs, so
   it silently produced identical results to the expected case whenever a cost was a
   benchmark estimate rather than a stated figure. Fixed to stress the computed output
   costs directly, regardless of source.
4. An external review (run through Perplexity) of the methodology doc flagged the GCP
   egress section as "oversimplified" and worth direct re-verification. It was right:
   the doc had assumed GCP's free egress tier matched AWS/Azure's 100 GB/month, copied
   across providers without checking GCP separately. Fetching Google's own pricing page
   (`cloud.google.com/network-tiers/pricing`) directly showed GCP Premium Tier's free
   allowance is roughly 1 GiB — about 1/100th of what was assumed — and Standard Tier is
   genuinely multi-tiered, not the flat rate originally modeled. Fixed in `pricing_data.py`
   and `egress.py`, with a new test that would have caught the old, wrong assumption.
5. The same review flagged the Azure Hybrid Benefit section as conflating two different
   benefits: the vCore conversion table (for Azure SQL Database/Managed Instance, PaaS)
   and a simpler BYOL rule for SQL Server running on Azure VMs (IaaS), which has no
   per-core conversion ratio at all — you just stop paying for the license outright.
   Verified directly against Microsoft's SQL-VM licensing docs and split into two
   distinct rules in the methodology doc, so a lift-and-shift-to-VMs proposal doesn't
   get checked against the wrong (PaaS) conversion table.
6. AWS's and Azure's 100 GB free-tier figures were separately re-verified and confirmed
   correct — the error was isolated to GCP, not a general pattern across all three.
7. A second external review round correctly pushed further: Azure egress pricing turned
   out to be priced by source continent, not a single global rate. Fetching Azure's
   bandwidth pricing page directly confirmed this — and confirmed the North America/Europe
   numbers already in this doc were exactly right, they just weren't the whole picture.
   Asia/Australia/MEA and South America have their own, higher rates (South America is
   roughly double). Added as `azure_na_eu`, `azure_asia_mea`, and `azure_south_america`
   in `pricing_data.py`, wired through `egress.py` and `cloud.py` with an
   `azure_egress_region` input field, and covered by a new test. AWS's detailed per-GB
   tier breakdown (beyond the confirmed 100GB free-tier amount) remains the one figure in
   this document not yet confirmed against a primary AWS page — its pricing table renders
   dynamically and didn't return usable content on direct fetch.
8. After moving pricing data to YAML and warnings to structured `Finding` objects (per a
   suggested architecture from external review), running the demo immediately surfaced a
   double-counting bug: the same underlying unknown (dual-running duration) produces two
   separate Finding objects — one explaining the missing input, one explaining why it
   can't be stress-tested — and the first version of the updated confidence scorer counted
   both as separate unknowns, inflating "2 unknowns" to "4". Fixed by counting distinct
   categories with an issue, not raw finding occurrences, in `confidence.py`.
