import json
import random
import numpy as np

def calculate_counts():
    try:
        with open("station_profiles.json", "r") as f:
            profiles = json.load(f)
    except:
        return "Profiles not found"

    h_star = profiles.get("global_peak_hour", 8)
    start_hour = h_star - 1
    duration_seconds = 14400
    DEMAND_SCALE = 10.0
    STATION_MAPPING = {
        '1-1-178-824': 'cs_0',
        '1-1-193-816': 'cs_1',
        '1-1-193-820': 'cs_2',
        '1-1-179-813': 'cs_3',
        '1-1-191-808': 'cs_4',
        '1-1-191-786': 'cs_5',
        '2-39-130-564': 'cs_6',
        '2-39-128-562': 'cs_6'
    }

    random.seed(42) # Match study_new_station seed
    results = {}
    
    for station_id, hourly_lambdas in profiles["profiles"].items():
        if station_id not in STATION_MAPPING: continue
        sim_id = STATION_MAPPING[station_id]
        count = 0
        for step in range(duration_seconds):
            current_sim_hour = (start_hour * 3600 + step) // 3600
            hour_idx = int(current_sim_hour % 24)
            rate = hourly_lambdas[hour_idx] * DEMAND_SCALE
            p = rate / 3600.0
            if random.random() < p:
                count += 1
        results[sim_id] = results.get(sim_id, 0) + count
        
    return results

if __name__ == "__main__":
    print(json.dumps(calculate_counts()))
