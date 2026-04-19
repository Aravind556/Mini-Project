# Research Study Report: Expansion_Low_Load
*Generated: 2026-02-21 23:51:07 | Methodology: NHPP + MARL (Q-Learning)*

---

## 1. Experimental Setup
- **Simulation Duration**: 15,000 steps (4.17 hours)
- **Demand Model**: Non-Homogeneous Poisson Process (NHPP), λ derived from 2019 ACN dataset
- **Fleet Size**: 45 electric vehicles (10 background + targeted hotspot arrivals)
- **Battery Config**: 15 kWh capacity, 25 kW constant drain (~36 min autonomy)
- **Agent Policy**: ε-greedy Q-Learning (ε = 0.0, exploitation-only)

## 2. Key Performance Indicators

| Metric | Value | Interpretation |
|:---|:---|:---|
| Charging Success Rate | **45/45 (100.0%)** | Fraction of fleet that completed a charge |
| Mean Wait Time | **91s (1.5 min)** | Avg time from station commit to charge start |
| Median Wait Time | **79s (1.3 min)** | More robust central tendency measure |
| P95 Wait Time | **199s (3.3 min)** | Worst-case experience for 95% of drivers |
| Max Wait Time | **234s (3.9 min)** | Absolute worst case |
| Gini Coefficient | **0.329** | Wait time inequality (0=equal, 1=max inequality) |
| Critical Battery (< 10%) | **0 vehicles** | Fleet energy safety margin |

## 3. Station-Level Analysis

| Station | Tier | Cars Served | Avg Queue | Peak Queue | Utilization |
|:---|:---|:---|:---|:---|:---|
| cs_0 | High | 12 | 1.49 | 6 | 69.7% |
| cs_1 | High | 8 | 0.94 | 4 | 55.6% |
| cs_2 | Medium | 9 | 1.38 | 6 | 55.9% |
| cs_3 | Medium | 3 | 0.45 | 3 | 32.3% |
| cs_4 | Medium | 11 | 1.07 | 6 | 56.6% |
| cs_5 | Low | 1 | 0.09 | 1 | 8.9% |
| cs_6 | Low | 1 | 0.10 | 1 | 10.0% |
| cs_9 | New | 0 | 0.32 | 4 | 25.2% |

**Worst Bottleneck**: `cs_0` with peak queue of **6** vehicles (avg: 1.49)

## 4. Figures

### Fig. 1: Queue Dynamics by Load Tier
Stations separated into High/Medium/Low panels for readability.
![Fig 1](Expansion_Low_Load_Fig1_queue_tiers.png)

### Fig. 2: Station Utilization
Horizontal bar chart, color-coded by ACN-derived load tier.
![Fig 2](Expansion_Low_Load_Fig2_utilization.png)

### Fig. 3: Wait Time Analysis
(a) Histogram with mean and P95 markers. (b) Empirical CDF.
![Fig 3](Expansion_Low_Load_Fig3_wait_analysis.png)

### Fig. 4: Fleet Battery Health
Mean SoC trajectory with min-max envelope.
![Fig 4](Expansion_Low_Load_Fig4_battery.png)

### Fig. 5: Hotspot Formation Detail
Deep-dive into the worst station's queue evolution.
![Fig 5](Expansion_Low_Load_Fig5_hotspot.png)

### Fig. 6: Service Breakdown
Vehicles served per station, split by Hotspot vs. Background type.
![Fig 6](Expansion_Low_Load_Fig6_service.png)

## 5. Statistical Summary
- **Wait Time Distribution**: Mean=1.5min, Median=1.3min, P95=3.3min
- **Gini Coefficient**: 0.329 — High inequality: some vehicles wait significantly longer
- **Utilization Spread**: 69.7% (highest) vs 8.9% (lowest active)

---
*Source: SUMO + TraCI simulation | Dataset: ACN-Data 2019 (Caltech + JPL) | Agent: Q-Learning MARL*
