# Detailed Research Study Report: Expansion_Low_Load
Date: 2026-02-21 23:30:02

## 1. Global Performance Metrics
- **Total Fleet Size**: 45 vehicles
- **Successful Charging Sessions**: 45 (100.0%)
- **Average Fleet Delay**: 8100.2 seconds per vehicle
- **Worst-Case Delay**: 12747 seconds
- **Energy Deficit Risk**: 0 vehicles ended with <10% battery

## 2. Charging Station Bottleneck Analysis
| Station ID | Unique Cars Served | Avg Queue | Max Queue | Utilization % |
|------------|---------------------|-----------|-----------|---------------|
| cs_0 | 34 | 1.49 | 6 | 69.7% |
| cs_1 | 30 | 0.94 | 4 | 55.6% |
| cs_2 | 32 | 1.38 | 6 | 55.9% |
| cs_3 | 16 | 0.45 | 3 | 32.3% |
| cs_4 | 28 | 1.07 | 6 | 56.6% |
| cs_5 | 4 | 0.09 | 1 | 8.9% |
| cs_6 | 4 | 0.10 | 1 | 10.0% |
| cs_7 | 0 | 0.00 | 0 | 0.0% |
| cs_8 | 0 | 0.00 | 0 | 0.0% |
| cs_9 | 13 | 0.32 | 4 | 25.2% |

### 📊 Research Graph 4: Hotspot Formation
Detailed look at the worst station (cs_0) and its queue dynamics.
![Graph 4](Expansion_Low_Load_G4_peak_queue.png)

### 📊 Research Graph 5: Heterogeneous Utilization
Comparison of High, Medium, and Low load station behaviors.
![Graph 5](Expansion_Low_Load_G5_utilization_time.png)

## 3. Waiting Time Distribution
Crucial for understanding the impact on infrastructure and driver frustration.
![Graph 6](Expansion_Low_Load_G6_wait_distribution.png)

## 4. Fleet Battery Health
![Battery Graph](Expansion_Low_Load_battery.png)

## 5. Critical Failures & Anomalies
Vehicles that experienced extreme wait times (>600s) or critical battery depletion (<5%):

| EV ID | Wait Time (s) | Final Battery % | Status |
|---|---|---|---|
| BACKGROUND_0 | 12710 | 50.0 | EXTREME DELAY |
| BACKGROUND_1 | 12739 | 48.1 | EXTREME DELAY |
| BACKGROUND_2 | 12745 | 45.5 | EXTREME DELAY |
| BACKGROUND_3 | 12736 | 44.7 | EXTREME DELAY |
| BACKGROUND_4 | 12727 | 47.1 | EXTREME DELAY |
| BACKGROUND_5 | 12747 | 52.2 | EXTREME DELAY |
| BACKGROUND_6 | 12718 | 52.6 | EXTREME DELAY |
| BACKGROUND_7 | 12694 | 65.0 | EXTREME DELAY |
| BACKGROUND_8 | 12711 | 59.2 | EXTREME DELAY |
| BACKGROUND_9 | 12732 | 54.3 | EXTREME DELAY |
| cs_1_HOTSPOT_3783 | 9483 | 59.8 | EXTREME DELAY |
| cs_1_HOTSPOT_3900 | 9418 | 52.8 | EXTREME DELAY |
| cs_4_HOTSPOT_3964 | 9321 | 64.6 | EXTREME DELAY |
| cs_0_HOTSPOT_4092 | 9206 | 63.5 | EXTREME DELAY |
| cs_4_HOTSPOT_4154 | 9185 | 55.5 | EXTREME DELAY |
| cs_1_HOTSPOT_4160 | 9158 | 69.3 | EXTREME DELAY |
| cs_0_HOTSPOT_4341 | 8929 | 93.6 | EXTREME DELAY |
| cs_0_HOTSPOT_4488 | 8804 | 91.3 | EXTREME DELAY |
| cs_2_HOTSPOT_4678 | 8479 | 95.0 | EXTREME DELAY |
| cs_1_HOTSPOT_4955 | 8575 | 32.5 | EXTREME DELAY |
| cs_0_HOTSPOT_5219 | 8372 | 28.0 | EXTREME DELAY |
| cs_4_HOTSPOT_6093 | 7440 | 89.5 | EXTREME DELAY |
| cs_4_HOTSPOT_6118 | 7479 | 71.9 | EXTREME DELAY |
| cs_1_HOTSPOT_6337 | 7271 | 83.4 | EXTREME DELAY |
| cs_1_HOTSPOT_6433 | 7143 | 98.1 | EXTREME DELAY |
| cs_1_HOTSPOT_6657 | 6981 | 86.8 | EXTREME DELAY |
| cs_1_HOTSPOT_6692 | 7124 | 28.8 | EXTREME DELAY |
| cs_0_HOTSPOT_7165 | 6668 | 37.4 | EXTREME DELAY |
| cs_0_HOTSPOT_7170 | 6653 | 37.8 | EXTREME DELAY |
| cs_4_HOTSPOT_7340 | 6537 | 40.9 | EXTREME DELAY |
| cs_4_HOTSPOT_7517 | 6347 | 48.2 | EXTREME DELAY |
| cs_4_HOTSPOT_7638 | 6253 | 46.4 | EXTREME DELAY |
| cs_4_HOTSPOT_7910 | 5967 | 68.6 | EXTREME DELAY |
| cs_4_HOTSPOT_7955 | 5916 | 69.7 | EXTREME DELAY |
| cs_3_HOTSPOT_8006 | 5862 | 73.6 | EXTREME DELAY |
| cs_4_HOTSPOT_8419 | 5442 | 97.1 | EXTREME DELAY |
| cs_0_HOTSPOT_8299 | 5428 | 97.3 | EXTREME DELAY |
| cs_3_HOTSPOT_8500 | 5460 | 67.1 | EXTREME DELAY |
| cs_3_HOTSPOT_9013 | 5156 | 25.1 | EXTREME DELAY |
| cs_3_HOTSPOT_9211 | 4944 | 43.0 | EXTREME DELAY |
| cs_0_HOTSPOT_9800 | 4359 | 69.0 | EXTREME DELAY |
| cs_4_HOTSPOT_9885 | 4220 | 91.9 | EXTREME DELAY |
| cs_2_HOTSPOT_10080 | 4077 | 82.4 | EXTREME DELAY |
| cs_3_HOTSPOT_10429 | 3932 | 32.9 | EXTREME DELAY |
| cs_0_HOTSPOT_13065 | 1661 | 43.6 | EXTREME DELAY |

## 💡 Research Support & Suggestions
To strengthen your study, consider adding these analysis dimensions:
1. **Gini Coefficient of Wait Times**: Measures the "Fairness" of the charging network. A high Gini indicates that a few users suffer significantly while others don't.
2. **Cluster Impact**: Analyze if Caltech vs JPL sites behave differently under the same global demand.
3. **P95 Latency**: Instead of average wait, focus on the 95th percentile, which is what drivers actually "feel" in worst-case scenarios.
4. **Energy Throughput**: Total kWh delivered per station vs its capacity to identify under-utilized capital investment.
