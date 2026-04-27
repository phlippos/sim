

class Config : 
    __config__ = {
        "MAP_FILE_PATH" : "/home/cihangir/WareHouseSim/ros2_ws/maps/map_20x20.yaml",
        "DELTA_TIME" : 0.1,
        "REAL_TIME_FACTOR" : 1.0 
    }


    @classmethod
    def __get__(cls, key : str) -> str:
        return cls.__config__.get(key,"None")

    @classmethod
    def __set__(cls, key : str , value : str) -> str:
        vType = type(cls.__get__(key))
        cls.__config__[key] = vType(value)
        return cls.__config__[key]
