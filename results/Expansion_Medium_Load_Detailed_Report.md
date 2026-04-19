# Detailed Research Study Report: Expansion_Medium_Load
Date: 2026-02-21 22:21:42

## 1. Global Performance Metrics
- **Total Fleet Size**: 45 vehicles
- **Successful Charging Sessions**: 45 (100.0%)
- **Average Fleet Delay**: 7907.1 seconds per vehicle
- **Worst-Case Delay**: 12755 seconds
- **Energy Deficit Risk**: 0 vehicles ended with <10% battery

## 2. Charging Station Bottleneck Analysis
| Station ID | Unique Cars Served | Avg Queue | Max Queue | Utilization % |
|------------|---------------------|-----------|-----------|---------------|
| cs_0 | 32 | 1.32 | 5 | 63.9% |
| cs_1 | 30 | 0.96 | 5 | 52.9% |
| cs_2 | 31 | 1.77 | 7 | 65.8% |
| cs_3 | 16 | 0.40 | 3 | 31.2% |
| cs_4 | 31 | 1.56 | 7 | 69.8% |
| cs_5 | 10 | 0.24 | 2 | 21.7% |
| cs_6 | 5 | 0.12 | 2 | 10.2% |
| cs_7 | 0 | 0.00 | 0 | 0.0% |
| cs_8 | 7 | 0.17 | 2 | 15.4% |
| cs_9 | 0 | 0.00 | 0 | 0.0% |

### 📊 Research Graph 4: Hotspot Formation
Detailed look at the worst station (cs_2) and its queue dynamics.
![Graph 4](Expansion_Medium_Load_G4_peak_queue.png)

### 📊 Research Graph 5: Heterogeneous Utilization
Comparison of High, Medium, and Low load station behaviors.
![Graph 5](Expansion_Medium_Load_G5_utilization_time.png)

## 3. Waiting Time Distribution
Crucial for understanding the impact on infrastructure and driver frustration.
![Graph 6](Expansion_Medium_Load_G6_wait_distribution.png)

## 4. Fleet Battery Health
![Battery Graph](Expansion_Medium_Load_battery.png)

## 5. Critical Failures & Anomalies
Vehicles that experienced extreme wait times (>600s) or critical battery depletion (<5%):

| EV ID | Wait Time (s) | Final Battery % | Status |
|---|---|---|---|
| BACKGROUND_0 | 12755 | 36.1 | EXTREME DELAY |
| BACKGROUND_1 | 12743 | 49.7 | EXTREME DELAY |
| BACKGROUND_2 | 12736 | 47.2 | EXTREME DELAY |
| BACKGROUND_3 | 12731 | 44.7 | EXTREME DELAY |
| BACKGROUND_4 | 12720 | 52.1 | EXTREME DELAY |
| BACKGROUND_5 | 12735 | 56.5 | EXTREME DELAY |
| BACKGROUND_6 | 12716 | 51.9 | EXTREME DELAY |
| BACKGROUND_7 | 12696 | 67.6 | EXTREME DELAY |
| BACKGROUND_8 | 12716 | 55.6 | EXTREME DELAY |
| BACKGROUND_9 | 12665 | 78.6 | EXTREME DELAY |
| cs_1_HOTSPOT_3783 | 9530 | 46.1 | EXTREME DELAY |
| cs_1_HOTSPOT_3900 | 9405 | 57.9 | EXTREME DELAY |
| cs_4_HOTSPOT_3964 | 9291 | 75.3 | EXTREME DELAY |
| cs_0_HOTSPOT_4092 | 5568 | 100.0 | EXTREME DELAY |
| cs_4_HOTSPOT_4154 | 9111 | 84.6 | EXTREME DELAY |
| cs_1_HOTSPOT_4160 | 9115 | 80.6 | EXTREME DELAY |
| cs_0_HOTSPOT_4341 | 8955 | 86.5 | EXTREME DELAY |
| cs_0_HOTSPOT_4488 | 4008 | 100.0 | EXTREME DELAY |
| cs_2_HOTSPOT_4678 | 8675 | 82.2 | EXTREME DELAY |
| cs_1_HOTSPOT_4955 | 8531 | 46.1 | EXTREME DELAY |
| cs_0_HOTSPOT_5219 | 8370 | 29.8 | EXTREME DELAY |
| cs_4_HOTSPOT_6093 | 7474 | 79.2 | EXTREME DELAY |
| cs_4_HOTSPOT_6118 | 7447 | 82.5 | EXTREME DELAY |
| cs_1_HOTSPOT_6337 | 7252 | 87.2 | EXTREME DELAY |
| cs_1_HOTSPOT_6433 | 7159 | 93.6 | EXTREME DELAY |
| cs_1_HOTSPOT_6657 | 7062 | 60.6 | EXTREME DELAY |
| cs_1_HOTSPOT_6692 | 7003 | 69.5 | EXTREME DELAY |
| cs_0_HOTSPOT_7165 | 6700 | 35.5 | EXTREME DELAY |
| cs_0_HOTSPOT_7170 | 6696 | 34.5 | EXTREME DELAY |
| cs_4_HOTSPOT_7340 | 6490 | 76.9 | EXTREME DELAY |
| cs_4_HOTSPOT_7517 | 6342 | 50.6 | EXTREME DELAY |
| cs_4_HOTSPOT_7638 | 6216 | 59.9 | EXTREME DELAY |
| cs_4_HOTSPOT_7910 | 5957 | 70.9 | EXTREME DELAY |
| cs_4_HOTSPOT_7955 | 5891 | 74.9 | EXTREME DELAY |
| cs_3_HOTSPOT_8006 | 5817 | 88.1 | EXTREME DELAY |
| cs_0_HOTSPOT_8299 | 5554 | 93.7 | EXTREME DELAY |
| cs_4_HOTSPOT_8419 | 5454 | 96.0 | EXTREME DELAY |
| cs_3_HOTSPOT_8500 | 5392 | 90.1 | EXTREME DELAY |
| cs_3_HOTSPOT_9013 | 5120 | 36.3 | EXTREME DELAY |
| cs_3_HOTSPOT_9211 | 4931 | 47.5 | EXTREME DELAY |
| cs_0_HOTSPOT_9800 | 4324 | 79.8 | EXTREME DELAY |
| cs_4_HOTSPOT_9885 | 4255 | 78.3 | EXTREME DELAY |
| cs_2_HOTSPOT_10080 | 4056 | 88.7 | EXTREME DELAY |
| cs_3_HOTSPOT_10429 | 3818 | 68.9 | EXTREME DELAY |
| cs_0_HOTSPOT_13065 | 1637 | 52.4 | EXTREME DELAY |

## 💡 Research Support & Suggestions
To strengthen your study, consider adding these analysis dimensions:
1. **Gini Coefficient of Wait Times**: Measures the "Fairness" of the charging network. A high Gini indicates that a few users suffer significantly while others don't.
2. **Cluster Impact**: Analyze if Caltech vs JPL sites behave differently under the same global demand.
3. **P95 Latency**: Instead of average wait, focus on the 95th percentile, which is what drivers actually "feel" in worst-case scenarios.
4. **Energy Throughput**: Total kWh delivered per station vs its capacity to identify under-utilized capital investment.
