import traci
try:
    print("Methods in traci.lane:")
    print([m for m in dir(traci.lane) if not m.startswith("_")])
except Exception as e:
    print(f"Error: {e}")
