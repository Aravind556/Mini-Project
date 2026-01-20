import heapq
import math

class AStarRouter:
    def __init__(self, net):
        """
        Initialize the router with a SUMO network object (from sumolib)
        """
        self.net = net
        self.edge_costs = {}
        # Pre-compute edge lengths or other static properties
        self.build_graph()

    def build_graph(self):
        # We can cache static costs
        for edge in self.net.getEdges():
            self.edge_costs[edge.getID()] = edge.getLength()

    def update_edge_cost(self, edge_id, cost):
        """
        Update the dynamic cost of an edge (congestion + lights)
        """
        self.edge_costs[edge_id] = cost

    def get_edge_cost(self, edge_id):
        return self.edge_costs.get(edge_id, float('inf'))

    def heuristic(self, edge_from_id, edge_to_id):
        """
        Euclidean distance between the 'from' node of the start edge
        and the 'to' node of the destination edge.
        """
        try:
            edge_from = self.net.getEdge(edge_from_id)
            edge_to = self.net.getEdge(edge_to_id)
            
            # Using the 'to' node of the geometry for destination
            # and 'from' node of the current edge for position
            n1 = edge_from.getFromNode().getCoord()
            n2 = edge_to.getToNode().getCoord()
            
            return math.sqrt((n1[0] - n2[0])**2 + (n1[1] - n2[1])**2)
        except Exception:
            return 0.0

    def find_route(self, start_edge_id, end_edge_id, forbidden_edges=None):
        """
        Standard A* search 
        """
        if forbidden_edges is None:
            forbidden_edges = set()

        # Priority queue: (f_score, current_edge_id, path_list)
        open_set = []
        
        # g_score: cost from start to current
        g_scores = {start_edge_id: 0.0}
        
        h_start = self.heuristic(start_edge_id, end_edge_id)
        heapq.heappush(open_set, (h_start, start_edge_id, [start_edge_id]))
        
        visited = set()

        while open_set:
            f, current_id, path = heapq.heappop(open_set)

            if current_id == end_edge_id:
                return path

            if current_id in visited:
                continue
            visited.add(current_id)

            current_edge = self.net.getEdge(current_id)
            # Get outgoing edges
            outgoing = current_edge.getOutgoing()
            
            for conn in outgoing:
                if hasattr(conn, 'getTo'):
                    next_edge = conn.getTo()
                elif hasattr(conn, 'getID'):
                    next_edge = conn # It is likely an edge
                else:
                    continue
                    
                next_id = next_edge.getID()
                
                if next_id in forbidden_edges:
                    continue
                
                # Calculate tentative g_score
                # Cost is the cost of traversing the next_edge
                edge_cost = self.get_edge_cost(next_id)
                tentative_g = g_scores[current_id] + edge_cost
                
                if tentative_g < g_scores.get(next_id, float('inf')):
                    g_scores[next_id] = tentative_g
                    h = self.heuristic(next_id, end_edge_id)
                    f_score = tentative_g + h
                    heapq.heappush(open_set, (f_score, next_id, path + [next_id]))
                    
        return None # No path found
