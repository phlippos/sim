

class Config : 
    __config__ = {
        "MAP_FILE_PATH" : "/home/cihangir/ros2_ws/maps/map_10x8.yaml",
        "DELTA_TIME" : 0.1,
        "REAL_TIME_FACTOR" : 1.0 
    }


    @staticmethod
    def __get__(key : str) -> str:
        return __config__.get(key,"None")

    @staticmethod
    def __set__(key : str , value : str) -> str:
        return __config__.setdefault(key,value)
