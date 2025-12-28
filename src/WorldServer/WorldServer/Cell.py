from EMapMask import *

class Cell :
    def __init__(self,cx,cy,occupied = EMapMask.UNKNOWN.value):
        self.cx = cx
        self.cy = cy
        self.occupied = occupied
        self.isCorridor = False
        self.isDoor = False

    def setOccupied(self , occupied) :
        self.occupied = occupied

    def setIsCorridor(self , isCorridor):
        self.isCorridor = isCorridor
    
    def setIsDoor(self , isDoor):
        self.isDoor = isDoor

    def getOccupied(self):
        return self.occupied

    def __str__(self):
        return ','.join(map(str,[self.cx,self.cy,self.occupied]))
