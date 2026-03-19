// generated from rosidl_generator_c/resource/idl__struct.h.em
// with input from warehouse_msgs:msg/AgentState.idl
// generated code does not contain a copyright notice

#ifndef WAREHOUSE_MSGS__MSG__DETAIL__AGENT_STATE__STRUCT_H_
#define WAREHOUSE_MSGS__MSG__DETAIL__AGENT_STATE__STRUCT_H_

#ifdef __cplusplus
extern "C"
{
#endif

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>


// Constants defined in the message

// Include directives for member types
// Member 'pose'
#include "geometry_msgs/msg/detail/pose2_d__struct.h"
// Member 'v_xy'
#include "geometry_msgs/msg/detail/vector3__struct.h"

/// Struct defined in msg/AgentState in the package warehouse_msgs.
typedef struct warehouse_msgs__msg__AgentState
{
  uint8_t agent_id;
  geometry_msgs__msg__Pose2D pose;
  geometry_msgs__msg__Vector3 v_xy;
  float omega;
  bool has_active_path;
  uint32_t path_version;
  uint8_t state;
  float radius;
} warehouse_msgs__msg__AgentState;

// Struct for a sequence of warehouse_msgs__msg__AgentState.
typedef struct warehouse_msgs__msg__AgentState__Sequence
{
  warehouse_msgs__msg__AgentState * data;
  /// The number of valid items in data
  size_t size;
  /// The number of allocated items in data
  size_t capacity;
} warehouse_msgs__msg__AgentState__Sequence;

#ifdef __cplusplus
}
#endif

#endif  // WAREHOUSE_MSGS__MSG__DETAIL__AGENT_STATE__STRUCT_H_
