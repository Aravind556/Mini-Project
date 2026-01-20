# Multi-EV Fleet Charging Coordination System

This project simulates a fleet of RL-based EVs in a semi-organic city network using SUMO.

## Prerequisites

1. **SUMO (Simulation of Urban MObility)**: Must be installed and `SUMO_HOME` environment variable set.
   - Download: https://eclipse.dev/sumo/
2. **Python 3.8+**

## Setup

1. Install Python dependencies:
   ```bash
   pip install -r requirements.txt
   ```

2. Build the Network:
   - Run `net/build_network.bat` (Windows) or execute the netconvert command manually.
   - This generates `net/city.net.xml`.

## Running the System

You can run the simulation wrapper:

```bash
python run_simulation.py
```

Or run modules individually:

- **Training**: `python rl/train.py`
- **Evaluation**: `python rl/evaluate.py` (Visualized)

## Project Structure

- `net/`: SUMO network source files and build script.
- `routes/`: EV flow definitions.
- `additional/`: Charging stations and traffic light logic.
- `env/`: RL Environment interfacing with SUMO via TraCI.
- `utils/`: A* Router and Station Manager logic.
- `rl/`: Training and Evaluation scripts.

## Logic Overview

- **EV Agents**: Use Tabular Q-Learning to select charging stations based on queue length and distance.
- **Routing**: Dynamic A* search accounting for congestion.
- **Stations**: Passive entities with real-time queues.
