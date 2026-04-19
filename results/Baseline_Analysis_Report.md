# Simulation Detailed Report: Baseline_Analysis
Date: 2026-02-20 11:07:52

## 1. Executive Summary
- **Total Vehicles**: 45
- **Vehicles that Charged**: 45 (100.0%)
- **Average Wait Time**: 4356.3 seconds
- **Max Wait Time**: 11287 seconds
- **Vehicles at Critical Battery (<10%)**: 2

## 2. Queue Dynamics
The following graph visualizes the queue lengths at each station throughout the simulation.
![Queue Graph](Baseline_Analysis_queues.png)

### Peak Queue Lengths
- **cs_0**: Peak 12 vehicles
- **cs_1**: Peak 7 vehicles
- **cs_2**: Peak 4 vehicles
- **cs_3**: Peak 3 vehicles
- **cs_4**: Peak 8 vehicles
- **cs_5**: Peak 4 vehicles
- **cs_6**: Peak 8 vehicles

## 3. Battery Profile
Average fleet battery state of charge over time.
![Battery Graph](Baseline_Analysis_battery.png)

## 4. Detailed Event Log (Anomalies)
The following vehicles experienced extreme delays or critical battery levels:

| EV ID | Wait Time (s) | Charge Time (s) | Final Bat % |
|---|---|---|---|
| BACKGROUND_0 | 7036 | 12955 | 66.5 |
| BACKGROUND_1 | 8169 | 11822 | 39.2 |
| BACKGROUND_2 | 6509 | 13482 | 70.5 |
| BACKGROUND_3 | 10185 | 9806 | 27.4 |
| BACKGROUND_4 | 11287 | 8704 | 42.9 |
| BACKGROUND_5 | 7487 | 12504 | 54.8 |
| BACKGROUND_6 | 6254 | 13737 | 56.1 |
| BACKGROUND_7 | 7264 | 12727 | 22.2 |
| BACKGROUND_8 | 10349 | 9642 | 35.5 |
| BACKGROUND_9 | 6826 | 13165 | 90.9 |
| cs_1_HOTSPOT_3787 | 5474 | 5039 | 19.7 |
| cs_1_HOTSPOT_3904 | 3475 | 6921 | 50.4 |
| cs_2_HOTSPOT_3968 | 2645 | 7687 | 46.1 |
| cs_0_HOTSPOT_4096 | 3437 | 6767 | 1.8 |
| cs_2_HOTSPOT_4158 | 5209 | 4933 | 57.9 |
| cs_1_HOTSPOT_4164 | 4613 | 5523 | 58.2 |
| cs_0_HOTSPOT_4345 | 3675 | 6280 | 96.7 |
| cs_0_HOTSPOT_4492 | 4745 | 5063 | 74.6 |
| cs_3_HOTSPOT_4682 | 5753 | 3865 | 48.6 |
| cs_1_HOTSPOT_4959 | 4327 | 5014 | 100.0 |
| cs_0_HOTSPOT_5223 | 2612 | 6465 | 18.0 |
| cs_2_HOTSPOT_6097 | 3759 | 4444 | 44.5 |
| cs_2_HOTSPOT_6122 | 3078 | 5100 | 42.7 |
| cs_1_HOTSPOT_6341 | 4671 | 3288 | 19.4 |
| cs_1_HOTSPOT_6437 | 3605 | 4258 | 43.6 |
| cs_1_HOTSPOT_6661 | 3732 | 3905 | 42.1 |
| cs_1_HOTSPOT_6696 | 3436 | 4168 | 5.5 |
| cs_0_HOTSPOT_7169 | 3894 | 3237 | 100.0 |
| cs_0_HOTSPOT_7174 | 3177 | 3949 | 96.4 |
| cs_5_HOTSPOT_7344 | 3132 | 3824 | 43.6 |
| cs_5_HOTSPOT_7521 | 1762 | 5017 | 66.6 |
| cs_5_HOTSPOT_7642 | 3795 | 2863 | 33.9 |
| cs_5_HOTSPOT_7914 | 2524 | 3862 | 65.0 |
| cs_5_HOTSPOT_7959 | 2801 | 3540 | 51.0 |
| cs_4_HOTSPOT_8010 | 2647 | 3643 | 75.4 |
| cs_0_HOTSPOT_8303 | 3293 | 2704 | 26.6 |
| cs_5_HOTSPOT_8423 | 3205 | 2672 | 34.5 |
| cs_4_HOTSPOT_8504 | 1647 | 3930 | 56.7 |
| cs_4_HOTSPOT_9017 | 1686 | 3522 | 98.6 |
| cs_4_HOTSPOT_9215 | 3585 | 1500 | 32.4 |
| cs_0_HOTSPOT_9804 | 2593 | 1903 | 65.0 |
| cs_5_HOTSPOT_9889 | 2041 | 2370 | 56.4 |
| cs_3_HOTSPOT_10084 | 2163 | 2053 | 23.1 |
| cs_4_HOTSPOT_10433 | 1788 | 2079 | 23.6 |
| cs_0_HOTSPOT_13069 | 688 | 300 | 48.6 |
