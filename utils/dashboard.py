import tkinter as tk

class StationDashboard:
    def __init__(self, station_ids):
        self.root = tk.Tk()
        self.root.title("Charging Station Status")
        self.root.geometry("400x300")
        self.root.attributes("-topmost", True)
        
        self.labels = {}
        
        # Header
        tk.Label(self.root, text="STATION", font=("Arial", 12, "bold")).grid(row=0, column=0, padx=10, pady=5)
        tk.Label(self.root, text="CHARGING", font=("Arial", 12, "bold"), fg="cyan").grid(row=0, column=1, padx=10, pady=5)
        tk.Label(self.root, text="WAITING", font=("Arial", 12, "bold"), fg="orange").grid(row=0, column=2, padx=10, pady=5)
        
        for i, sid in enumerate(station_ids):
            # Station Name
            tk.Label(self.root, text=sid, font=("Arial", 11)).grid(row=i+1, column=0, padx=10, pady=5)
            
            # Charging Count
            c_label = tk.Label(self.root, text="0", font=("Arial", 11, "bold"), fg="blue")
            c_label.grid(row=i+1, column=1, padx=10, pady=5)
            
            # Waiting Count
            w_label = tk.Label(self.root, text="0", font=("Arial", 11, "bold"), fg="red")
            w_label.grid(row=i+1, column=2, padx=10, pady=5)
            
            self.labels[sid] = {"charging": c_label, "waiting": w_label}
        
        self.root.update()

    def update(self, counts):
        """
        counts: dict {sid: {'charging': int, 'waiting': int}}
        """
        for sid, data in counts.items():
            if sid in self.labels:
                self.labels[sid]["charging"].config(text=str(data["charging"]))
                self.labels[sid]["waiting"].config(text=str(data["waiting"]))
        
        # Ensure the window remains responsive
        self.root.update_idletasks()
        self.root.update()

    def close(self):
        try:
            self.root.destroy()
        except:
            pass
