import sys, os
sys.path.append(os.path.dirname(__file__))

import rclpy
from rclpy.node import Node
from rclpy.qos import QoSProfile, DurabilityPolicy, ReliabilityPolicy
from nav_msgs.msg import OccupancyGrid
from map_msgs.msg import OccupancyGridUpdate


import yaml
from collections import deque, namedtuple
import math
import hashlib
import struct

from EMapMask import *
from Cell import *
from EOrientation import *
from Config import Config

Point = namedtuple("Point", ["x", "y"])

class GridMap(Node):
    """
        Holds: Occupancy, neighbor topology, and corridor labels for doorway logic.
        Why: Single source of map truth; both router and world read the same structure.
    """

    def __init__(self ):
        super().__init__("GridMapNode")
        _map_qos = QoSProfile(
            depth=1,
            durability=DurabilityPolicy.TRANSIENT_LOCAL,
            reliability=ReliabilityPolicy.RELIABLE,
        )
        self.map_publisher = self.create_publisher(OccupancyGrid, "/map", _map_qos)
        self.freeNeighbors = dict()
        self._mapVersion = 0

    def load(self):
        mapData = GridMap.readMapYAMLFile()

        self.width = mapData["width"]
        self.height = mapData["height"]
        self.resolution = mapData["resolution"]
        self.origin: Point = Point(mapData["origin"]["x"], mapData["origin"]["y"])
        self.rotation = mapData["rotation"]
        self.data = mapData["data"]
        self.isCorridor    = [[False for j in range(self.width)] for i in range(self.height)]
        self.isCorridor2Wide = [[False for j in range(self.width)] for i in range(self.height)]
        self.isDoor        = [[False for j in range(self.width)] for i in range(self.height)]
        
        for row in range(self.height):
            for column in range(self.width):
                self.data[row][column] = Cell(column,row,self.data[row][column])
                self.maskMapHelper(self.data[row][column])

        self.BFS(0,0,[self.maskMapHelper],[self.addFreeNeighbors])
        self.flatten2DArray = list(item.occupied  for row in self.data for item in row)
        self.corridorDoorTagging()
        self._mapHash = GridMap.computeMapHash(self.data)
        self.timer = self.create_timer(0.1,self.mapPublisher)

    def getMapHash(self):
        return self._mapHash
    
    def getMapVersion(self):
        return self._mapVersion

    def mapPublisher(self):
        occupancyGrid = OccupancyGrid()
        occupancyGrid.header.stamp = self.get_clock().now().to_msg()
        occupancyGrid.header.frame_id = "map"
        occupancyGrid.info.resolution = self.resolution
        occupancyGrid.info.width = self.width
        occupancyGrid.info.height = self.height
        occupancyGrid.info.origin.position.x = self.origin.x
        occupancyGrid.info.origin.position.y = self.origin.y
        occupancyGrid.info.origin.position.z = 0.0
        occupancyGrid.info.origin.orientation.x = 0.0
        occupancyGrid.info.origin.orientation.y = 0.0
        occupancyGrid.info.origin.orientation.z = 0.0
        occupancyGrid.info.origin.orientation.w = 1.0

        occupancyGrid.data = self.flatten2DArray
        self.map_publisher.publish(occupancyGrid)

    def isFree(self , cell):
        return cell.occupied == EMapMask.FREE.value

    def neighbors(self , cell , mustFree = False):
        """
            4-neighbors (cx,cy+1),(cx,cy-1),(cx+1,cy),(cx-1,cy)
            check boundaries
            Only return neighbors that are in bounds and free.
        """
        adjacents_candidate =[
            (cell.cx + EOrientation.NORTH.value[0] , cell.cy + EOrientation.NORTH.value[1] , EOrientation.NORTH.name),
            (cell.cx + EOrientation.SOUTH.value[0] , cell.cy + EOrientation.SOUTH.value[1] , EOrientation.SOUTH.name),
            (cell.cx + EOrientation.EAST.value[0] , cell.cy + EOrientation.EAST.value[1] , EOrientation.EAST.name),
            (cell.cx + EOrientation.WEST.value[0]  , cell.cy + EOrientation.WEST.value[1] , EOrientation.WEST.name)
        ]
        adjacents = []
        for adjacent_idx in range(len(adjacents_candidate)):
            adjacent_candidate = adjacents_candidate[adjacent_idx]
            if self.inBounds(adjacent_candidate[0],adjacent_candidate[1]):
                if mustFree and not self.isFree(self.data[adjacent_candidate[1]][adjacent_candidate[0]]):
                    continue
                adjacents.append((self.data[adjacents_candidate[adjacent_idx][1]][adjacents_candidate[adjacent_idx][0]],adjacents_candidate[adjacent_idx][2]))
        return adjacents

    def cellToWorld(self, cell):
        dx = (cell.cx + 0.5) * self.resolution
        dy = (cell.cy + 0.5) * self.resolution
        xMap = self.origin.x + math.cos(self.rotation) * dx - math.sin(self.rotation) * dy
        yMap = self.origin.y + math.sin(self.rotation) * dx + math.cos(self.rotation) * dy
        return (xMap, yMap)


    def worldToCell(self, xMap, yMap):
        px = xMap - self.origin.x
        py = yMap - self.origin.y

        ux = math.cos(self.rotation) * px + math.sin(self.rotation) * py
        uy = -math.sin(self.rotation) * px + math.cos(self.rotation) * py

        cx = int(ux // self.resolution)
        cy = int(uy // self.resolution)

        if self.inBounds(cx, cy):
            return self.data[cy][cx]
        return None

    def inBounds(self , cx, cy):
        if cx < 0 or cy < 0:
            return False
        if cx > self.width - 1 or cy > self.height - 1 :
            return False
        return True

    def corridorDoorTagging(self ):
        for cell in self.freeNeighbors.keys():
            neighborsAndOrientations = self.freeNeighbors[cell]
            if self.checkIsCorridor(cell,neighborsAndOrientations):
                cell.setIsCorridor(True)
                self.isCorridor[cell.cy][cell.cx] = True
            elif self.checkIsCorridor2Wide(cell,neighborsAndOrientations):
                # FIX-06: 2-wide passage — tag as corridor with capacity-2 marker
                cell.setIsCorridor(True)
                self.isCorridor[cell.cy][cell.cx]      = True
                self.isCorridor2Wide[cell.cy][cell.cx] = True
            elif self.checkIsDoor(cell,neighborsAndOrientations):
                cell.setIsDoor(True)
                self.isDoor[cell.cy][cell.cx] = True
    
#@HELPER FUNCTIONS
    @staticmethod
    def readMapYAMLFile():
        with open(Config.__get__("MAP_FILE_PATH") , "r") as mapFile:
            return yaml.safe_load(mapFile)

    def BFS(self,startcx : int , startcy : int , nodeOps, edgeOps):
        queue = deque()
        visited = dict()

        queue.append((startcx,startcy))
        visited[(startcx,startcy)] = True

        while (len(queue) > 0) : 
            e = queue.popleft()
            cell = self.data[e[1]][e[0]]

            for nodeOp in nodeOps:
                nodeOp(cell)
            
            neighbors = self.neighbors(cell)
            for neighbor in neighbors:
                neighborCell,neighborOrientation = neighbor 
                for edgeOp in edgeOps:
                    edgeOp(cell,neighborCell,neighborOrientation)
                if not (neighborCell.cx,neighborCell.cy) in visited.keys():    
                    queue.append((neighborCell.cx,neighborCell.cy))
                    visited[(neighborCell.cx,neighborCell.cy)] = True

    def maskMapHelper(self ,cell):
        if not self.inBounds(cell.cx,cell.cy):
            return
        match cell.occupied: 
                case 0:
                    cell.setOccupied(EMapMask.FREE.value)
                case _:
                    cell.setOccupied(EMapMask.BLOCKED.value)
    def addFreeNeighbors(self , cell , neighbor , neighborOrientation):
        if self.isFree(cell) and self.isFree(neighbor):
            if not cell in self.freeNeighbors.keys():
                self.freeNeighbors.setdefault(cell,{
                        "neighbors" : [neighbor],
                        "orientations" : [neighborOrientation]
                    })
            else : 
                self.freeNeighbors[cell]["neighbors"].append(neighbor)
                self.freeNeighbors[cell]["orientations"].append(neighborOrientation)
    
    def checkIsCorridor(self,cell,neighborsAndOrientations):
        if self.inBounds(cell.cx,cell.cy):
            neighbors = neighborsAndOrientations["neighbors"]
            orientations = neighborsAndOrientations["orientations"]
            if len(neighbors) == 2:
                if len(orientations[0]) == len(orientations[1]):
                    return True
        return False

    def checkIsCorridor2Wide(self, cell, neighborsAndOrientations):
        """FIX-06: detect cells in 2-cell-wide passages.

        A 2-wide passage cell has exactly 3 free neighbours where 2 are
        collinear (both EAST/WEST = len-4, or both NORTH/SOUTH = len-5) and
        1 is perpendicular.  This covers horizontal 2-wide aisles (interior
        cells that would otherwise be missed by the strict width-1 check).
        """
        if not self.inBounds(cell.cx, cell.cy):
            return False
        neighbors    = neighborsAndOrientations["neighbors"]
        orientations = neighborsAndOrientations["orientations"]
        if len(neighbors) != 3:
            return False
        h_count = sum(1 for o in orientations if len(o) == 4)  # EAST / WEST
        v_count = sum(1 for o in orientations if len(o) == 5)  # NORTH / SOUTH
        return (h_count == 2 and v_count == 1) or (h_count == 1 and v_count == 2)

    def checkIsDoor(self,cell,neighborsAndOrientations):
        if self.inBounds(cell.cx,cell.cy):
            neighbors = neighborsAndOrientations["neighbors"]
            if len(neighbors) == 1 and self.checkIsCorridor(neighbors[0],self.freeNeighbors[neighbors[0]]):
                return True
        return False

    @staticmethod
    def computeMapHash(grid2D: list[list[Cell]]) -> str:
        h = hashlib.sha256()
        rows = len(grid2D)
        cols = len(grid2D[0]) if rows else 0
        h.update(struct.pack("<II", rows, cols))
        pack_i32 = struct.Struct("<i").pack  # signed int32
        for row in grid2D:
            for cell in row:
                v = int(cell.getOccupied())   # supports -1, 0, 100, etc.
                h.update(pack_i32(v))
        return h.hexdigest()

# Test results
    def testResult(self):
        for i in range(self.height):
            for j in range(self.width):
                print(self.isCorridor[i][j])
            print("\n")
        
        for i in range(self.height):
            for j in range(self.width):
                print(self.isDoor[i][j])
            print("\n")
        for key in self.freeNeighbors.keys():
            print(key," ",self.freeNeighbors[key]["orientations"])

    def testTransform(self):
        test_cases = [
                    {
                        "cell" : Cell(0,0),
                        "theta" : 0.0,
                        "world": (0.25,0.25),
                        "expected_inverse_cell": (0,0)
                    },
                    {
                        "cell" : Cell(1,2),
                        "theta" : math.pi / 2,
                        "world" : (-1.25,0.75),
                        "expected_inverse_cell": (1,2)
                    }
                ]
        for case_ in test_cases:
            self.rotation = case_["theta"]
            true_cell = case_["cell"]
            true_world = case_["world"]
            exp_inverse_cell = case_["expected_inverse_cell"]

            wx,wy = self.cellToWorld(true_cell)
            if round(wx,2) == true_world[0] and round(wy,2) == true_world[1]:
                print("cellToWorld passed")
            else:
                print("error in cellToWorld")
                print(wx,wy)
            
            cx,cy = self.worldToCell(true_world[0],true_world[1])
            if cx == exp_inverse_cell[0] and cy == exp_inverse_cell[1]:
                print("worldToCell passed")
            else:
                print("error in worldToCell")
                print(cx,cy)

    def testFlatten(self):
        result = self.flatten2DArray
        print(f"{result}")

def main():
    rclpy.init(args = None)
    gridmapObj = GridMap()
    gridmapObj.load( width = 4,
            height = 4,
            resolution  = 0.5,
            origin = (0,0),
            data = [
                    [1,0,2,1],
                    [1,0,2,1],
                    [1,0,2,1],
                    [1,0,2,1]
                ])
    gridmapObj.testResult()
    gridmapObj.testTransform() 
    gridmapObj.testFlatten()
    rclpy.spin(gridmapObj)
    gridmapObj.destroy()
    rclpy.shutdown()

if __name__ == "__main__":
    main()

