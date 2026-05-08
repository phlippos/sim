// generated from rosidl_generator_cpp/resource/idl__traits.hpp.em
// with input from warehouse_msgs:msg/AgentsStateArray.idl
// generated code does not contain a copyright notice

#ifndef WAREHOUSE_MSGS__MSG__DETAIL__AGENTS_STATE_ARRAY__TRAITS_HPP_
#define WAREHOUSE_MSGS__MSG__DETAIL__AGENTS_STATE_ARRAY__TRAITS_HPP_

#include <stdint.h>

#include <sstream>
#include <string>
#include <type_traits>

#include "warehouse_msgs/msg/detail/agents_state_array__struct.hpp"
#include "rosidl_runtime_cpp/traits.hpp"

// Include directives for member types
// Member 'header'
#include "std_msgs/msg/detail/header__traits.hpp"
// Member 'states'
#include "warehouse_msgs/msg/detail/agent_state__traits.hpp"

namespace warehouse_msgs
{

namespace msg
{

inline void to_flow_style_yaml(
  const AgentsStateArray & msg,
  std::ostream & out)
{
  out << "{";
  // member: header
  {
    out << "header: ";
    to_flow_style_yaml(msg.header, out);
    out << ", ";
  }

  // member: tick_index
  {
    out << "tick_index: ";
    rosidl_generator_traits::value_to_yaml(msg.tick_index, out);
    out << ", ";
  }

  // member: dt
  {
    out << "dt: ";
    rosidl_generator_traits::value_to_yaml(msg.dt, out);
    out << ", ";
  }

  // member: map_hash
  {
    out << "map_hash: ";
    rosidl_generator_traits::value_to_yaml(msg.map_hash, out);
    out << ", ";
  }

  // member: map_version
  {
    out << "map_version: ";
    rosidl_generator_traits::value_to_yaml(msg.map_version, out);
    out << ", ";
  }

  // member: states
  {
    if (msg.states.size() == 0) {
      out << "states: []";
    } else {
      out << "states: [";
      size_t pending_items = msg.states.size();
      for (auto item : msg.states) {
        to_flow_style_yaml(item, out);
        if (--pending_items > 0) {
          out << ", ";
        }
      }
      out << "]";
    }
  }
  out << "}";
}  // NOLINT(readability/fn_size)

inline void to_block_style_yaml(
  const AgentsStateArray & msg,
  std::ostream & out, size_t indentation = 0)
{
  // member: header
  {
    if (indentation > 0) {
      out << std::string(indentation, ' ');
    }
    out << "header:\n";
    to_block_style_yaml(msg.header, out, indentation + 2);
  }

  // member: tick_index
  {
    if (indentation > 0) {
      out << std::string(indentation, ' ');
    }
    out << "tick_index: ";
    rosidl_generator_traits::value_to_yaml(msg.tick_index, out);
    out << "\n";
  }

  // member: dt
  {
    if (indentation > 0) {
      out << std::string(indentation, ' ');
    }
    out << "dt: ";
    rosidl_generator_traits::value_to_yaml(msg.dt, out);
    out << "\n";
  }

  // member: map_hash
  {
    if (indentation > 0) {
      out << std::string(indentation, ' ');
    }
    out << "map_hash: ";
    rosidl_generator_traits::value_to_yaml(msg.map_hash, out);
    out << "\n";
  }

  // member: map_version
  {
    if (indentation > 0) {
      out << std::string(indentation, ' ');
    }
    out << "map_version: ";
    rosidl_generator_traits::value_to_yaml(msg.map_version, out);
    out << "\n";
  }

  // member: states
  {
    if (indentation > 0) {
      out << std::string(indentation, ' ');
    }
    if (msg.states.size() == 0) {
      out << "states: []\n";
    } else {
      out << "states:\n";
      for (auto item : msg.states) {
        if (indentation > 0) {
          out << std::string(indentation, ' ');
        }
        out << "-\n";
        to_block_style_yaml(item, out, indentation + 2);
      }
    }
  }
}  // NOLINT(readability/fn_size)

inline std::string to_yaml(const AgentsStateArray & msg, bool use_flow_style = false)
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
  const warehouse_msgs::msg::AgentsStateArray & msg,
  std::ostream & out, size_t indentation = 0)
{
  warehouse_msgs::msg::to_block_style_yaml(msg, out, indentation);
}

[[deprecated("use warehouse_msgs::msg::to_yaml() instead")]]
inline std::string to_yaml(const warehouse_msgs::msg::AgentsStateArray & msg)
{
  return warehouse_msgs::msg::to_yaml(msg);
}

template<>
inline const char * data_type<warehouse_msgs::msg::AgentsStateArray>()
{
  return "warehouse_msgs::msg::AgentsStateArray";
}

template<>
inline const char * name<warehouse_msgs::msg::AgentsStateArray>()
{
  return "warehouse_msgs/msg/AgentsStateArray";
}

template<>
struct has_fixed_size<warehouse_msgs::msg::AgentsStateArray>
  : std::integral_constant<bool, false> {};

template<>
struct has_bounded_size<warehouse_msgs::msg::AgentsStateArray>
  : std::integral_constant<bool, false> {};

template<>
struct is_message<warehouse_msgs::msg::AgentsStateArray>
  : std::true_type {};

}  // namespace rosidl_generator_traits

#endif  // WAREHOUSE_MSGS__MSG__DETAIL__AGENTS_STATE_ARRAY__TRAITS_HPP_
