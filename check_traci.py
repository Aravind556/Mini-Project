import traci
try:
    print("Methods in traci.chargingstation:")
    print([m for m in dir(traci.chargingstation) if not m.startswith("_")])
except Exception as e:
    print(f"Error accessing traci.chargingstation: {e}")
