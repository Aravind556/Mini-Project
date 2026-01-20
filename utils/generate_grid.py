import os
import random

def generate_grid(rows=8, cols=8, spacing=100.0):
    nodes = []
    edges = []
    
    # 1. Generate Nodes
    for r in range(rows):
        for c in range(cols):
            node_id = f"n_{r}_{c}"
            x = c * spacing
            y = r * spacing
            # Outer nodes traffic_light? Maybe just priority for all to speed up or traffic light at intersections
            n_type = "traffic_light" if (0 < r < rows-1 and 0 < c < cols-1) else "priority"
            nodes.append(f'    <node id="{node_id}" x="{x}" y="{y}" type="{n_type}"/>')

    # 2. Generate Edges
    # Horizontal
    for r in range(rows):
        for c in range(cols - 1):
            n1 = f"n_{r}_{c}"
            n2 = f"n_{r}_{c+1}"
            
            # Left to Right
            eid_lr = f"e_{n1}_to_{n2}"
            edges.append(f'    <edge id="{eid_lr}" from="{n1}" to="{n2}" priority="2" numLanes="2" speed="13.89"/>')
            
            # Right to Left
            eid_rl = f"e_{n2}_to_{n1}"
            edges.append(f'    <edge id="{eid_rl}" from="{n2}" to="{n1}" priority="2" numLanes="2" speed="13.89"/>')
            
    # Vertical
    for c in range(cols):
        for r in range(rows - 1):
            n1 = f"n_{r}_{c}"
            n2 = f"n_{r+1}_{c}"
            
            # Bottom to Top
            eid_bt = f"e_{n1}_to_{n2}"
            edges.append(f'    <edge id="{eid_bt}" from="{n1}" to="{n2}" priority="2" numLanes="2" speed="13.89"/>')
            
            # Top to Bottom
            eid_tb = f"e_{n2}_to_{n1}"
            edges.append(f'    <edge id="{eid_tb}" from="{n2}" to="{n1}" priority="2" numLanes="2" speed="13.89"/>')

    # Write Nodes
    with open("net/city.nod.xml", "w") as f:
        f.write("<nodes>\n")
        f.write("\n".join(nodes))
        f.write("\n</nodes>")
        
    # Write Edges
    with open("net/city.edg.xml", "w") as f:
        f.write("<edges>\n")
        f.write("\n".join(edges))
        f.write("\n</edges>")
        
    print(f"Generated {rows}x{cols} grid.")
    
    # Return some edge IDs for station placement
    # Pick mid-ish edges
    # n_3_3 to n_3_4
    mid_r = rows // 2
    mid_c = cols // 2
    
    s1_edge = f"e_n_{mid_r}_{mid_c}_to_n_{mid_r}_{mid_c+1}"
    s2_edge = f"e_n_{mid_r+1}_{mid_c+1}_to_n_{mid_r+1}_{mid_c}"
    
    return s1_edge, s2_edge

def generate_routes(edge_list_file, count=30):
    # Need to read edges back or just assume format?
    # Simple strategy: Start random flows
    # We need to know valid edges.
    
    # Read edges from file we just wrote?
    edges = []
    with open("net/city.edg.xml", "r") as f:
        for line in f:
            if "<edge id=" in line:
                start = line.find('id="') + 4
                end = line.find('"', start)
                edges.append(line[start:end])
                
    content = """<routes>
    <vType id="electric_car" accel="0.8" decel="4.5" sigma="0.5" length="5" minGap="2.5" maxSpeed="16.67" guiShape="evehicle" emissionClass="Energy/unknown">
        <param key="has.battery.device" value="true"/>
        <param key="device.battery.capacity" value="2000"/>
        <param key="device.battery.chargeLevel" value="1500"/>
        <param key="maximumPower" value="1000"/>
        <param key="mass" value="1000"/>
        <param key="frontSurfaceArea" value="2.0"/>
        <param key="airDragCoefficient" value="0.3"/>
        <param key="rotatingMass" value="0.01"/>
        <param key="radialDragCoefficient" value="0.0"/>
        <param key="rollDragCoefficient" value="0.01"/>
        <param key="constantPowerIntake" value="100"/>
        <param key="propulsionEfficiency" value="0.9"/>
        <param key="recuperationEfficiency" value="0.4"/>
        <param key="device.battery.stoppingThreshold" value="0.05"/> 
    </vType>
"""
    
    # Create flows
    # flow id="ev_X" begin="0" end="0" number="1" departPos="random_free"
    # We need 'route' or 'from/to'
    
    for i in range(count):
        start_edge = random.choice(edges)
        # We don't specify destination, let them roam? Or just a short route
        # If we specify <flow ... from="E1" to="E2"/> SUMO will find route.
        # But E2 must be reachable. In a grid, mostly yes.
        # To be safe, just start them and let 'manage_roaming' pick targets?
        # But they need an initial route.
        
        end_edge = random.choice(edges)
        while end_edge == start_edge:
             end_edge = random.choice(edges)
             
        # Use simple flow with route
        content += f'    <flow id="ev_{i}" type="electric_car" begin="0" end="10" number="1" from="{start_edge}" to="{end_edge}"/>\n'

    content += "</routes>"
    
    with open("routes/ev_routes.rou.xml", "w") as f:
        f.write(content)

if __name__ == "__main__":
    s1, s2 = generate_grid()
    generate_routes(None)
    
    # Update stations
    stations = f"""<additional>
    <!-- Charging Station 0 -->
    <chargingStation id="cs_0" lane="{s1}_0" startPos="20" endPos="30" power="8000" efficiency="0.95" rechargeDelay="0" chargeDelay="0"/>

    <!-- Charging Station 1 -->
    <chargingStation id="cs_1" lane="{s2}_0" startPos="20" endPos="30" power="8000" efficiency="0.95" rechargeDelay="0" chargeDelay="0"/>
</additional>
"""
    with open("additional/charging_stations.add.xml", "w") as f:
        f.write(stations)
        
    print("Stations placed at:", s1, s2)
    
    # Also need to update Station Manager in python
    # We will print the code intended for station_manager.py
    print("UPDATE_STATION_MANAGER_CODE")
    print(f'            "cs_0": {{ "queue": 0, "power": 20000, "edge": "{s1}", "pos": 25.0, "wait_time_per_car": 300 }},')
    print(f'            "cs_1": {{ "queue": 0, "power": 20000, "edge": "{s2}", "pos": 25.0, "wait_time_per_car": 300 }}')
