# Expansion Scenario B: Station Near Medium-Load Zone

**Scenario**: Adding `cs_8` adjacent to medium-demand stations (`cs_3`, `cs_4`) in the secondary urban belt.
**Hypothesis**: Expanding capacity in the medium-load tier will proactively manage growth and prevent these stations from becoming new bottleneck points as the network scales.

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
| New Station | `cs_8` placed near `cs_3`/`cs_4` (Medium-load cluster) |

## 2. Key Results

### 2.1 Performance Metrics

| Metric | Value | Significance |
|:---|:---|:---|
| Charging Success Rate | **100%** (45/45) | All vehicles successfully served |
| Mean Wait Time | **98s (1.6 min)** | **+16s increase** compared to Option A |
| Median Wait Time | **95s (1.6 min)** | Slight increase in central delay |
| P95 Wait Time | **181s (3.0 min)** | **+31s increase** in worst-case experience |
| Max Wait Time | **218s (3.6 min)** | Remained under 4 minutes |
| Gini Coefficient | **0.279** | Slightly more equitable than Option A (0.307) |
| Energy Failures | **0 vehicles** | No stranding occurred |

### 2.2 Station-Level Breakdown

| Station | Tier | Vehicles Served | Avg Queue | Peak Queue | Utilization |
|:---|:---|:---|:---|:---|:---|
| cs_0 | High | 9 | 1.32 | 5 | 63.9% |
| cs_1 | High | 7 | 0.96 | 5 | 52.9% |
| cs_2 | Medium | 10 | 1.77 | 7 | 65.8% |
| cs_3 | Medium | 1 | 0.40 | 3 | 31.2% |
| cs_4 | Medium | 13 | 1.56 | 7 | 69.8% |
| cs_5 | Low | 1 | 0.24 | 2 | 21.7% |
| cs_6 | Low | 3 | 0.12 | 2 | 10.2% |
| **cs_8 (NEW)** | **Expansion** | **1** | **0.17** | **2** | **15.4%** |

## 3. Analysis & Findings

### Finding 1: cs_8 Failed to Relieve Core Bottlenecks

The new station `cs_8` only reached **15.4% utilization** and served **only 1 vehicle**. Compared to Option A (34.4% utilization for cs_7), this expansion strategy was markedly less effective at attracting traffic. This suggests that expanding the "periphery of the core" does not provide enough incentive for vehicles to deviate from the high-congestion urban center.

### Finding 2: Congestion Worsened at Secondary Hubs

A significant side effect of this placement was the spike in congestion at existing medium-load stations. Both `cs_2` and `cs_4` reached **peak queues of 7 vehicles** (higher than the peak of 6 seen in the High-Load expansion). `cs_4` reached a staggering **69.8% utilization**, becoming the busiest station in the entire network.

### Finding 3: System-Wide Latency Increased

The network-wide mean wait time rose to **1.6 minutes** (a ~20% increase from Option A's 1.4 minutes). This confirms that misplacing infrastructure leads to suboptimal global performance, even if the total capacity is identical. Drivers were forced to wait longer at `cs_2` and `cs_4` because the agent found no attractive alternative in `cs_8`.

### Finding 4: Fairness Improved Slightly (Gini = 0.279)

Counter-intuitively, the Gini coefficient was **lower (0.279)** than in Option A. This indicates that while wait times were higher on average, they were more **consistently high** across the fleet. Drivers shared the burden of congestion more equally at the core stations, rather than some getting "lucky" while others waited significantly longer.

### Finding 5: Spatial Mismatch Persists

The station `cs_3` (Medium Load) was largely bypassed (served 1 car), highlighting that even within a "Medium Load" zone, local topology and agent routing preferences create winners and losers. Placing `cs_8` near `cs_3` did not help because `cs_3` itself was not a primary bottleneck in this specific traffic flow pattern.

## 4. Supporting Figures

| Figure | Description | File |
|:---|:---|:---|
| Fig. 1 | Queue dynamics (cs_2/cs_4 peaks clearly visible) | `Expansion_Medium_Load_Fig1_queue_tiers.png` |
| Fig. 2 | Station utilization (cs_4 dominates at ~70%) | `Expansion_Medium_Load_Fig2_utilization.png` |
| Fig. 3 | Wait distribution (CDF shows slower convergence) | `Expansion_Medium_Load_Fig3_wait_analysis.png` |
| Fig. 4 | Fleet battery SoC (Min-max spread slightly tighter) | `Expansion_Medium_Load_Fig4_battery.png` |
| Fig. 5 | Hotspot formation detail (cs_2 peaked at 7 vehicles) | `Expansion_Medium_Load_Fig5_hotspot.png` |
| Fig. 6 | Service breakdown (cs_4 served most hotspot cars) | `Expansion_Medium_Load_Fig6_service.png` |

## 5. Summary Conclusion for Option B

Option B proved to be a **suboptimal expansion strategy**. By placing the new station in a medium-load zone that was not yet saturated, the infrastructure provided no relief to the high-load hotspots. Instead, the organic growth of demand overwhelmed the center, resulting in:
- **Higher delays** (1.6 min vs 1.4 min)
- **Deepening bottlenecks** (Peak 7 vs Peak 6)
- **Stranded capacity** (cs_8 only 15% used)

---

*Methodology: SUMO + TraCI | Demand: ACN-Data 2019 (Caltech + JPL) | Agent: MARL Q-Learning*
*Generated by `generate_research_plots.py` — Springer-quality figure pipeline*
