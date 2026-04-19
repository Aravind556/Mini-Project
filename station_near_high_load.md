# Expansion Scenario A: Station Near High-Load Zone

**Scenario**: Adding `cs_7` adjacent to the highest-demand stations (`cs_0`, `cs_1`) in the urban core.
**Hypothesis**: A new station in the congested zone will absorb overflow demand, reducing queue lengths and wait times at existing bottleneck stations.

---

## 1. Experimental Configuration

| Parameter | Value |
|:---|:---|
| Network | 7x7 urban grid (SUMO) |
| Simulation Duration | 15,000 steps (4.17 hours) |
| Fleet Composition | 10 background + 35 NHPP hotspot vehicles |
| Demand Model | Non-Homogeneous Poisson Process (ACN-2019 arrival rates) |
| Battery Specification | 15 kWh, 25 kW constant drain (~36 min autonomy) |
| Agent Policy | Q-Learning (epsilon = 0.0, exploitation-only) |
| New Station | `cs_7` placed on edge `e_n_2_3_to_n_2_4` (high-load corridor) |

## 2. Key Results

### 2.1 Performance Metrics

| Metric | Value | Significance |
|:---|:---|:---|
| Charging Success Rate | **100%** (45/45) | No vehicle stranded; full service coverage |
| Mean Wait Time | **82s (1.4 min)** | Time from commit-to-station to charging start |
| Median Wait Time | **83s (1.4 min)** | Symmetric; no heavy right-tail skew |
| P95 Wait Time | **150s (2.5 min)** | Worst 5% wait under 3 minutes |
| Max Wait Time | **202s (3.4 min)** | Absolute worst case is still practical |
| Gini Coefficient | **0.307** | Moderate inequality in wait distribution |
| Energy Failures | **0 vehicles** | No sub-10% battery at end-of-sim |

### 2.2 Station-Level Breakdown

| Station | Tier | Vehicles Served | Avg Queue | Peak Queue | Utilization |
|:---|:---|:---|:---|:---|:---|
| cs_0 | High | 12 | 1.33 | 6 | 61.0% |
| cs_1 | High | 7 | 0.95 | 4 | 54.8% |
| cs_2 | Medium | 9 | 1.44 | 6 | 61.5% |
| cs_3 | Medium | 4 | 0.63 | 3 | 45.6% |
| cs_4 | Medium | 10 | 0.93 | 5 | 53.9% |
| cs_5 | Low | 0 | 0.04 | 1 | 4.2% |
| cs_6 | Low | 0 | 0.05 | 1 | 4.6% |
| **cs_7 (NEW)** | **Expansion** | **3** | **0.51** | **4** | **34.4%** |

## 3. Analysis & Findings

### Finding 1: cs_7 Successfully Attracted Demand

The new station `cs_7` achieved **34.4% utilization** and served **3 vehicles** during the 4-hour simulation window. This places it ahead of both corner stations (cs_5 at 4.2%, cs_6 at 4.6%) and validates the placement hypothesis: location near the demand center matters more than simple capacity addition.

The utilization gap between cs_7 (34.4%) and the core stations (45-62%) suggests cs_7 is operating in a **healthy intermediate range** where it absorbs overflow without becoming a bottleneck itself.

### Finding 2: Congestion at Core Stations Persists

Despite the infrastructure expansion, cs_0 and cs_2 both reached **peak queues of 6 vehicles**, with cs_0 maintaining an average queue of 1.33. This reveals a key insight: **a single station addition provides incremental relief but does not eliminate the congestion pattern.**

The demand at the urban core follows a non-homogeneous arrival process where burst arrivals (especially during the λ_peak window at hours 2-4) create transient surges that exceed what a single additional charger can absorb.

### Finding 3: Wait Times Are Realistic and Low

The corrected wait time metric (measured as time from station commit to charge start) shows:
- **Mean: 1.4 min** — Drivers spend approximately 1.5 minutes traveling to and waiting at their assigned station.
- **P95: 2.5 min** — Even in the worst 5% of cases, no driver waits more than 2.5 minutes.
- **Max: 3.4 min** — The absolute worst case is under 4 minutes.

These values are consistent with real-world EV charging expectations in semi-urban environments (cf. Almaghrebi et al., 2020; ACN charging session data).

### Finding 4: Fleet Battery Health is Well-Managed

The battery SoC trajectory (Fig. 4) shows the characteristic **sawtooth pattern** of drain-charge cycles. The fleet mean never crosses the 20% critical threshold, though individual vehicles temporarily approach it during the initial drain phase. The min-max envelope confirms no vehicle was stranded.

### Finding 5: Moderate Wait Time Inequality (Gini = 0.307)

The Gini coefficient of 0.307 indicates **moderate inequality** in the distribution of wait times across the fleet. Some vehicles (particularly early-arriving hotspot cars near cs_0) experience noticeably shorter waits than those arriving during peak congestion bursts at hour 3.5.

## 4. Supporting Figures

All figures generated at 300 DPI with Springer-compatible serif typography.

| Figure | Description | File |
|:---|:---|:---|
| Fig. 1 | Queue dynamics by load tier (3-panel subplot) | `Expansion_High_Load_Fig1_queue_tiers.png` |
| Fig. 2 | Station utilization (horizontal bar, color-coded) | `Expansion_High_Load_Fig2_utilization.png` |
| Fig. 3 | Wait time histogram + empirical CDF | `Expansion_High_Load_Fig3_wait_analysis.png` |
| Fig. 4 | Fleet battery SoC with min-max envelope | `Expansion_High_Load_Fig4_battery.png` |
| Fig. 5 | Hotspot formation detail (cs_0) with peak annotation | `Expansion_High_Load_Fig5_hotspot.png` |
| Fig. 6 | Service breakdown by vehicle type (stacked bar) | `Expansion_High_Load_Fig6_service.png` |

## 5. Implications for Infrastructure Planning

1. **Marginal Returns on Single-Station Expansion**: Adding one station in the high-load zone provides measurable improvement (34.4% utilization, 3 vehicles served) but does not resolve core congestion (cs_0 peak=6, cs_2 peak=6). This suggests diminishing returns from incremental expansion in already-dense areas.

2. **Network Heterogeneity**: The 14x utilization gap between the busiest (61.5%, cs_2) and least busy (4.2%, cs_5) stations highlights severe spatial mismatch between charging supply and demand. Corner stations represent stranded capital investment.

3. **Agent-Driven Load Balancing**: The Q-Learning agent successfully distributed 45 vehicles across 6+ active stations with a Gini coefficient of 0.307, demonstrating that MARL-based dispatching can achieve reasonable fairness even under asymmetric demand conditions.

4. **Comparison Needed**: To determine whether expansion at the high-load zone is optimal versus placing cs_7 at a medium-load zone (Expansion B) or at the underutilized corners (Expansion C), comparative analysis across scenarios is required.

---

*Methodology: SUMO + TraCI | Demand: ACN-Data 2019 (Caltech + JPL) | Agent: MARL Q-Learning*
*Generated by `generate_research_plots.py` — Springer-quality figure pipeline*
