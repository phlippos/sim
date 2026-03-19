# generated from rosidl_generator_py/resource/_idl.py.em
# with input from warehouse_msgs:msg/AgentState.idl
# generated code does not contain a copyright notice


# Import statements for member types

import builtins  # noqa: E402, I100

import math  # noqa: E402, I100

import rosidl_parser.definition  # noqa: E402, I100


class Metaclass_AgentState(type):
    """Metaclass of message 'AgentState'."""

    _CREATE_ROS_MESSAGE = None
    _CONVERT_FROM_PY = None
    _CONVERT_TO_PY = None
    _DESTROY_ROS_MESSAGE = None
    _TYPE_SUPPORT = None

    __constants = {
    }

    @classmethod
    def __import_type_support__(cls):
        try:
            from rosidl_generator_py import import_type_support
            module = import_type_support('warehouse_msgs')
        except ImportError:
            import logging
            import traceback
            logger = logging.getLogger(
                'warehouse_msgs.msg.AgentState')
            logger.debug(
                'Failed to import needed modules for type support:\n' +
                traceback.format_exc())
        else:
            cls._CREATE_ROS_MESSAGE = module.create_ros_message_msg__msg__agent_state
            cls._CONVERT_FROM_PY = module.convert_from_py_msg__msg__agent_state
            cls._CONVERT_TO_PY = module.convert_to_py_msg__msg__agent_state
            cls._TYPE_SUPPORT = module.type_support_msg__msg__agent_state
            cls._DESTROY_ROS_MESSAGE = module.destroy_ros_message_msg__msg__agent_state

            from geometry_msgs.msg import Pose2D
            if Pose2D.__class__._TYPE_SUPPORT is None:
                Pose2D.__class__.__import_type_support__()

            from geometry_msgs.msg import Vector3
            if Vector3.__class__._TYPE_SUPPORT is None:
                Vector3.__class__.__import_type_support__()

    @classmethod
    def __prepare__(cls, name, bases, **kwargs):
        # list constant names here so that they appear in the help text of
        # the message class under "Data and other attributes defined here:"
        # as well as populate each message instance
        return {
        }


class AgentState(metaclass=Metaclass_AgentState):
    """Message class 'AgentState'."""

    __slots__ = [
        '_agent_id',
        '_pose',
        '_v_xy',
        '_omega',
        '_has_active_path',
        '_path_version',
        '_state',
        '_radius',
    ]

    _fields_and_field_types = {
        'agent_id': 'uint8',
        'pose': 'geometry_msgs/Pose2D',
        'v_xy': 'geometry_msgs/Vector3',
        'omega': 'float',
        'has_active_path': 'boolean',
        'path_version': 'uint32',
        'state': 'uint8',
        'radius': 'float',
    }

    SLOT_TYPES = (
        rosidl_parser.definition.BasicType('uint8'),  # noqa: E501
        rosidl_parser.definition.NamespacedType(['geometry_msgs', 'msg'], 'Pose2D'),  # noqa: E501
        rosidl_parser.definition.NamespacedType(['geometry_msgs', 'msg'], 'Vector3'),  # noqa: E501
        rosidl_parser.definition.BasicType('float'),  # noqa: E501
        rosidl_parser.definition.BasicType('boolean'),  # noqa: E501
        rosidl_parser.definition.BasicType('uint32'),  # noqa: E501
        rosidl_parser.definition.BasicType('uint8'),  # noqa: E501
        rosidl_parser.definition.BasicType('float'),  # noqa: E501
    )

    def __init__(self, **kwargs):
        assert all('_' + key in self.__slots__ for key in kwargs.keys()), \
            'Invalid arguments passed to constructor: %s' % \
            ', '.join(sorted(k for k in kwargs.keys() if '_' + k not in self.__slots__))
        self.agent_id = kwargs.get('agent_id', int())
        from geometry_msgs.msg import Pose2D
        self.pose = kwargs.get('pose', Pose2D())
        from geometry_msgs.msg import Vector3
        self.v_xy = kwargs.get('v_xy', Vector3())
        self.omega = kwargs.get('omega', float())
        self.has_active_path = kwargs.get('has_active_path', bool())
        self.path_version = kwargs.get('path_version', int())
        self.state = kwargs.get('state', int())
        self.radius = kwargs.get('radius', float())

    def __repr__(self):
        typename = self.__class__.__module__.split('.')
        typename.pop()
        typename.append(self.__class__.__name__)
        args = []
        for s, t in zip(self.__slots__, self.SLOT_TYPES):
            field = getattr(self, s)
            fieldstr = repr(field)
            # We use Python array type for fields that can be directly stored
            # in them, and "normal" sequences for everything else.  If it is
            # a type that we store in an array, strip off the 'array' portion.
            if (
                isinstance(t, rosidl_parser.definition.AbstractSequence) and
                isinstance(t.value_type, rosidl_parser.definition.BasicType) and
                t.value_type.typename in ['float', 'double', 'int8', 'uint8', 'int16', 'uint16', 'int32', 'uint32', 'int64', 'uint64']
            ):
                if len(field) == 0:
                    fieldstr = '[]'
                else:
                    assert fieldstr.startswith('array(')
                    prefix = "array('X', "
                    suffix = ')'
                    fieldstr = fieldstr[len(prefix):-len(suffix)]
            args.append(s[1:] + '=' + fieldstr)
        return '%s(%s)' % ('.'.join(typename), ', '.join(args))

    def __eq__(self, other):
        if not isinstance(other, self.__class__):
            return False
        if self.agent_id != other.agent_id:
            return False
        if self.pose != other.pose:
            return False
        if self.v_xy != other.v_xy:
            return False
        if self.omega != other.omega:
            return False
        if self.has_active_path != other.has_active_path:
            return False
        if self.path_version != other.path_version:
            return False
        if self.state != other.state:
            return False
        if self.radius != other.radius:
            return False
        return True

    @classmethod
    def get_fields_and_field_types(cls):
        from copy import copy
        return copy(cls._fields_and_field_types)

    @builtins.property
    def agent_id(self):
        """Message field 'agent_id'."""
        return self._agent_id

    @agent_id.setter
    def agent_id(self, value):
        if __debug__:
            assert \
                isinstance(value, int), \
                "The 'agent_id' field must be of type 'int'"
            assert value >= 0 and value < 256, \
                "The 'agent_id' field must be an unsigned integer in [0, 255]"
        self._agent_id = value

    @builtins.property
    def pose(self):
        """Message field 'pose'."""
        return self._pose

    @pose.setter
    def pose(self, value):
        if __debug__:
            from geometry_msgs.msg import Pose2D
            assert \
                isinstance(value, Pose2D), \
                "The 'pose' field must be a sub message of type 'Pose2D'"
        self._pose = value

    @builtins.property
    def v_xy(self):
        """Message field 'v_xy'."""
        return self._v_xy

    @v_xy.setter
    def v_xy(self, value):
        if __debug__:
            from geometry_msgs.msg import Vector3
            assert \
                isinstance(value, Vector3), \
                "The 'v_xy' field must be a sub message of type 'Vector3'"
        self._v_xy = value

    @builtins.property
    def omega(self):
        """Message field 'omega'."""
        return self._omega

    @omega.setter
    def omega(self, value):
        if __debug__:
            assert \
                isinstance(value, float), \
                "The 'omega' field must be of type 'float'"
            assert not (value < -3.402823466e+38 or value > 3.402823466e+38) or math.isinf(value), \
                "The 'omega' field must be a float in [-3.402823466e+38, 3.402823466e+38]"
        self._omega = value

    @builtins.property
    def has_active_path(self):
        """Message field 'has_active_path'."""
        return self._has_active_path

    @has_active_path.setter
    def has_active_path(self, value):
        if __debug__:
            assert \
                isinstance(value, bool), \
                "The 'has_active_path' field must be of type 'bool'"
        self._has_active_path = value

    @builtins.property
    def path_version(self):
        """Message field 'path_version'."""
        return self._path_version

    @path_version.setter
    def path_version(self, value):
        if __debug__:
            assert \
                isinstance(value, int), \
                "The 'path_version' field must be of type 'int'"
            assert value >= 0 and value < 4294967296, \
                "The 'path_version' field must be an unsigned integer in [0, 4294967295]"
        self._path_version = value

    @builtins.property
    def state(self):
        """Message field 'state'."""
        return self._state

    @state.setter
    def state(self, value):
        if __debug__:
            assert \
                isinstance(value, int), \
                "The 'state' field must be of type 'int'"
            assert value >= 0 and value < 256, \
                "The 'state' field must be an unsigned integer in [0, 255]"
        self._state = value

    @builtins.property
    def radius(self):
        """Message field 'radius'."""
        return self._radius

    @radius.setter
    def radius(self, value):
        if __debug__:
            assert \
                isinstance(value, float), \
                "The 'radius' field must be of type 'float'"
            assert not (value < -3.402823466e+38 or value > 3.402823466e+38) or math.isinf(value), \
                "The 'radius' field must be a float in [-3.402823466e+38, 3.402823466e+38]"
        self._radius = value
