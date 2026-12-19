# Transparency-Risk / Upgrade-Need Index Methodology (Module B)

**Composite Formula (Default Project Weights — Not an Official Government Standard):**
$$\text{TRI} = 0.30 \times \text{DBR} + 0.25 \times \text{CD} + 0.15 \times \text{RTI} + 0.15 \times \text{DG} + 0.15 \times \text{PV}$$

All five indicators are strictly normalized onto a 0–100 scale prior to weighting:
1. **DBR (30%):** Normalized Sakala Deadline-Breach Rate (`breached / eligible * 100`).
2. **CD (25%):** Normalized Complaint Density (`eligible_complaints / eligible_transactions * 1,000`).
3. **RTI (15%):** Normalized RTI Transparency Pattern Share (`transparency_rtis / eligible_rtis * 100`).
4. **DG (15%):** Normalized Digitization Gap (`(manual + partial_weight * partial) / applicable_stages * 100`).
5. **PV (15%):** Normalized Processing-Time Coefficient of Variation (`StdDev / Mean * 100`, with Tukey outlier retention).

## Risk Classification Thresholds
- `0 to <20`: Low risk
- `20 to <40`: Moderate risk
- `40 to <60`: Elevated risk
- `60 to <80`: High risk
- `80 to 100`: Critical review priority

**Interpretation Guardrail:** A high Transparency Index score indicates higher administrative review or digitization upgrade priority, **never** proof of corruption, criminal intent, or individual official misconduct.

## Missing Data & Provisional Policy
- Missing indicators are never replaced with `0`.
- Effective weights re-normalize strictly across available (`AVAILABLE`) indicators; weighted **Evidence Coverage (%)** = sum of available indicator weights × 100.
- Evaluations with `< 55%` weighted coverage or `< 30` minimum sample size (`< 200` for High confidence) are explicitly flagged **Provisional** and sorted separately from complete rankings.
