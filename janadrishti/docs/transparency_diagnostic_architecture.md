# Transparency Diagnostic & Upgrade Recommendation Architecture

**Endpoints:** `GET /api/analytics/diagnostic`  
**Service:** [transparency_engine.py](file:///Users/darshansrinivas/Desktop/Main/janadrishti/backend/app/services/transparency_engine.py)  
**Frontend Page:** [TransparencyDiagnostic.jsx](file:///Users/darshansrinivas/Desktop/Main/janadrishti/frontend/src/pages/TransparencyDiagnostic.jsx)  

## Functional Distinction from Transparency Index
- **Transparency Index** ([TransparencyIndexPage.jsx](file:///Users/darshansrinivas/Desktop/Main/janadrishti/frontend/src/pages/TransparencyIndexPage.jsx)) answers: *Which offices and services have higher calculated administrative review priorities?*
- **Transparency Diagnostic** answers: *Which measured indicators drive the priority, what evidence & data-quality gaps exist, and what qualitative upgrade actions should be reviewed?*

## Diagnostic Components
1. **Dominant Risk-Factor Identification:** Computes per-office indicator contributions to identify the highest contributing dimension.
2. **Observed Evidence vs Hypotheses Separation:** Explicitly distinguishes measured metrics (`raw_rate`, `numerator/denominator`, `CV`, `IQR`, outlier count) from possible contributing factors (queue congestion, offline handoffs), forbidding unverified causal or corruption claims.
3. **Data-Completeness Diagnostics:** Flags missing feeds, small sample sizes (`< min_sample_size`), excluded invalid/unverified rows, and small-sample grievance suppression (`k < 5`).
4. **Upgrade Recommendation Engine (`transparency_recommendations`):** Generates qualitative recommendations (*Review excessive processing delays*, *Digitize manual verification stages*, *Improve proactive status visibility*) with supporting indicator, evidence, limitations, and explicit note that financial ROI is not modeled or fabricated.
