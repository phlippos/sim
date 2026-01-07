// generated from rosidl_generator_cpp/resource/idl__builder.hpp.em
// with input from warehouse_msgs:msg/AgentsStateArray.idl
// generated code does not contain a copyright notice

#ifndef WAREHOUSE_MSGS__MSG__DETAIL__AGENTS_STATE_ARRAY__BUILDER_HPP_
#define WAREHOUSE_MSGS__MSG__DETAIL__AGENTS_STATE_ARRAY__BUILDER_HPP_

#include <algorithm>
#include <utility>

#include "warehouse_msgs/msg/detail/agents_state_array__struct.hpp"
#include "rosidl_runtime_cpp/message_initialization.hpp"


namespace warehouse_msgs
{

namespace msg
{

namespace builder
{

class Init_AgentsStateArray_states
{
public:
  explicit Init_AgentsStateArray_states(::warehouse_msgs::msg::AgentsStateArray & msg)
  : msg_(msg)
  {}
  ::warehouse_msgs::msg::AgentsStateArray states(::warehouse_msgs::msg::AgentsStateArray::_states_type arg)
  {
    msg_.states = std::move(arg);
    return std::move(msg_);
  }

private:
  ::warehouse_msgs::msg::AgentsStateArray msg_;
};

class Init_AgentsStateArray_map_version
{
public:
  explicit Init_AgentsStateArray_map_version(::warehouse_msgs::msg::AgentsStateArray & msg)
  : msg_(msg)
  {}
  Init_AgentsStateArray_states map_version(::warehouse_msgs::msg::AgentsStateArray::_map_version_type arg)
  {
    msg_.map_version = std::move(arg);
    return Init_AgentsStateArray_states(msg_);
  }

private:
  ::warehouse_msgs::msg::AgentsStateArray msg_;
};

class Init_AgentsStateArray_map_hash
{
public:
  explicit Init_AgentsStateArray_map_hash(::warehouse_msgs::msg::AgentsStateArray & msg)
  : msg_(msg)
  {}
  Init_AgentsStateArray_map_version map_hash(::warehouse_msgs::msg::AgentsStateArray::_map_hash_type arg)
  {
    msg_.map_hash = std::move(arg);
    return Init_AgentsStateArray_map_version(msg_);
  }

private:
  ::warehouse_msgs::msg::AgentsStateArray msg_;
};

class Init_AgentsStateArray_dt
{
public:
  explicit Init_AgentsStateArray_dt(::warehouse_msgs::msg::AgentsStateArray & msg)
  : msg_(msg)
  {}
  Init_AgentsStateArray_map_hash dt(::warehouse_msgs::msg::AgentsStateArray::_dt_type arg)
  {
    msg_.dt = std::move(arg);
    return Init_AgentsStateArray_map_hash(msg_);
  }

private:
  ::warehouse_msgs::msg::AgentsStateArray msg_;
};

class Init_AgentsStateArray_tick_index
{
public:
  explicit Init_AgentsStateArray_tick_index(::warehouse_msgs::msg::AgentsStateArray & msg)
  : msg_(msg)
  {}
  Init_AgentsStateArray_dt tick_index(::warehouse_msgs::msg::AgentsStateArray::_tick_index_type arg)
  {
    msg_.tick_index = std::move(arg);
    return Init_AgentsStateArray_dt(msg_);
  }

private:
  ::warehouse_msgs::msg::AgentsStateArray msg_;
};

class Init_AgentsStateArray_header
{
public:
  Init_AgentsStateArray_header()
  : msg_(::rosidl_runtime_cpp::MessageInitialization::SKIP)
  {}
  Init_AgentsStateArray_tick_index header(::warehouse_msgs::msg::AgentsStateArray::_header_type arg)
  {
    msg_.header = std::move(arg);
    return Init_AgentsStateArray_tick_index(msg_);
  }

private:
  ::warehouse_msgs::msg::AgentsStateArray msg_;
};

}  // namespace builder

}  // namespace msg

template<typename MessageType>
auto build();

template<>
inline
auto build<::warehouse_msgs::msg::AgentsStateArray>()
{
  return warehouse_msgs::msg::builder::Init_AgentsStateArray_header();
}

}  // namespace warehouse_msgs

#endif  // WAREHOUSE_MSGS__MSG__DETAIL__AGENTS_STATE_ARRAY__BUILDER_HPP_
