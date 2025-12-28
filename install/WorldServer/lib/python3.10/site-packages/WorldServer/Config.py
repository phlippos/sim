

class Config : 
    __config__ = {
        "MAP_FILE_PATH" : "..."
    }


    @staticmethod
    def __get__(key : str) -> str:
        return __config__.get(key,"None")

    @staticmethod
    def __set__(key : str , value : str) -> str:
        return __config__.setdefault(key,value)