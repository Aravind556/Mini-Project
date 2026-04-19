import tkinter as tk

class StationDashboard:
    def __init__(self, station_ids):
        self.root = tk.Tk()
        self.root.title("Charging Station Status")
        # Adjust height based on number of stations
        height = 150 + len(station_ids) * 40
        self.root.geometry(f"650x{height}")
        self.root.attributes("-topmost", True)
        
        self.labels = {}
        
        # Header
        tk.Label(self.root, text="STATION", font=("Arial", 12, "bold")).grid(row=0, column=0, padx=10, pady=5)
        tk.Label(self.root, text="CHARGING", font=("Arial", 12, "bold"), fg="cyan").grid(row=0, column=1, padx=10, pady=5)
        tk.Label(self.root, text="WAITING", font=("Arial", 12, "bold"), fg="orange").grid(row=0, column=2, padx=10, pady=5)
        tk.Label(self.root, text="VEHICLES", font=("Arial", 12, "bold"), fg="gray").grid(row=0, column=3, padx=10, pady=5)
        
        for i, sid in enumerate(station_ids):
            # Station Name
            tk.Label(self.root, text=sid, font=("Arial", 11)).grid(row=i+1, column=0, padx=10, pady=5)
            
            # Charging Count
            c_label = tk.Label(self.root, text="0", font=("Arial", 11, "bold"), fg="blue")
            c_label.grid(row=i+1, column=1, padx=10, pady=5)
            
            # Waiting Count
            w_label = tk.Label(self.root, text="0", font=("Arial", 11, "bold"), fg="red")
            w_label.grid(row=i+1, column=2, padx=10, pady=5)

            # Waiting List (New Column)
            w_list_label = tk.Label(self.root, text="-", font=("Arial", 9), fg="gray", wraplength=200, justify="left")
            w_list_label.grid(row=i+1, column=3, padx=10, pady=5)
            
            self.labels[sid] = {"charging": c_label, "waiting": w_label, "waiting_list": w_list_label}
        
        self.root.update()

    def update(self, counts):
        """
        counts: dict {sid: {'charging': int, 'waiting': int}}
        """
        for sid, data in counts.items():
            if sid in self.labels:
                charging_count = data.get("charging", 0)
                waiting_count = data.get("waiting", 0)
                
                # Update labels with proper values
                self.labels[sid]["charging"].config(text=str(charging_count))
                self.labels[sid]["waiting"].config(text=str(waiting_count))
                
                # Color coding for better visibility
                if charging_count > 0:
                    self.labels[sid]["charging"].config(fg="blue", font=("Arial", 11, "bold"))
                else:
                    self.labels[sid]["charging"].config(fg="gray", font=("Arial", 11))
                
                
                if waiting_count > 0:
                    self.labels[sid]["waiting"].config(fg="orange", font=("Arial", 11, "bold"))
                else:
                    self.labels[sid]["waiting"].config(fg="gray", font=("Arial", 11))
                
                # Update Waiting List
                w_list = data.get("waiting_list", [])
                list_text = ", ".join(w_list) if w_list else "-"
                self.labels[sid]["waiting_list"].config(text=list_text)

        # Ensure the window remains responsive
        self.root.update_idletasks()
        self.root.update()

    def close(self):
        try:
            self.root.destroy()
        except:
            pass
