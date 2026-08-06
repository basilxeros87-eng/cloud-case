# CloudCase Calculation Methodology (v0.1)

Researched and verified August 2026. This document is the source of truth for the calculation engine — every formula below is either standard financial methodology or grounded in current, cited pricing/licensing rules. Anything that is a design choice rather than a verified fact is explicitly labeled as such.

## 1. Core Principles

- Every number in a report must trace back to either a customer-supplied input, a cited public pricing/licensing rule, or an explicitly labeled assumption.
- Unknown inputs are marked **Unknown**, never silently defaulted.
- Discounts (Reserved Instances, Savings Plans, Committed Use, Azure Hybrid Benefit) are only counted as guaranteed savings if the customer confirms an active, signed commitment. Otherwise they appear in the report as "assumed, not contracted," are excluded from the base/expected case, and appear only in the best-case scenario (Section 9). This is now an explicit engine rule, not just a policy statement — see `engine.py`'s scenario construction.
- Cloud pricing and licensing rules change; the figures in this document are a snapshot for validating the engine's logic. The live product must pull current pricing rather than hard-code these numbers.
- **Engine design rule (not a claim about this document's own tables): pricing must be fetched per-region and per-SKU at calculation time.** The rates in this document are illustrative single-figure snapshots (mostly reflecting a typical US region), not proof that region/SKU variation has been accounted for — see the Azure zone-pricing gap documented in Section 4.2 for a concrete example of what that variation looks like and why blending it into one number is a real risk, not a hypothetical one.

### 1.1 How "Unknown" propagates through a calculation (design choice, not an external standard)

Two different behaviors apply depending on whether a sourced benchmark exists for the missing input, and both are deliberate, not accidental:

- **If a sourced benchmark range exists** (currently: migration labor cost, via Section 5's benchmarks), the engine uses the benchmark midpoint as an estimate, clearly labeled as an estimate rather than a customer-confirmed figure, and this affects confidence scoring (Section 9) but does not block the report. The reasoning: treating an unknown cost as literally $0 would silently bias the adjusted estimate to favor the cloud migration — the opposite of what an independent check should do.
- **If no sourced benchmark exists** (currently: dual-running/bubble duration — there's no researched industry-typical overlap length to estimate from), the engine flags the gap explicitly and excludes it from the number rather than inventing a figure with no source behind it. The report must say plainly that the shown adjusted savings could be worse than presented if this unconfirmed cost turns out to be non-zero.
- Either way, an Unknown never silently disappears — it always shows up as a warning in the report and always counts toward the confidence score.

### 1.2 Precedence when sources conflict

When more than one figure is available for the same input, use in this order: (1) customer-supplied, contract-backed figures (e.g., an actual signed Reserved Instance agreement); (2) customer-supplied figures without a backing contract; (3) a rate verified directly against a primary vendor source (a cloud provider's own pricing page, or Microsoft's own licensing documentation); (4) a researched industry benchmark from secondary sources; (5) an explicitly labeled illustrative default, used only when nothing else is available. Every number in a report should be traceable to which tier it came from.

### 1.3 Explicit scope boundaries for v0.1

To keep this version buildable, the following are deliberately **out of scope** rather than silently ignored: tax treatment (all figures are pre-tax, nominal, single-currency USD unless the product is later extended); inflation adjustment beyond the specified usage-growth-rate input; database/middleware licensing other than SQL Server (Oracle, other RDBMS, backup software, and general middleware licensing are not modeled — a proposal involving them should be flagged as outside this tool's current coverage, not silently ignored); shared/common-cost allocation across multiple concurrent workloads or business units (this version models one migration project's total cost, not enterprise-wide cost allocation); multi-wave migrations and partial-month bubble-cost precision (Section 6 models one overlap window, in whole months, covering infrastructure run-cost only — not labor cost during the overlap); and a full audit-trail schema for report provenance (source, timestamp, region, confidence, contract-backed vs. assumed, adviser sign-off) — that schema was scoped separately as part of the adviser sign-off workflow and should reference this document, not duplicate it.

## 2. Time Horizon and Discounting

Standard corporate finance practice for multi-year IT investment comparisons is to discount future cash flows, not just add up nominal totals, because a dollar saved in year five is worth less than a dollar saved today. The correct measure of break-even under this approach is the **discounted payback period (DPP)** — the point where cumulative *discounted* net cash flow turns positive — rather than a simple nominal payback period, which ignores the time value of money.

Because most of this tool's users (advisers, CFOs, boards) think in plain dollars, not finance-textbook terms, CloudCase should show **both**:

- **Nominal view**: simple cumulative cost difference per year — easy to read, matches how most proposals are already presented.
- **Discounted view (NPV-based)**: `NPV = Σ [CFₜ / (1 + r)ᵗ]` for t = 0 to horizon, using a discount rate r. Default r should come from the customer if they know their cost of capital/hurdle rate; if unknown, mark it **Unknown** and use a clearly labeled illustrative default (a typical corporate range is roughly 8–12%) rather than inventing a precise number silently.

Both break-even dates should appear side by side in the report, clearly labeled, so a finance-literate reader gets the rigorous number and everyone else still gets an intuitive one.

## 3. On-Premises Cost Model

```
OnPrem_Cost(t) = Hardware_Depreciation(t)
               + Power_and_Cooling(t)
               + Facility_Space(t)
               + Software_Licensing(t)
               + Support_Contracts(t)
               + IT_Labor_Allocated(t)
               + Contingency(t)
```

Hardware capital cost is spread across its useful life (straight-line depreciation) rather than booked entirely in year one; if a hardware refresh falls inside the modeled horizon, its replacement cost is added in that specific year. This is the standard TCO framing: comparing a cloud invoice to a hardware quote is a vendor-price comparison, not a TCO comparison — the full multi-year cost, including the "invisible" costs most proposals skip (power, space, specialist staff time), is what has to be captured.

**Useful life is a customer-supplied input, not a benchmark default** — asset-class-specific useful-life assumptions vary too much by organization and hardware type to assume a single figure; the tool should ask rather than guess.

**Residual value simplification (stated explicitly, not silently ignored)**: v0.1 treats on-premises depreciation as a pure cash-outlay model — it doesn't credit back any remaining book value if the modeled horizon ends before the hardware's useful life is up. This is a deliberate simplification for a decision-relevant cash comparison, but it means the on-prem side is not a strict accounting TCO; a more complete future version could model residual value as an offset to the on-prem cost or an opportunity cost of the migration decision.

## 4. Cloud Cost Model

```
Cloud_Cost(t) = Compute_Cost(t)
              + Storage_Cost(t)
              + Network_Egress_Cost(t)
              + Database_Licensing_Cost(t)
              + Support_Plan_Cost(t)
              + Cloud_Ops_Labor(t)
              + Migration_OneTime_Cost   [only in migration year(s)]
```

`Compute_Cost(t)` must be modeled two ways and both shown: on-demand baseline, and committed-discount rate (only applied if a signed commitment is confirmed).

**Design choice, previously undocumented (found during a code review that checked the implementation against this document line by line)**: the usage growth rate applies to compute, storage, and egress — costs that scale with actual usage volume — but not to the support-plan cost or cloud-ops-labor line items, which are treated as comparatively fixed rather than usage-scaling. This is a reasonable modeling choice, but it needs to be visible to whoever is reading a report, not just implied by the code.

### 4.1 Cloud discount mechanisms (indicative ranges — sourced from secondary industry summaries, not yet cross-checked against each provider's own pricing pages the way Sections 4.2 and 8 were)

**Labeling correction**: an external review correctly noted these ranges came from aggregator sites (Holori, Usage.ai) rather than AWS/Azure/GCP's own pricing documentation directly — unlike the egress and SQL licensing sections, which were re-verified against primary sources after the same review. Treat this table as directionally useful for sanity-checking a proposal's assumed discount, not as a primary-sourced fact the way the rest of this document aims to be. Re-verifying each provider's own committed-discount pricing page is a to-do before this table should be trusted at face value.

| Mechanism | How it works | Typical discount vs. on-demand |
|---|---|---|
| AWS Savings Plans | Commit to a $/hour spend; discount applies automatically across eligible usage (EC2, Fargate, Lambda), regardless of instance family/region | ~30–40% (1-yr), up to ~50–65% (3-yr); +5–15% for upfront payment |
| AWS Reserved Instances | Commit to a specific instance family, region, and term | Similar range to Savings Plans, but less flexible |
| Azure Reserved Instances | Commit to instance family in a region; instance-size flexible within family | Up to ~72% at 3-yr |
| Azure Savings Plans | Commit to hourly spend, broader flexibility than RIs | ~20–45% (1-yr), ~25–50% (3-yr) |
| GCP Committed Use Discounts | Commit to vCPU/memory in a region (resource-based, not instance-specific); no upfront payment required | ~37% (1-yr), ~55% (3-yr) |

**Engine rule**: if a proposal assumes any of these discount levels, the report must show the on-demand cost as the true baseline and flag the discount as contingent unless the customer confirms an active commitment. This is one of the most common ways proposals overstate savings — assuming a best-case discount that was never actually purchased.

### 4.2 Data egress / network cost (verified rates, as of Aug 2026)

| Provider | Free tier | Tiered rate (approx.) | Source status |
|---|---|---|---|
| AWS | First 100 GB/month free, aggregated across AWS services/regions except China and GovCloud | $0.09/GB (to 10TB) → $0.085/GB (next 40TB) → $0.07/GB (next 100TB) → $0.05/GB (150TB+) | Free-tier amount and aggregation rule **confirmed directly** on `aws.amazon.com/ec2/pricing/on-demand`. The specific per-GB tier breakdown is **not yet confirmed against that primary source** — AWS renders its detailed rate table dynamically and it wasn't captured in a direct fetch; the numbers still trace to secondary sources (EgressCost.com, Spendark) and should be re-checked before being treated as final. |
| Azure — North America, Europe | First 100 GB/month free | $0.087/GB (next 10TB) → $0.083/GB (next 40TB) → $0.07/GB (next 100TB) → $0.05/GB (next 350TB) | **Confirmed directly** on `azure.microsoft.com/en-us/pricing/details/bandwidth` — these are exactly the figures this document already had, now fully verified. |
| Azure — Asia (excl. China), Australia, Middle East/Africa | First 100 GB/month free | $0.12/GB (next 10TB) → $0.085/GB (next 40TB) → $0.082/GB (next 100TB) → $0.08/GB (next 350TB) | **Confirmed directly**, same source. |
| Azure — South America | First 100 GB/month free | $0.181/GB (next 10TB) → $0.175/GB (next 40TB) → $0.17/GB (next 100TB) → $0.16/GB (next 350TB) | **Confirmed directly**, same source. |
| GCP Premium Tier | **~1 GiB/month free** (Google's "Always Free" allowance) | $0.12/GB (to 1TB) → $0.11/GB (1–10TB) → $0.08/GB (10TB+) | **Confirmed directly** on `cloud.google.com/network-tiers/pricing`. |
| GCP Standard Tier | **200 GiB/month free** | $0.085/GiB (200GiB–10,240GiB) → $0.065/GiB (10,240–153,600GiB) → $0.045/GiB (beyond) | **Confirmed directly** on `cloud.google.com/network-tiers/pricing`. |

**Correction made during review (GCP)**: an earlier draft of this table stated "first 100 GB/month free" for GCP, matching AWS and Azure. That was wrong — it was an assumption carried over from the AWS/Azure figures without checking GCP separately. Fetching `cloud.google.com/network-tiers/pricing` directly showed GCP's free allowance is roughly 1/100th of that on Premium Tier, and GCP's Standard Tier is genuinely tiered (not the flat rate an earlier draft assumed).

**Second gap found and now closed (Azure)**: Azure egress pricing is not a single global rate — it's routed and priced by source continent, confirmed directly against `azure.microsoft.com/en-us/pricing/details/bandwidth`. The North America/Europe row is what this document originally modeled (and those specific numbers turned out to be exactly right); Asia/Australia/MEA runs noticeably higher at the entry tier (~38% more, $0.12 vs. $0.087/GB), and South America is roughly double (~$0.181/GB). A migration proposal targeting a non-North-America/Europe region would have had its egress cost meaningfully understated by this document's earlier single-rate assumption. **Engine implication**: the production tool must ask which region the proposal targets and apply the matching continent-specific rate, not a single blended figure. Note also: Azure separately offers a cheaper "routing preference — transit ISP network" option (e.g., $0.08/GB vs. $0.087/GB for the North America/Europe entry tier) — worth checking whether a proposal assumed the cheaper routing option without the customer having actually selected it.

Both of these gaps were found by deliberately re-checking claims against primary sources after external review — not by trusting the first search result, consistent with the standard the rest of this document aims for. AWS's detailed per-GB tiers remain the one line item in this table not yet confirmed the same way; its pricing page renders the rate table dynamically and didn't return usable content on direct fetch.

Egress is one of the most consistently underestimated line items in migration proposals — it's easy to model compute and storage from a resource inventory, but data transfer volume depends on application behavior that's often not measured until after migration. The engine should flag any proposal with zero or near-zero egress cost as a likely omission, not assume it's accurate.

## 5. Migration (One-Time) Cost

**Industry benchmark ranges (secondary sources — not primary-vendor-verified, since there's no vendor pricing page for consulting labor)**, for calibrating a "does this labor estimate look plausible" check (not hard rules — actual cost is proposal-specific):

- Simple lift-and-shift: roughly $3K–$8K per workload; ~$15K for a 5-server environment
- Complex/re-architected environments: $50K–$250K+
- Mid-market migration (~100 servers, ~20TB, 12-month project): commonly $1.5M–$3M all-in, including labor, egress, parallel running, retraining, and contingency
- Labor typically represents 40–60% of total migration cost
- Consulting/engineering rates commonly run $100–$300+/hour
- Spending roughly 10% of budget on the assessment phase is associated with 30–40% savings in execution — a proposal with little or no assessment cost is a mild red flag

**Engine rule**: if migration labor is missing or falls well outside these ranges relative to the stated inventory size, flag it as a likely understatement rather than accepting it at face value.

## 6. Dual-Running ("Bubble") Cost

```
Bubble_Cost = Overlap_Duration_Months × (OnPrem_Monthly_Run_Cost + Cloud_Monthly_Run_Cost_During_Overlap)
```

This must be modeled as its own explicit line item, separate from steady-state cloud cost. It is one of the most commonly omitted costs in real proposals — the assumption that the switch happens instantly, with no period of paying for both environments, is rarely true and rarely stated.

## 7. Break-Even Calculation

Break-even is the point where cumulative net cash flow (OnPrem_Cost − Cloud_Cost, including one-time migration and bubble costs) turns positive. Per Section 2, report this both nominally and on a discounted basis. A proposal that only shows a single undiscounted "you save $X by year 5" number, with no visibility into when savings actually begin, should be flagged — the timing of savings matters as much as the total.

## 8. SQL Server Licensing Module (verified rules, as of Aug 2026)

This is the first specialized module and the highest-stakes area for errors, since licensing mistakes can swing a business case by hundreds of thousands of dollars.

- **Core-based licensing**: applies to Enterprise and Standard editions; minimum of 4 cores per physical processor or per VM.
- **Software Assurance (SA)**: an overlay costing roughly 25% of license cost per year. SA is what unlocks version upgrades, License Mobility, unlimited virtualization rights (Enterprise + SA on a fully licensed host), and eligibility for Azure Hybrid Benefit. Without active SA, none of the cloud-migration licensing benefits below apply.
- **Azure Hybrid Benefit (AHB) is two different benefits depending on the target, and the document previously conflated them** — an external review correctly flagged the original wording as "too broad." They must be modeled separately:
  - **AHB for Azure SQL Database / Managed Instance (PaaS)** — only available on the provisioned (vCore) compute tier or Managed Instance; does **not** apply to the DTU-based purchasing model or the serverless tier. Verified conversion ratios, straight from Microsoft's documentation:
    - **Enterprise Edition + SA**: 1 on-prem core → 4 vCores on General Purpose SKU, or 1 on-prem core → 1 vCore on Business Critical SKU.
    - **Standard Edition + SA**: 1 on-prem core → 1 vCore on General Purpose SKU, or 4 on-prem cores → 1 vCore on Business Critical SKU.
    - This is the one place a naive engine could get the math backwards — Standard Edition's Business Critical ratio is far less favorable (4 cores in for 1 vCore out) than its General Purpose ratio (1-for-1), and it's easy to mistakenly apply the Enterprise ratio to a Standard-licensed environment.
  - **AHB for SQL Server on an Azure VM (IaaS)** — a simpler mechanism: no per-core vCore conversion table at all. The customer pays only for the underlying VM compute, storage, and I/O; the SQL Server license itself is "free" under the benefit (BYOL). Verified directly against Microsoft's SQL-VM licensing documentation. Only supported for Standard and Enterprise editions (not Express, Web, Developer, or Evaluation), and only for VMs deployed through Azure Resource Manager (not the classic deployment model). A separate **HA/DR license type** exists for a free passive high-availability/disaster-recovery replica, independent of AHB.
  - **Engine implication**: a proposal that's lift-and-shifting SQL Server to VMs (IaaS) should be checked against the simpler BYOL rule, not the vCore conversion table — applying the PaaS conversion ratios to an IaaS migration would be a category error, not just a wrong number.
- **AHB dual-use limit**: confirmed directly from Microsoft — 180 days of migration allowance, after which "you can only use the SQL Server license on Azure... no longer have migration allowance on-premises and on Azure." Any proposal assuming indefinite dual-use under AHB is wrong, and this directly interacts with the dual-running/bubble cost calculation above.
- **License Mobility through SA**: a distinct benefit from AHB — it allows reassigning eligible licenses (including SQL Server) to a partner's shared servers. Microsoft's own documentation confirms this applies to **Azure IaaS and AWS EC2**; broader claims about GCP or Alibaba eligibility should be treated as unverified until checked against Microsoft's current partner list at the time of use, since authorized-partner lists change. Note: Windows Server itself is **not** covered by License Mobility, only qualifying server applications like SQL Server — so a Windows+SQL Server stack needs to be split into two separate licensing checks, not treated as one. The key difference from AHB: License Mobility carries no special discount for virtualized workloads (no 4-to-1 core benefit) and has no PaaS destination like Managed Instance — AHB is specifically the better economic deal for highly virtualized SQL Server workloads moving to Azure.
- **No Software Assurance**: without it, none of the above apply — the customer must either buy new cloud licenses (license-included pricing) or use Azure-only AHB is unavailable too, since AHB itself requires SA.

**Engine rule set** for any proposal claiming SQL Server savings via AHB or License Mobility: (1) confirm SA is active and core-based licensing applies, not per-server/CAL; (2) confirm the dual-use window isn't being silently exceeded; (3) confirm the target cloud is an authorized partner if License Mobility (non-Azure) is assumed; (4) apply the correct core-to-vCore conversion ratio rather than a rough estimate.

## 9. Confidence Scoring (proposed framework — design choice, not a verified external standard)

Unlike the sections above, there's no external "correct" standard for confidence scoring — this is a product design decision that should be validated with real design-partner advisers before finalizing. Proposed starting framework, rule-based rather than AI-generated (consistent with "AI cannot silently invent a number"):

- **High confidence**: all major cost categories (compute, storage, egress, licensing, labor, bubble cost) use customer-supplied, sourced figures; any assumed discount is backed by a confirmed signed commitment.
- **Medium confidence**: one or more categories use benchmark defaults instead of customer data, or a discount is assumed but not yet confirmed as contracted.
- **Low confidence**: multiple major categories are unknown/defaulted, migration labor isn't customer-supplied, or there's no visibility into actual current on-premises spend.

## 10. Missing-Cost Checklist (tying back to the report)

Every report should explicitly check for, and flag if absent: migration labor, dual-running/bubble cost, egress cost, whether assumed discounts are contracted, database licensing correctness (SQL Server module above), ongoing cloud support-plan cost, and internal staff cost changes (reduced on-prem headcount vs. new cloud-ops skills needed).

---

## Sources

- [Cloud TCO Calculator — CloudZero](https://www.cloudzero.com/blog/cloud-tco/)
- [Cloud vs On-Premise: Cost Comparison for 2026 — Spacelift](https://spacelift.io/blog/cloud-vs-on-premise-cost)
- [AWS Savings Plans vs Reserved Instances — Holori](https://holori.com/aws-savings-plans-vs-reserved-instances-which-should-you-choose-in-2026/)
- [Azure Savings Plan vs Reserved Instances — Usage.ai](https://www.usage.ai/blogs/azure/compare/reservations-vs-savings-plans/)
- [Multi-Cloud Savings Plan Strategy — Usage.ai](https://www.usage.ai/blogs/aws/guides/multi-cloud-savings-plan-strategy/)
- [Cloud Egress Costs Guide — Spendark](https://spendark.com/blog/cloud-egress-costs-guide/)
- [Egress Fees Explained (2026) — Data Storage](https://datastorage.com/articles/egress-fees-explained-the-complete-2026-guide-to-clouds-most-hated-cost/)
- [Cloud Egress Pricing Comparison — EgressCost.com](https://egresscost.com/compare/)
- [Microsoft SQL Server Licensing 2026 — Redress Compliance](https://redresscompliance.com/microsoft-sql-server-licensing-2026)
- [Azure Hybrid Benefit — Azure SQL Database & SQL Managed Instance — Microsoft Learn](https://learn.microsoft.com/en-us/azure/azure-sql/azure-hybrid-benefit?view=azuresql)
- [SQL Server Licensing and Azure Hybrid Benefit — Redress Compliance](https://redresscompliance.com/microsoft-sql-server-azure-hybrid-benefit-landing)
- [License Mobility for SQL Server — AWS](https://aws.amazon.com/windows/resources/licensemobility/sql/)
- [License Mobility through Software Assurance — Microsoft](https://www.microsoft.com/en-us/licensing/licensing-programs/software-assurance-license-mobility)
- [Cloud Migration Cost Estimation Framework — SquareOps](https://squareops.com/blog/cloud-migration-cost-estimation-framework/)
- [Cloud Migration Costs — Cloudaware](https://cloudaware.com/blog/cloud-migration-costs/)
- [Assess Return with NPV, IRR, and Time to Break Even — CFO Perspective](https://cfoperspective.com/assess-return-with-npv-irr-and-time-to-break-even-in-excel/)
- [Net Present Value (NPV) — Corporate Finance Institute](https://corporatefinanceinstitute.com/resources/valuation/net-present-value-npv/)
- [Network Service Tiers pricing — Google Cloud (primary source, fetched directly)](https://cloud.google.com/network-tiers/pricing)
- [Change the License Model for a SQL VM in Azure — Microsoft Learn (primary source, fetched directly)](https://learn.microsoft.com/en-us/azure/azure-sql/virtual-machines/windows/licensing-model-azure-hybrid-benefit-ahb-change?view=azuresql)
- [AWS Free Tier Data Transfer — AWS News Blog](https://aws.amazon.com/blogs/aws/aws-free-tier-data-transfer-expansion-100-gb-from-regions-and-1-tb-from-amazon-cloudfront-per-month)
- [EC2 On-Demand Instance Pricing — AWS (primary source, fetched directly; confirms free-tier amount and aggregation rule, not the detailed tier table)](https://aws.amazon.com/ec2/pricing/on-demand/)
- [Azure Bandwidth & Egress Pricing Explained (2026), incl. Zone 1/2/3 differentiation — EgressCost.com (secondary source, not yet confirmed against Azure's own page)](https://egresscost.com/azure/)
