import random
import os
import sys

# Ensure sumolib is in path
if 'SUMO_HOME' in os.environ:
    tools = os.path.join(os.environ['SUMO_HOME'], 'tools')
    sys.path.append(tools)
else:
    # Just in case, though env likely checks this
    pass

import sumolib

def generate_random_routes(num_vehicles=40, output_file="routes/ev_routes.rou.xml"):
    """
    Generate random VALID routes for EVs.
    Uses sumolib to ensure start and end edges are connected.
    """
    net_file = "net/city.net.xml"
    
    if not os.path.exists(net_file):
        print(f"[RouteGenerator] Error: {net_file} not found. Cannot generate valid routes.")
        return 0

    try:
        net = sumolib.net.readNet(net_file)
    except Exception as e:
        print(f"[RouteGenerator] Error reading net: {e}")
        return 0
        
    edges = net.getEdges()
    # Filter out internal edges (start with :)
    valid_edges = [e for e in edges if not e.getID().startswith(":")]
    
    if not valid_edges:
        print("[RouteGenerator] No valid edges found!")
        return 0

    # Header
    content = """<routes>
    <vType id="electric_car" accel="1.5" decel="4.5" sigma="0.5" length="5" minGap="2.5" maxSpeed="16.67" guiShape="evehicle" emissionClass="Energy/unknown">
        <param key="has.battery.device" value="true"/>
        <param key="device.battery.capacity" value="15000"/>
        <param key="maximumPower" value="1000"/>
        <param key="mass" value="1000"/>
        <param key="frontSurfaceArea" value="2.0"/>
        <param key="airDragCoefficient" value="0.3"/>
        <param key="constantPowerIntake" value="45000"/>
        <param key="propulsionEfficiency" value="0.9"/>
    </vType>
"""
    
    count = 0
    attempts = 0
    max_attempts = num_vehicles * 5  # Limit infinite loops
    
    # Collect valid flows
    flows = []
    
    while count < num_vehicles and attempts < max_attempts:
        attempts += 1
        
        start_edge = random.choice(valid_edges)
        end_edge = random.choice(valid_edges)
        
        if start_edge == end_edge:
            continue
            
        path, cost = net.getShortestPath(start_edge, end_edge)
        
        if path:
            begin_time = random.randint(0, 30)
            end_time = begin_time + 10
            
            # Random starting charge (20% to 90% of 15,000 capacity)
            initial_charge = random.randint(3000, 13500)
            
            flow_line = f'    <flow id="ev_{count}" type="electric_car" begin="{begin_time}" end="{end_time}" number="1" from="{start_edge.getID()}" to="{end_edge.getID()}">\n'
            flow_line += f'        <param key="device.battery.charge" value="{initial_charge}"/>\n'
            flow_line += '    </flow>\n'
            
            flows.append((begin_time, flow_line))
            count += 1
            
    # Sort by departure time (begin)
    flows.sort(key=lambda x: x[0])
    
    for _, line in flows:
        content += line

    content += "</routes>"
    
    os.makedirs(os.path.dirname(output_file), exist_ok=True)
    with open(output_file, "w") as f:
        f.write(content)

    print(f"[RouteGenerator] Generated {count} validated EV flows with initial charge into {output_file}")
    return count
