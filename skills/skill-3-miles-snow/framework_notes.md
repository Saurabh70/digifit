# Framework notes — Skill 3

Miles & Snow (1978): Prospectors search for new products and markets and need flexible, decentralised designs; Defenders protect a niche through efficiency with formal, centralised designs; Analyzers combine both; Reactors have no consistent strategy. Daft & Uppal treat this as the strategy-design contingency. DigiFit reads only the *claimed* side (IN-01..04) so ambition is kept separate from enacted capability.

Reference: Daft, R. L. & Uppal, N. *Organization Theory and Design* (Indian adaptation) — definitions checked against the course text by the group (report §4).

Operationalisation used by DigiFit:

- Reactor if IN-01 = 0 and IN-04 = 0: stop; the design is not analysed and the dashboard leads with "Strategy incoherence".
- Otherwise posture_sum = IN-01 + IN-02 + IN-03 → 5–6 Prospector, 3–4 Analyzer, 0–2 Defender.
- Any of IN-01..IN-03 INSUFFICIENT → posture INSUFFICIENT (rules that need posture are not evaluable). If IN-01 = 0 and IN-04 is INSUFFICIENT, Reactor cannot be ruled out → INSUFFICIENT.
- The required profile for the posture is read from `config/rules.yaml → required_profile`.
