// generated from rosidl_generator_cpp/resource/idl__struct.hpp.em
// with input from warehouse_msgs:msg/AgentState.idl
// generated code does not contain a copyright notice

#ifndef WAREHOUSE_MSGS__MSG__DETAIL__AGENT_STATE__STRUCT_HPP_
#define WAREHOUSE_MSGS__MSG__DETAIL__AGENT_STATE__STRUCT_HPP_

#include <algorithm>
#include <array>
#include <cstdint>
#include <memory>
#include <string>
#include <vector>

#include "rosidl_runtime_cpp/bounded_vector.hpp"
#include "rosidl_runtime_cpp/message_initialization.hpp"


// Include directives for member types
// Member 'pose'
#include "geometry_msgs/msg/detail/pose2_d__struct.hpp"
// Member 'v_xy'
#include "geometry_msgs/msg/detail/vector3__struct.hpp"

#ifndef _WIN32
# define DEPRECATED__warehouse_msgs__msg__AgentState __attribute__((deprecated))
#else
# define DEPRECATED__warehouse_msgs__msg__AgentState __declspec(deprecated)
#endif

namespace warehouse_msgs
{

namespace msg
{

// message struct
template<class ContainerAllocator>
struct AgentState_
{
  using Type = AgentState_<ContainerAllocator>;

  explicit AgentState_(rosidl_runtime_cpp::MessageInitialization _init = rosidl_runtime_cpp::MessageInitialization::ALL)
  : pose(_init),
    v_xy(_init)
  {
    if (rosidl_runtime_cpp::MessageInitialization::ALL == _init ||
      rosidl_runtime_cpp::MessageInitialization::ZERO == _init)
    {
      this->agent_id = 0;
      this->omega = 0.0f;
      this->has_active_path = false;
      this->path_version = 0ul;
      this->state = 0;
      this->radius = 0.0f;
    }
  }

  explicit AgentState_(const ContainerAllocator & _alloc, rosidl_runtime_cpp::MessageInitialization _init = rosidl_runtime_cpp::MessageInitialization::ALL)
  : pose(_alloc, _init),
    v_xy(_alloc, _init)
  {
    if (rosidl_runtime_cpp::MessageInitialization::ALL == _init ||
      rosidl_runtime_cpp::MessageInitialization::ZERO == _init)
    {
      this->agent_id = 0;
      this->omega = 0.0f;
      this->has_active_path = false;
      this->path_version = 0ul;
      this->state = 0;
      this->radius = 0.0f;
    }
  }

  // field types and members
  using _agent_id_type =
    uint8_t;
  _agent_id_type agent_id;
  using _pose_type =
    geometry_msgs::msg::Pose2D_<ContainerAllocator>;
  _pose_type pose;
  using _v_xy_type =
    geometry_msgs::msg::Vector3_<ContainerAllocator>;
  _v_xy_type v_xy;
  using _omega_type =
    float;
  _omega_type omega;
  using _has_active_path_type =
    bool;
  _has_active_path_type has_active_path;
  using _path_version_type =
    uint32_t;
  _path_version_type path_version;
  using _state_type =
    uint8_t;
  _state_type state;
  using _radius_type =
    float;
  _radius_type radius;

  // setters for named parameter idiom
  Type & set__agent_id(
    const uint8_t & _arg)
  {
    this->agent_id = _arg;
    return *this;
  }
  Type & set__pose(
    const geometry_msgs::msg::Pose2D_<ContainerAllocator> & _arg)
  {
    this->pose = _arg;
    return *this;
  }
  Type & set__v_xy(
    const geometry_msgs::msg::Vector3_<ContainerAllocator> & _arg)
  {
    this->v_xy = _arg;
    return *this;
  }
  Type & set__omega(
    const float & _arg)
  {
    this->omega = _arg;
    return *this;
  }
  Type & set__has_active_path(
    const bool & _arg)
  {
    this->has_active_path = _arg;
    return *this;
  }
  Type & set__path_version(
    const uint32_t & _arg)
  {
    this->path_version = _arg;
    return *this;
  }
  Type & set__state(
    const uint8_t & _arg)
  {
    this->state = _arg;
    return *this;
  }
  Type & set__radius(
    const float & _arg)
  {
    this->radius = _arg;
    return *this;
  }

  // constant declarations

  // pointer types
  using RawPtr =
    warehouse_msgs::msg::AgentState_<ContainerAllocator> *;
  using ConstRawPtr =
    const warehouse_msgs::msg::AgentState_<ContainerAllocator> *;
  using SharedPtr =
    std::shared_ptr<warehouse_msgs::msg::AgentState_<ContainerAllocator>>;
  using ConstSharedPtr =
    std::shared_ptr<warehouse_msgs::msg::AgentState_<ContainerAllocator> const>;

  template<typename Deleter = std::default_delete<
      warehouse_msgs::msg::AgentState_<ContainerAllocator>>>
  using UniquePtrWithDeleter =
    std::unique_ptr<warehouse_msgs::msg::AgentState_<ContainerAllocator>, Deleter>;

  using UniquePtr = UniquePtrWithDeleter<>;

  template<typename Deleter = std::default_delete<
      warehouse_msgs::msg::AgentState_<ContainerAllocator>>>
  using ConstUniquePtrWithDeleter =
    std::unique_ptr<warehouse_msgs::msg::AgentState_<ContainerAllocator> const, Deleter>;
  using ConstUniquePtr = ConstUniquePtrWithDeleter<>;

  using WeakPtr =
    std::weak_ptr<warehouse_msgs::msg::AgentState_<ContainerAllocator>>;
  using ConstWeakPtr =
    std::weak_ptr<warehouse_msgs::msg::AgentState_<ContainerAllocator> const>;

  // pointer types similar to ROS 1, use SharedPtr / ConstSharedPtr instead
  // NOTE: Can't use 'using' here because GNU C++ can't parse attributes properly
  typedef DEPRECATED__warehouse_msgs__msg__AgentState
    std::shared_ptr<warehouse_msgs::msg::AgentState_<ContainerAllocator>>
    Ptr;
  typedef DEPRECATED__warehouse_msgs__msg__AgentState
    std::shared_ptr<warehouse_msgs::msg::AgentState_<ContainerAllocator> const>
    ConstPtr;

  // comparison operators
  bool operator==(const AgentState_ & other) const
  {
    if (this->agent_id != other.agent_id) {
      return false;
    }
    if (this->pose != other.pose) {
      return false;
    }
    if (this->v_xy != other.v_xy) {
      return false;
    }
    if (this->omega != other.omega) {
      return false;
    }
    if (this->has_active_path != other.has_active_path) {
      return false;
    }
    if (this->path_version != other.path_version) {
      return false;
    }
    if (this->state != other.state) {
      return false;
    }
    if (this->radius != other.radius) {
      return false;
    }
    return true;
  }
  bool operator!=(const AgentState_ & other) const
  {
    return !this->operator==(other);
  }
};  // struct AgentState_

// alias to use template instance with default allocator
using AgentState =
  warehouse_msgs::msg::AgentState_<std::allocator<void>>;

// constant definitions

}  // namespace msg

}  // namespace warehouse_msgs

#endif  // WAREHOUSE_MSGS__MSG__DETAIL__AGENT_STATE__STRUCT_HPP_
