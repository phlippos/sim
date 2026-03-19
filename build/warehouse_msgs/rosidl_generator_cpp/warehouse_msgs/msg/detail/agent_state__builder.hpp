// generated from rosidl_generator_cpp/resource/idl__builder.hpp.em
// with input from warehouse_msgs:msg/AgentState.idl
// generated code does not contain a copyright notice

#ifndef WAREHOUSE_MSGS__MSG__DETAIL__AGENT_STATE__BUILDER_HPP_
#define WAREHOUSE_MSGS__MSG__DETAIL__AGENT_STATE__BUILDER_HPP_

#include <algorithm>
#include <utility>

#include "warehouse_msgs/msg/detail/agent_state__struct.hpp"
#include "rosidl_runtime_cpp/message_initialization.hpp"


namespace warehouse_msgs
{

namespace msg
{

namespace builder
{

class Init_AgentState_radius
{
public:
  explicit Init_AgentState_radius(::warehouse_msgs::msg::AgentState & msg)
  : msg_(msg)
  {}
  ::warehouse_msgs::msg::AgentState radius(::warehouse_msgs::msg::AgentState::_radius_type arg)
  {
    msg_.radius = std::move(arg);
    return std::move(msg_);
  }

private:
  ::warehouse_msgs::msg::AgentState msg_;
};

class Init_AgentState_state
{
public:
  explicit Init_AgentState_state(::warehouse_msgs::msg::AgentState & msg)
  : msg_(msg)
  {}
  Init_AgentState_radius state(::warehouse_msgs::msg::AgentState::_state_type arg)
  {
    msg_.state = std::move(arg);
    return Init_AgentState_radius(msg_);
  }

private:
  ::warehouse_msgs::msg::AgentState msg_;
};

class Init_AgentState_path_version
{
public:
  explicit Init_AgentState_path_version(::warehouse_msgs::msg::AgentState & msg)
  : msg_(msg)
  {}
  Init_AgentState_state path_version(::warehouse_msgs::msg::AgentState::_path_version_type arg)
  {
    msg_.path_version = std::move(arg);
    return Init_AgentState_state(msg_);
  }

private:
  ::warehouse_msgs::msg::AgentState msg_;
};

class Init_AgentState_has_active_path
{
public:
  explicit Init_AgentState_has_active_path(::warehouse_msgs::msg::AgentState & msg)
  : msg_(msg)
  {}
  Init_AgentState_path_version has_active_path(::warehouse_msgs::msg::AgentState::_has_active_path_type arg)
  {
    msg_.has_active_path = std::move(arg);
    return Init_AgentState_path_version(msg_);
  }

private:
  ::warehouse_msgs::msg::AgentState msg_;
};

class Init_AgentState_omega
{
public:
  explicit Init_AgentState_omega(::warehouse_msgs::msg::AgentState & msg)
  : msg_(msg)
  {}
  Init_AgentState_has_active_path omega(::warehouse_msgs::msg::AgentState::_omega_type arg)
  {
    msg_.omega = std::move(arg);
    return Init_AgentState_has_active_path(msg_);
  }

private:
  ::warehouse_msgs::msg::AgentState msg_;
};

class Init_AgentState_v_xy
{
public:
  explicit Init_AgentState_v_xy(::warehouse_msgs::msg::AgentState & msg)
  : msg_(msg)
  {}
  Init_AgentState_omega v_xy(::warehouse_msgs::msg::AgentState::_v_xy_type arg)
  {
    msg_.v_xy = std::move(arg);
    return Init_AgentState_omega(msg_);
  }

private:
  ::warehouse_msgs::msg::AgentState msg_;
};

class Init_AgentState_pose
{
public:
  explicit Init_AgentState_pose(::warehouse_msgs::msg::AgentState & msg)
  : msg_(msg)
  {}
  Init_AgentState_v_xy pose(::warehouse_msgs::msg::AgentState::_pose_type arg)
  {
    msg_.pose = std::move(arg);
    return Init_AgentState_v_xy(msg_);
  }

private:
  ::warehouse_msgs::msg::AgentState msg_;
};

class Init_AgentState_agent_id
{
public:
  Init_AgentState_agent_id()
  : msg_(::rosidl_runtime_cpp::MessageInitialization::SKIP)
  {}
  Init_AgentState_pose agent_id(::warehouse_msgs::msg::AgentState::_agent_id_type arg)
  {
    msg_.agent_id = std::move(arg);
    return Init_AgentState_pose(msg_);
  }

private:
  ::warehouse_msgs::msg::AgentState msg_;
};

}  // namespace builder

}  // namespace msg

template<typename MessageType>
auto build();

template<>
inline
auto build<::warehouse_msgs::msg::AgentState>()
{
  return warehouse_msgs::msg::builder::Init_AgentState_agent_id();
}

}  // namespace warehouse_msgs

#endif  // WAREHOUSE_MSGS__MSG__DETAIL__AGENT_STATE__BUILDER_HPP_
