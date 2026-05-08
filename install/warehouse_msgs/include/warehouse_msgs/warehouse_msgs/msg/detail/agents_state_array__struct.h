// generated from rosidl_generator_c/resource/idl__struct.h.em
// with input from warehouse_msgs:msg/AgentsStateArray.idl
// generated code does not contain a copyright notice

#ifndef WAREHOUSE_MSGS__MSG__DETAIL__AGENTS_STATE_ARRAY__STRUCT_H_
#define WAREHOUSE_MSGS__MSG__DETAIL__AGENTS_STATE_ARRAY__STRUCT_H_

#ifdef __cplusplus
extern "C"
{
#endif

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>


// Constants defined in the message

// Include directives for member types
// Member 'header'
#include "std_msgs/msg/detail/header__struct.h"
// Member 'map_hash'
#include "rosidl_runtime_c/string.h"
// Member 'states'
#include "warehouse_msgs/msg/detail/agent_state__struct.h"

/// Struct defined in msg/AgentsStateArray in the package warehouse_msgs.
typedef struct warehouse_msgs__msg__AgentsStateArray
{
  std_msgs__msg__Header header;
  uint32_t tick_index;
  float dt;
  rosidl_runtime_c__String map_hash;
  uint32_t map_version;
  warehouse_msgs__msg__AgentState__Sequence states;
} warehouse_msgs__msg__AgentsStateArray;

// Struct for a sequence of warehouse_msgs__msg__AgentsStateArray.
typedef struct warehouse_msgs__msg__AgentsStateArray__Sequence
{
  warehouse_msgs__msg__AgentsStateArray * data;
  /// The number of valid items in data
  size_t size;
  /// The number of allocated items in data
  size_t capacity;
} warehouse_msgs__msg__AgentsStateArray__Sequence;

#ifdef __cplusplus
}
#endif

#endif  // WAREHOUSE_MSGS__MSG__DETAIL__AGENTS_STATE_ARRAY__STRUCT_H_
