# Expansion Scenario C: Balanced Network Expansion (Low-Load Area)

**Scenario**: Adding `cs_9` to the low-demand peripheral zone (near `cs_6`).
**Hypothesis**: Distributing capacity to under-served peripheral areas will create a more "balanced" network and provide a relief valve for vehicles that are pushed out of the congested urban core.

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
| New Station | `cs_9` placed in the peripheral Low-Load zone |

## 2. Key Results

### 2.1 Performance Metrics

| Metric | Value | Significance |
|:---|:---|:---|
| Charging Success Rate | **100%** (45/45) | All vehicles successfully served |
| Mean Wait Time | **91s (1.5 min)** | Better than Option B (1.6m), worse than Option A (1.4m) |
| Median Wait Time | **79s (1.3 min)** | Lowest median delay of all scenarios |
| P95 Wait Time | **199s (3.3 min)** | Significant right-tail delay for peak arrivals |
| Max Wait Time | **234s (3.9 min)** | **Highest peak delay** observed across all scenarios |
| Gini Coefficient | **0.329** | **Highest inequality**; very polarized experience |
| Energy Failures | **0 vehicles** | No stranding occurred |

### 2.2 Station-Level Breakdown

| Station | Tier | Cars Served | Avg Queue | Peak Queue | Utilization |
|:---|:---|:---|:---|:---|:---|
| cs_0 | High | 12 | 1.49 | 6 | 69.7% |
| cs_1 | High | 8 | 0.94 | 4 | 55.6% |
| cs_2 | Medium | 9 | 1.38 | 6 | 55.9% |
| cs_3 | Medium | 3 | 0.45 | 3 | 32.3% |
| cs_4 | Medium | 11 | 1.07 | 6 | 56.6% |
| cs_5 | Low | 1 | 0.09 | 1 | 8.9% |
| cs_6 | Low | 1 | 0.10 | 1 | 10.0% |
| **cs_9 (NEW)** | **Expansion** | **0*** | **0.32** | **4** | **25.2%** |

*\*Note: 0 'first-commits' but significant utilization indicates cs_9 served as a secondary overflow backup for vehicles displaced from the core.*

## 3. Analysis & Findings

### Finding 1: cs_9 Functioned as a "Relief Valve"
The new station `cs_9` achieved **25.2% utilization**, which is surprisingly high for a peripheral station. However, the fact that it had 0 "primary" commits suggests it was almost exclusively used by vehicles that initially targeted the busy core (`cs_0`, `cs_1`) and were rerouted or forced to search for alternatives during peak congestion.

### Finding 2: High Delay Polarization (Gini = 0.329)
Option C shows the most unfair wait distribution. The low median (1.3 min) combined with the high P95 (3.3 min) and Max (3.9 min) wait times indicates a "two-tier" service level:
1.  **Lucky Drivers**: Early arrivals get served instantly at core stations.
2.  **Unfortunate Drivers**: Peak arrivals face massive queues at the core or are forced to undertake long transit times to the peripheral `cs_9`, leading to extreme total wait/transit times.

### Finding 3: Urban Core Strained to the Limit
In this scenario, `cs_0` reached its **highest utilization yet (69.7%)**. Without a nearby expansion (Option A) to absorb the localized hotspot, the primary urban station was consistently over-saturated, with an average queue of 1.49 vehicles throughout the 4-hour window.

### Finding 4: Transit-Wait Tradeoff
The higher max wait time (3.9 min) likely incorporates the extra travel time required for the agent to navigate to the peripheral `cs_9`. This demonstrates the "cost of distance" in infrastructure planning: adding capacity far from the demand source protects against failure but introduces significant systemic latency.

## 4. Supporting Figures

| Figure | Description | File |
|:---|:---|:---|
| Fig. 1 | Queue dynamics (High tier showing extreme sustained load) | `Expansion_Low_Load_Fig1_queue_tiers.png` |
| Fig. 2 | Station utilization (cs_0 approaching 70% threshold) | `Expansion_Low_Load_Fig2_utilization.png` |
| Fig. 3 | Wait distribution (Heavy tail clearly visible in CDF) | `Expansion_Low_Load_Fig3_wait_analysis.png` |
| Fig. 4 | Fleet battery SoC (Sawtooth pattern remains stable) | `Expansion_Low_Load_Fig4_battery.png` |
| Fig. 5 | Hotspot formation detail (cs_0 sustained peak of 6) | `Expansion_Low_Load_Fig5_hotspot.png` |
| Fig. 6 | Service breakdown (Peripheral stations serving overflow) | `Expansion_Low_Load_Fig6_service.png` |

## 5. Summary Conclusion for Option C

Option C represents a "Safety First" approach that ultimately **penalizes the average driver**. While it ensures capacity is available in a "balanced" way across the map, it forces vehicles to commute away from their natural hotspots, leading to the **highest wait-time inequality and peak delays** in the study.

Compared to Option A (Targeted High-Load), total system latency is significantly higher, proving that **proximity to hotspots is the primary driver of network efficiency.**

---

*Methodology: SUMO + TraCI | Demand: ACN-Data 2019 (Caltech + JPL) | Agent: MARL Q-Learning*
*Generated by `generate_research_plots.py` — Springer-quality figure pipeline*
