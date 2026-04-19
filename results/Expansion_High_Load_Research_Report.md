# Research Study Report: Expansion_High_Load
*Generated: 2026-02-21 23:50:57 | Methodology: NHPP + MARL (Q-Learning)*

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
| Mean Wait Time | **82s (1.4 min)** | Avg time from station commit to charge start |
| Median Wait Time | **83s (1.4 min)** | More robust central tendency measure |
| P95 Wait Time | **150s (2.5 min)** | Worst-case experience for 95% of drivers |
| Max Wait Time | **202s (3.4 min)** | Absolute worst case |
| Gini Coefficient | **0.307** | Wait time inequality (0=equal, 1=max inequality) |
| Critical Battery (< 10%) | **0 vehicles** | Fleet energy safety margin |

## 3. Station-Level Analysis

| Station | Tier | Cars Served | Avg Queue | Peak Queue | Utilization |
|:---|:---|:---|:---|:---|:---|
| cs_0 | High | 12 | 1.33 | 6 | 61.0% |
| cs_1 | High | 7 | 0.95 | 4 | 54.8% |
| cs_2 | Medium | 9 | 1.44 | 6 | 61.5% |
| cs_3 | Medium | 4 | 0.63 | 3 | 45.6% |
| cs_4 | Medium | 10 | 0.93 | 5 | 53.9% |
| cs_5 | Low | 0 | 0.04 | 1 | 4.2% |
| cs_6 | Low | 0 | 0.05 | 1 | 4.6% |
| cs_7 | New | 3 | 0.51 | 4 | 34.4% |

**Worst Bottleneck**: `cs_0` with peak queue of **6** vehicles (avg: 1.33)

## 4. Figures

### Fig. 1: Queue Dynamics by Load Tier
Stations separated into High/Medium/Low panels for readability.
![Fig 1](Expansion_High_Load_Fig1_queue_tiers.png)

### Fig. 2: Station Utilization
Horizontal bar chart, color-coded by ACN-derived load tier.
![Fig 2](Expansion_High_Load_Fig2_utilization.png)

### Fig. 3: Wait Time Analysis
(a) Histogram with mean and P95 markers. (b) Empirical CDF.
![Fig 3](Expansion_High_Load_Fig3_wait_analysis.png)

### Fig. 4: Fleet Battery Health
Mean SoC trajectory with min-max envelope.
![Fig 4](Expansion_High_Load_Fig4_battery.png)

### Fig. 5: Hotspot Formation Detail
Deep-dive into the worst station's queue evolution.
![Fig 5](Expansion_High_Load_Fig5_hotspot.png)

### Fig. 6: Service Breakdown
Vehicles served per station, split by Hotspot vs. Background type.
![Fig 6](Expansion_High_Load_Fig6_service.png)

## 5. Statistical Summary
- **Wait Time Distribution**: Mean=1.4min, Median=1.4min, P95=2.5min
- **Gini Coefficient**: 0.307 — High inequality: some vehicles wait significantly longer
- **Utilization Spread**: 61.5% (highest) vs 4.2% (lowest active)

---
*Source: SUMO + TraCI simulation | Dataset: ACN-Data 2019 (Caltech + JPL) | Agent: Q-Learning MARL*
