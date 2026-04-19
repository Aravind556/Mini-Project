# Detailed Research Study Report: Expansion_High_Load
Date: 2026-02-21 20:31:29

## 1. Global Performance Metrics
- **Total Fleet Size**: 45 vehicles
- **Successful Charging Sessions**: 45 (100.0%)
- **Average Fleet Delay**: 8095.4 seconds per vehicle
- **Worst-Case Delay**: 12744 seconds
- **Energy Deficit Risk**: 0 vehicles ended with <10% battery

## 2. Charging Station Bottleneck Analysis
| Station ID | Unique Cars Served | Avg Queue | Max Queue | Utilization % |
|------------|---------------------|-----------|-----------|---------------|
| cs_0 | 32 | 1.33 | 6 | 61.0% |
| cs_1 | 29 | 0.95 | 4 | 54.8% |
| cs_2 | 34 | 1.44 | 6 | 61.5% |
| cs_3 | 16 | 0.63 | 3 | 45.6% |
| cs_4 | 26 | 0.93 | 5 | 53.9% |
| cs_5 | 2 | 0.04 | 1 | 4.2% |
| cs_6 | 2 | 0.05 | 1 | 4.6% |
| cs_7 | 19 | 0.51 | 4 | 34.4% |
| cs_8 | 0 | 0.00 | 0 | 0.0% |
| cs_9 | 0 | 0.00 | 0 | 0.0% |

### 📊 Research Graph 4: Hotspot Formation
Detailed look at the worst station (cs_0) and its queue dynamics.
![Graph 4](Expansion_High_Load_G4_peak_queue.png)

### 📊 Research Graph 5: Heterogeneous Utilization
Comparison of High, Medium, and Low load station behaviors.
![Graph 5](Expansion_High_Load_G5_utilization_time.png)

## 3. Waiting Time Distribution
Crucial for understanding the impact on infrastructure and driver frustration.
![Graph 6](Expansion_High_Load_G6_wait_distribution.png)

## 4. Fleet Battery Health
![Battery Graph](Expansion_High_Load_battery.png)

## 5. Critical Failures & Anomalies
Vehicles that experienced extreme wait times (>600s) or critical battery depletion (<5%):

| EV ID | Wait Time (s) | Final Battery % | Status |
|---|---|---|---|
| BACKGROUND_0 | 12672 | 64.9 | EXTREME DELAY |
| BACKGROUND_1 | 12698 | 66.5 | EXTREME DELAY |
| BACKGROUND_2 | 12706 | 57.9 | EXTREME DELAY |
| BACKGROUND_3 | 12744 | 41.8 | EXTREME DELAY |
| BACKGROUND_4 | 12713 | 52.8 | EXTREME DELAY |
| BACKGROUND_5 | 12730 | 56.9 | EXTREME DELAY |
| BACKGROUND_6 | 12728 | 49.3 | EXTREME DELAY |
| BACKGROUND_7 | 12694 | 65.8 | EXTREME DELAY |
| BACKGROUND_8 | 12742 | 46.7 | EXTREME DELAY |
| BACKGROUND_9 | 12720 | 57.0 | EXTREME DELAY |
| cs_1_HOTSPOT_3783 | 9518 | 52.2 | EXTREME DELAY |
| cs_1_HOTSPOT_3900 | 9443 | 42.4 | EXTREME DELAY |
| cs_4_HOTSPOT_3964 | 9320 | 66.7 | EXTREME DELAY |
| cs_0_HOTSPOT_4092 | 9194 | 69.1 | EXTREME DELAY |
| cs_4_HOTSPOT_4154 | 9114 | 81.7 | EXTREME DELAY |
| cs_1_HOTSPOT_4160 | 9131 | 75.7 | EXTREME DELAY |
| cs_0_HOTSPOT_4341 | 8970 | 80.8 | EXTREME DELAY |
| cs_0_HOTSPOT_4488 | 8800 | 93.1 | EXTREME DELAY |
| cs_2_HOTSPOT_4678 | 8634 | 93.1 | EXTREME DELAY |
| cs_1_HOTSPOT_4955 | 8476 | 63.5 | EXTREME DELAY |
| cs_0_HOTSPOT_5219 | 8372 | 28.3 | EXTREME DELAY |
| cs_4_HOTSPOT_6093 | 7493 | 73.4 | EXTREME DELAY |
| cs_4_HOTSPOT_6118 | 7468 | 76.1 | EXTREME DELAY |
| cs_1_HOTSPOT_6337 | 7269 | 80.6 | EXTREME DELAY |
| cs_1_HOTSPOT_6433 | 7174 | 88.1 | EXTREME DELAY |
| cs_1_HOTSPOT_6657 | 7004 | 79.0 | EXTREME DELAY |
| cs_1_HOTSPOT_6692 | 6909 | 97.8 | EXTREME DELAY |
| cs_0_HOTSPOT_7165 | 6684 | 43.3 | EXTREME DELAY |
| cs_0_HOTSPOT_7170 | 6683 | 34.1 | EXTREME DELAY |
| cs_4_HOTSPOT_7340 | 6514 | 47.5 | EXTREME DELAY |
| cs_4_HOTSPOT_7517 | 6387 | 34.9 | EXTREME DELAY |
| cs_4_HOTSPOT_7638 | 6230 | 56.3 | EXTREME DELAY |
| cs_4_HOTSPOT_7910 | 5967 | 66.9 | EXTREME DELAY |
| cs_4_HOTSPOT_7955 | 5914 | 68.3 | EXTREME DELAY |
| cs_3_HOTSPOT_8006 | 5822 | 87.2 | EXTREME DELAY |
| cs_0_HOTSPOT_8299 | 5574 | 86.5 | EXTREME DELAY |
| cs_4_HOTSPOT_8419 | 5478 | 86.7 | EXTREME DELAY |
| cs_3_HOTSPOT_8500 | 5394 | 88.9 | EXTREME DELAY |
| cs_3_HOTSPOT_9013 | 5136 | 31.1 | EXTREME DELAY |
| cs_3_HOTSPOT_9211 | 4928 | 48.5 | EXTREME DELAY |
| cs_0_HOTSPOT_9800 | 4351 | 71.0 | EXTREME DELAY |
| cs_4_HOTSPOT_9885 | 4269 | 75.3 | EXTREME DELAY |
| cs_2_HOTSPOT_10080 | 4076 | 82.2 | EXTREME DELAY |
| cs_3_HOTSPOT_10429 | 3813 | 71.6 | EXTREME DELAY |
| cs_0_HOTSPOT_13065 | 1637 | 51.6 | EXTREME DELAY |

## 💡 Research Support & Suggestions
To strengthen your study, consider adding these analysis dimensions:
1. **Gini Coefficient of Wait Times**: Measures the "Fairness" of the charging network. A high Gini indicates that a few users suffer significantly while others don't.
2. **Cluster Impact**: Analyze if Caltech vs JPL sites behave differently under the same global demand.
3. **P95 Latency**: Instead of average wait, focus on the 95th percentile, which is what drivers actually "feel" in worst-case scenarios.
4. **Energy Throughput**: Total kWh delivered per station vs its capacity to identify under-utilized capital investment.
