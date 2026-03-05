// generated from rosidl_typesupport_introspection_c/resource/idl__type_support.c.em
// with input from warehouse_msgs:msg/AgentsStateArray.idl
// generated code does not contain a copyright notice

#include <stddef.h>
#include "warehouse_msgs/msg/detail/agents_state_array__rosidl_typesupport_introspection_c.h"
#include "warehouse_msgs/msg/rosidl_typesupport_introspection_c__visibility_control.h"
#include "rosidl_typesupport_introspection_c/field_types.h"
#include "rosidl_typesupport_introspection_c/identifier.h"
#include "rosidl_typesupport_introspection_c/message_introspection.h"
#include "warehouse_msgs/msg/detail/agents_state_array__functions.h"
#include "warehouse_msgs/msg/detail/agents_state_array__struct.h"


// Include directives for member types
// Member `header`
#include "std_msgs/msg/header.h"
// Member `header`
#include "std_msgs/msg/detail/header__rosidl_typesupport_introspection_c.h"
// Member `map_hash`
#include "rosidl_runtime_c/string_functions.h"
// Member `states`
#include "warehouse_msgs/msg/agent_state.h"
// Member `states`
#include "warehouse_msgs/msg/detail/agent_state__rosidl_typesupport_introspection_c.h"

#ifdef __cplusplus
extern "C"
{
#endif

void warehouse_msgs__msg__AgentsStateArray__rosidl_typesupport_introspection_c__AgentsStateArray_init_function(
  void * message_memory, enum rosidl_runtime_c__message_initialization _init)
{
  // TODO(karsten1987): initializers are not yet implemented for typesupport c
  // see https://github.com/ros2/ros2/issues/397
  (void) _init;
  warehouse_msgs__msg__AgentsStateArray__init(message_memory);
}

void warehouse_msgs__msg__AgentsStateArray__rosidl_typesupport_introspection_c__AgentsStateArray_fini_function(void * message_memory)
{
  warehouse_msgs__msg__AgentsStateArray__fini(message_memory);
}

size_t warehouse_msgs__msg__AgentsStateArray__rosidl_typesupport_introspection_c__size_function__AgentsStateArray__states(
  const void * untyped_member)
{
  const warehouse_msgs__msg__AgentState__Sequence * member =
    (const warehouse_msgs__msg__AgentState__Sequence *)(untyped_member);
  return member->size;
}

const void * warehouse_msgs__msg__AgentsStateArray__rosidl_typesupport_introspection_c__get_const_function__AgentsStateArray__states(
  const void * untyped_member, size_t index)
{
  const warehouse_msgs__msg__AgentState__Sequence * member =
    (const warehouse_msgs__msg__AgentState__Sequence *)(untyped_member);
  return &member->data[index];
}

void * warehouse_msgs__msg__AgentsStateArray__rosidl_typesupport_introspection_c__get_function__AgentsStateArray__states(
  void * untyped_member, size_t index)
{
  warehouse_msgs__msg__AgentState__Sequence * member =
    (warehouse_msgs__msg__AgentState__Sequence *)(untyped_member);
  return &member->data[index];
}

void warehouse_msgs__msg__AgentsStateArray__rosidl_typesupport_introspection_c__fetch_function__AgentsStateArray__states(
  const void * untyped_member, size_t index, void * untyped_value)
{
  const warehouse_msgs__msg__AgentState * item =
    ((const warehouse_msgs__msg__AgentState *)
    warehouse_msgs__msg__AgentsStateArray__rosidl_typesupport_introspection_c__get_const_function__AgentsStateArray__states(untyped_member, index));
  warehouse_msgs__msg__AgentState * value =
    (warehouse_msgs__msg__AgentState *)(untyped_value);
  *value = *item;
}

void warehouse_msgs__msg__AgentsStateArray__rosidl_typesupport_introspection_c__assign_function__AgentsStateArray__states(
  void * untyped_member, size_t index, const void * untyped_value)
{
  warehouse_msgs__msg__AgentState * item =
    ((warehouse_msgs__msg__AgentState *)
    warehouse_msgs__msg__AgentsStateArray__rosidl_typesupport_introspection_c__get_function__AgentsStateArray__states(untyped_member, index));
  const warehouse_msgs__msg__AgentState * value =
    (const warehouse_msgs__msg__AgentState *)(untyped_value);
  *item = *value;
}

bool warehouse_msgs__msg__AgentsStateArray__rosidl_typesupport_introspection_c__resize_function__AgentsStateArray__states(
  void * untyped_member, size_t size)
{
  warehouse_msgs__msg__AgentState__Sequence * member =
    (warehouse_msgs__msg__AgentState__Sequence *)(untyped_member);
  warehouse_msgs__msg__AgentState__Sequence__fini(member);
  return warehouse_msgs__msg__AgentState__Sequence__init(member, size);
}

static rosidl_typesupport_introspection_c__MessageMember warehouse_msgs__msg__AgentsStateArray__rosidl_typesupport_introspection_c__AgentsStateArray_message_member_array[6] = {
  {
    "header",  // name
    rosidl_typesupport_introspection_c__ROS_TYPE_MESSAGE,  // type
    0,  // upper bound of string
    NULL,  // members of sub message (initialized later)
    false,  // is array
    0,  // array size
    false,  // is upper bound
    offsetof(warehouse_msgs__msg__AgentsStateArray, header),  // bytes offset in struct
    NULL,  // default value
    NULL,  // size() function pointer
    NULL,  // get_const(index) function pointer
    NULL,  // get(index) function pointer
    NULL,  // fetch(index, &value) function pointer
    NULL,  // assign(index, value) function pointer
    NULL  // resize(index) function pointer
  },
  {
    "tick_index",  // name
    rosidl_typesupport_introspection_c__ROS_TYPE_UINT32,  // type
    0,  // upper bound of string
    NULL,  // members of sub message
    false,  // is array
    0,  // array size
    false,  // is upper bound
    offsetof(warehouse_msgs__msg__AgentsStateArray, tick_index),  // bytes offset in struct
    NULL,  // default value
    NULL,  // size() function pointer
    NULL,  // get_const(index) function pointer
    NULL,  // get(index) function pointer
    NULL,  // fetch(index, &value) function pointer
    NULL,  // assign(index, value) function pointer
    NULL  // resize(index) function pointer
  },
  {
    "dt",  // name
    rosidl_typesupport_introspection_c__ROS_TYPE_FLOAT,  // type
    0,  // upper bound of string
    NULL,  // members of sub message
    false,  // is array
    0,  // array size
    false,  // is upper bound
    offsetof(warehouse_msgs__msg__AgentsStateArray, dt),  // bytes offset in struct
    NULL,  // default value
    NULL,  // size() function pointer
    NULL,  // get_const(index) function pointer
    NULL,  // get(index) function pointer
    NULL,  // fetch(index, &value) function pointer
    NULL,  // assign(index, value) function pointer
    NULL  // resize(index) function pointer
  },
  {
    "map_hash",  // name
    rosidl_typesupport_introspection_c__ROS_TYPE_STRING,  // type
    0,  // upper bound of string
    NULL,  // members of sub message
    false,  // is array
    0,  // array size
    false,  // is upper bound
    offsetof(warehouse_msgs__msg__AgentsStateArray, map_hash),  // bytes offset in struct
    NULL,  // default value
    NULL,  // size() function pointer
    NULL,  // get_const(index) function pointer
    NULL,  // get(index) function pointer
    NULL,  // fetch(index, &value) function pointer
    NULL,  // assign(index, value) function pointer
    NULL  // resize(index) function pointer
  },
  {
    "map_version",  // name
    rosidl_typesupport_introspection_c__ROS_TYPE_UINT32,  // type
    0,  // upper bound of string
    NULL,  // members of sub message
    false,  // is array
    0,  // array size
    false,  // is upper bound
    offsetof(warehouse_msgs__msg__AgentsStateArray, map_version),  // bytes offset in struct
    NULL,  // default value
    NULL,  // size() function pointer
    NULL,  // get_const(index) function pointer
    NULL,  // get(index) function pointer
    NULL,  // fetch(index, &value) function pointer
    NULL,  // assign(index, value) function pointer
    NULL  // resize(index) function pointer
  },
  {
    "states",  // name
    rosidl_typesupport_introspection_c__ROS_TYPE_MESSAGE,  // type
    0,  // upper bound of string
    NULL,  // members of sub message (initialized later)
    true,  // is array
    0,  // array size
    false,  // is upper bound
    offsetof(warehouse_msgs__msg__AgentsStateArray, states),  // bytes offset in struct
    NULL,  // default value
    warehouse_msgs__msg__AgentsStateArray__rosidl_typesupport_introspection_c__size_function__AgentsStateArray__states,  // size() function pointer
    warehouse_msgs__msg__AgentsStateArray__rosidl_typesupport_introspection_c__get_const_function__AgentsStateArray__states,  // get_const(index) function pointer
    warehouse_msgs__msg__AgentsStateArray__rosidl_typesupport_introspection_c__get_function__AgentsStateArray__states,  // get(index) function pointer
    warehouse_msgs__msg__AgentsStateArray__rosidl_typesupport_introspection_c__fetch_function__AgentsStateArray__states,  // fetch(index, &value) function pointer
    warehouse_msgs__msg__AgentsStateArray__rosidl_typesupport_introspection_c__assign_function__AgentsStateArray__states,  // assign(index, value) function pointer
    warehouse_msgs__msg__AgentsStateArray__rosidl_typesupport_introspection_c__resize_function__AgentsStateArray__states  // resize(index) function pointer
  }
};

static const rosidl_typesupport_introspection_c__MessageMembers warehouse_msgs__msg__AgentsStateArray__rosidl_typesupport_introspection_c__AgentsStateArray_message_members = {
  "warehouse_msgs__msg",  // message namespace
  "AgentsStateArray",  // message name
  6,  // number of fields
  sizeof(warehouse_msgs__msg__AgentsStateArray),
  warehouse_msgs__msg__AgentsStateArray__rosidl_typesupport_introspection_c__AgentsStateArray_message_member_array,  // message members
  warehouse_msgs__msg__AgentsStateArray__rosidl_typesupport_introspection_c__AgentsStateArray_init_function,  // function to initialize message memory (memory has to be allocated)
  warehouse_msgs__msg__AgentsStateArray__rosidl_typesupport_introspection_c__AgentsStateArray_fini_function  // function to terminate message instance (will not free memory)
};

// this is not const since it must be initialized on first access
// since C does not allow non-integral compile-time constants
static rosidl_message_type_support_t warehouse_msgs__msg__AgentsStateArray__rosidl_typesupport_introspection_c__AgentsStateArray_message_type_support_handle = {
  0,
  &warehouse_msgs__msg__AgentsStateArray__rosidl_typesupport_introspection_c__AgentsStateArray_message_members,
  get_message_typesupport_handle_function,
};

ROSIDL_TYPESUPPORT_INTROSPECTION_C_EXPORT_warehouse_msgs
const rosidl_message_type_support_t *
ROSIDL_TYPESUPPORT_INTERFACE__MESSAGE_SYMBOL_NAME(rosidl_typesupport_introspection_c, warehouse_msgs, msg, AgentsStateArray)() {
  warehouse_msgs__msg__AgentsStateArray__rosidl_typesupport_introspection_c__AgentsStateArray_message_member_array[0].members_ =
    ROSIDL_TYPESUPPORT_INTERFACE__MESSAGE_SYMBOL_NAME(rosidl_typesupport_introspection_c, std_msgs, msg, Header)();
  warehouse_msgs__msg__AgentsStateArray__rosidl_typesupport_introspection_c__AgentsStateArray_message_member_array[5].members_ =
    ROSIDL_TYPESUPPORT_INTERFACE__MESSAGE_SYMBOL_NAME(rosidl_typesupport_introspection_c, warehouse_msgs, msg, AgentState)();
  if (!warehouse_msgs__msg__AgentsStateArray__rosidl_typesupport_introspection_c__AgentsStateArray_message_type_support_handle.typesupport_identifier) {
    warehouse_msgs__msg__AgentsStateArray__rosidl_typesupport_introspection_c__AgentsStateArray_message_type_support_handle.typesupport_identifier =
      rosidl_typesupport_introspection_c__identifier;
  }
  return &warehouse_msgs__msg__AgentsStateArray__rosidl_typesupport_introspection_c__AgentsStateArray_message_type_support_handle;
}
#ifdef __cplusplus
}
#endif
