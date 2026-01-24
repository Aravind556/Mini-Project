import traci

class ColorManager:
    @staticmethod
    def get_color(ev_id, ev_state=None):
        if ev_state is None:
            ev_state = {}

        # 1) If charging -> BLUE
        if ev_state.get("status") == "charging":
            return (0, 0, 255, 255)
            
        # 2) If committed/waiting -> ORANGE
        if ev_state.get("committed_station"):
            return (255, 140, 0, 255)

        # 2) Battery percentage (SUMO battery device keys)
        pct = 100.0
        try:
            # Try standard keys
            energy = traci.vehicle.getParameter(ev_id, "device.battery.actualBatteryCapacity")
            capacity = traci.vehicle.getParameter(ev_id, "device.battery.maximumBatteryCapacity")

            # Fallback
            if not energy or energy == "":
                energy = traci.vehicle.getParameter(ev_id, "device.battery.energy")
            if not capacity or capacity == "":
                capacity = traci.vehicle.getParameter(ev_id, "device.battery.capacity")

            if not energy or not capacity or float(capacity) <= 0:
                pct = 100.0
            else:
                pct = (float(energy) / float(capacity)) * 100.0
                pct = max(0.0, min(100.0, pct))
        except:
            pct = 100.0

        # 3) Thresholds
        if pct >= 70.0:
            return (0, 255, 0, 255)      # Green
        elif pct >= 30.0:
            return (255, 255, 0, 255)    # Yellow
        else:
            return (255, 0, 0, 255)      # Red
