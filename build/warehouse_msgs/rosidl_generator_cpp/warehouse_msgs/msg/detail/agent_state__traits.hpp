// generated from rosidl_generator_cpp/resource/idl__traits.hpp.em
// with input from warehouse_msgs:msg/AgentState.idl
// generated code does not contain a copyright notice

#ifndef WAREHOUSE_MSGS__MSG__DETAIL__AGENT_STATE__TRAITS_HPP_
#define WAREHOUSE_MSGS__MSG__DETAIL__AGENT_STATE__TRAITS_HPP_

#include <stdint.h>

#include <sstream>
#include <string>
#include <type_traits>

#include "warehouse_msgs/msg/detail/agent_state__struct.hpp"
#include "rosidl_runtime_cpp/traits.hpp"

// Include directives for member types
// Member 'pose'
#include "geometry_msgs/msg/detail/pose2_d__traits.hpp"
// Member 'v_xy'
#include "geometry_msgs/msg/detail/vector3__traits.hpp"

namespace warehouse_msgs
{

namespace msg
{

inline void to_flow_style_yaml(
  const AgentState & msg,
  std::ostream & out)
{
  out << "{";
  // member: agent_id
  {
    out << "agent_id: ";
    rosidl_generator_traits::value_to_yaml(msg.agent_id, out);
    out << ", ";
  }

  // member: pose
  {
    out << "pose: ";
    to_flow_style_yaml(msg.pose, out);
    out << ", ";
  }

  // member: v_xy
  {
    out << "v_xy: ";
    to_flow_style_yaml(msg.v_xy, out);
    out << ", ";
  }

  // member: omega
  {
    out << "omega: ";
    rosidl_generator_traits::value_to_yaml(msg.omega, out);
    out << ", ";
  }

  // member: has_active_path
  {
    out << "has_active_path: ";
    rosidl_generator_traits::value_to_yaml(msg.has_active_path, out);
    out << ", ";
  }

  // member: path_version
  {
    out << "path_version: ";
    rosidl_generator_traits::value_to_yaml(msg.path_version, out);
    out << ", ";
  }

  // member: state
  {
    out << "state: ";
    rosidl_generator_traits::value_to_yaml(msg.state, out);
    out << ", ";
  }

  // member: radius
  {
    out << "radius: ";
    rosidl_generator_traits::value_to_yaml(msg.radius, out);
  }
  out << "}";
}  // NOLINT(readability/fn_size)

inline void to_block_style_yaml(
  const AgentState & msg,
  std::ostream & out, size_t indentation = 0)
{
  // member: agent_id
  {
    if (indentation > 0) {
      out << std::string(indentation, ' ');
    }
    out << "agent_id: ";
    rosidl_generator_traits::value_to_yaml(msg.agent_id, out);
    out << "\n";
  }

  // member: pose
  {
    if (indentation > 0) {
      out << std::string(indentation, ' ');
    }
    out << "pose:\n";
    to_block_style_yaml(msg.pose, out, indentation + 2);
  }

  // member: v_xy
  {
    if (indentation > 0) {
      out << std::string(indentation, ' ');
    }
    out << "v_xy:\n";
    to_block_style_yaml(msg.v_xy, out, indentation + 2);
  }

  // member: omega
  {
    if (indentation > 0) {
      out << std::string(indentation, ' ');
    }
    out << "omega: ";
    rosidl_generator_traits::value_to_yaml(msg.omega, out);
    out << "\n";
  }

  // member: has_active_path
  {
    if (indentation > 0) {
      out << std::string(indentation, ' ');
    }
    out << "has_active_path: ";
    rosidl_generator_traits::value_to_yaml(msg.has_active_path, out);
    out << "\n";
  }

  // member: path_version
  {
    if (indentation > 0) {
      out << std::string(indentation, ' ');
    }
    out << "path_version: ";
    rosidl_generator_traits::value_to_yaml(msg.path_version, out);
    out << "\n";
  }

  // member: state
  {
    if (indentation > 0) {
      out << std::string(indentation, ' ');
    }
    out << "state: ";
    rosidl_generator_traits::value_to_yaml(msg.state, out);
    out << "\n";
  }

  // member: radius
  {
    if (indentation > 0) {
      out << std::string(indentation, ' ');
    }
    out << "radius: ";
    rosidl_generator_traits::value_to_yaml(msg.radius, out);
    out << "\n";
  }
}  // NOLINT(readability/fn_size)

inline std::string to_yaml(const AgentState & msg, bool use_flow_style = false)
{
  std::ostringstream out;
  if (use_flow_style) {
    to_flow_style_yaml(msg, out);
  } else {
    to_block_style_yaml(msg, out);
  }
  return out.str();
}

}  // namespace msg

}  // namespace warehouse_msgs

namespace rosidl_generator_traits
{

[[deprecated("use warehouse_msgs::msg::to_block_style_yaml() instead")]]
inline void to_yaml(
  const warehouse_msgs::msg::AgentState & msg,
  std::ostream & out, size_t indentation = 0)
{
  warehouse_msgs::msg::to_block_style_yaml(msg, out, indentation);
}

[[deprecated("use warehouse_msgs::msg::to_yaml() instead")]]
inline std::string to_yaml(const warehouse_msgs::msg::AgentState & msg)
{
  return warehouse_msgs::msg::to_yaml(msg);
}

template<>
inline const char * data_type<warehouse_msgs::msg::AgentState>()
{
  return "warehouse_msgs::msg::AgentState";
}

template<>
inline const char * name<warehouse_msgs::msg::AgentState>()
{
  return "warehouse_msgs/msg/AgentState";
}

template<>
struct has_fixed_size<warehouse_msgs::msg::AgentState>
  : std::integral_constant<bool, has_fixed_size<geometry_msgs::msg::Pose2D>::value && has_fixed_size<geometry_msgs::msg::Vector3>::value> {};

template<>
struct has_bounded_size<warehouse_msgs::msg::AgentState>
  : std::integral_constant<bool, has_bounded_size<geometry_msgs::msg::Pose2D>::value && has_bounded_size<geometry_msgs::msg::Vector3>::value> {};

template<>
struct is_message<warehouse_msgs::msg::AgentState>
  : std::true_type {};

}  // namespace rosidl_generator_traits

#endif  // WAREHOUSE_MSGS__MSG__DETAIL__AGENT_STATE__TRAITS_HPP_
