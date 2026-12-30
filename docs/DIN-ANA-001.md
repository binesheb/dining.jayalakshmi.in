# DIN-ANA-001 — Master analytics catalogue

Approved 2026-12-30. 57 catalogue entries in seven categories. Documentation approval only; no UI changes or role assignments. Visualisations are candidates, not a mandate to display all entries. Preserve approved existing UI and require responsive visual verification before release.

## ATT

| ID | Metric | Candidate visualisation |
|---|---|---|
| ATT-01 | Total attendance | Number card |
| ATT-02 | Showroom-wise attendance | Showroom cards |
| ATT-03 | Attendance distribution | Segmented bar |
| ATT-04 | Daily attendance trend | Line |
| ATT-05 | Showroom attendance comparison | Horizontal bars |
| ATT-06 | Unmapped employees | Number indicator |
| ATT-07 | Attendance data freshness | Sync indicator |

## REQ

| ID | Metric | Candidate visualisation |
|---|---|---|
| REQ-01 | Total meal requirements | Number card |
| REQ-02 | Individual meal requirements | Meal cards |
| REQ-03 | Meal-wise demand distribution | Doughnut or segmented bar |
| REQ-04 | Showroom-wise requirements | Horizontal bars |
| REQ-05 | Hourly request activity | Columns |
| REQ-06 | Daily requirement trends | Line |
| REQ-07 | Weekday demand patterns | Heatmap |
| REQ-08 | Demand relative to attendance | Percentage |
| REQ-09 | Previous-day demand variation | Change indicator |

## CON

| ID | Metric | Candidate visualisation |
|---|---|---|
| CON-01 | Total consumption | Number card |
| CON-02 | Meal-wise consumption | Meal cards |
| CON-03 | Requested vs consumed vs attendance | Segmented bars |
| CON-04 | Consumption-to-request ratio | Progress indicator |
| CON-05 | Excess consumption | Orange indicator |
| CON-06 | Remaining meal requirements | Number indicator |
| CON-07 | Showroom-wise consumption | Horizontal bars |
| CON-08 | Daily consumption trends | Line |
| CON-09 | Hourly consumption patterns | Columns |

## HIS

| ID | Metric | Candidate visualisation |
|---|---|---|
| HIS-01 | Daily trends | Line |
| HIS-02 | Weekly comparison | Grouped columns |
| HIS-03 | Monthly comparison | Columns |
| HIS-04 | Meal-wise historical trends | Multi-line |
| HIS-05 | Showroom historical comparison | Grouped bars |
| HIS-06 | Highest and lowest recorded demand | Number indicators |
| HIS-07 | Average daily requirements | Number indicator |
| HIS-08 | Weekday vs weekend demand | Grouped bars |
| HIS-09 | Calendar-based demand patterns | Calendar heatmap |

## FCT

| ID | Metric | Candidate visualisation |
|---|---|---|
| FCT-01 | Tomorrow estimated requirements | Four meal cards |
| FCT-02 | Historical demand range | Range bar |
| FCT-03 | Average same-weekday demand | Number indicator |
| FCT-04 | Event-adjusted demand | Base vs adjusted comparison |
| FCT-05 | Forecast data sufficiency | Status |
| FCT-06 | Forecast accuracy | Trend |

## MNU

| ID | Metric | Candidate visualisation |
|---|---|---|
| MNU-01 | Today menu | Meal cards |
| MNU-02 | Tomorrow menu | Meal cards |
| MNU-03 | Menu publishing completeness | Status |
| MNU-04 | Vegetarian/non-vegetarian item distribution | Segmented bar |
| MNU-05 | Food item frequency | Horizontal bars |
| MNU-06 | Menu history | Calendar |
| MNU-07 | Meal demand associated with menu items | Comparison graph |

## OPS

| ID | Metric | Candidate visualisation |
|---|---|---|
| OPS-01 | Live request activity | Timeline |
| OPS-02 | Portal availability | Toggle cards |
| OPS-03 | Registered kiosks | Status cards |
| OPS-04 | Active showrooms | Status |
| OPS-05 | Meal collection windows | Time indicators |
| OPS-06 | Unassigned meal records | Warning |
| OPS-07 | Historical reconciliation | Progress |
| OPS-08 | Counter reset history | Timeline |
| OPS-09 | Consumption correction history | Timeline |
| OPS-10 | Attendance synchronization status | Sync indicator |

## Data contracts and limitations
- Attendance: use same-date valid source snapshots; historical availability and unmapped counts depend on source. Do not equate attendance with total workforce.
- Requests and consumption: count events, not unique employees. Apply reset semantics to requests; keep unassigned records separate. Compare identical dates and location scope. Missing is not zero; denominator zero yields unavailable ratios.
- Excess = max(consumed minus requested, 0); remaining = max(requested minus consumed, 0). Neither proves waste or individual fulfillment. Meal demand ratio = requests / attendance; may exceed 100% for combined meals.
- Historical comparisons require complete comparable periods; hourly request activity uses actual IST submission timestamps; hourly consumption requires verified timestamps. Forecast accuracy requires retained as-issued forecasts. Menu associations are not dish popularity. Forecast estimates are not orders.
- Existing endpoints and records are candidates; production completeness and metric-specific contracts must be verified before implementation. No role visibility or permission changes authorized.

## Roadmap
1. Inventory sources, field contracts, scope, completeness and retention per metric.
2. Validate formulas, missing/zero handling, reset behavior and authorization boundaries with fixtures.
3. Obtain separate approval for role visibility and component placement.
4. Implement reusable components incrementally without removing existing cards; verify responsive appearance and regression tests before release.
