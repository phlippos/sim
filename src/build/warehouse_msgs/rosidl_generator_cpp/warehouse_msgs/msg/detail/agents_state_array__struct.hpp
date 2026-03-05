// generated from rosidl_generator_cpp/resource/idl__struct.hpp.em
// with input from warehouse_msgs:msg/AgentsStateArray.idl
// generated code does not contain a copyright notice

#ifndef WAREHOUSE_MSGS__MSG__DETAIL__AGENTS_STATE_ARRAY__STRUCT_HPP_
#define WAREHOUSE_MSGS__MSG__DETAIL__AGENTS_STATE_ARRAY__STRUCT_HPP_

#include <algorithm>
#include <array>
#include <cstdint>
#include <memory>
#include <string>
#include <vector>

#include "rosidl_runtime_cpp/bounded_vector.hpp"
#include "rosidl_runtime_cpp/message_initialization.hpp"


// Include directives for member types
// Member 'header'
#include "std_msgs/msg/detail/header__struct.hpp"
// Member 'states'
#include "warehouse_msgs/msg/detail/agent_state__struct.hpp"

#ifndef _WIN32
# define DEPRECATED__warehouse_msgs__msg__AgentsStateArray __attribute__((deprecated))
#else
# define DEPRECATED__warehouse_msgs__msg__AgentsStateArray __declspec(deprecated)
#endif

namespace warehouse_msgs
{

namespace msg
{

// message struct
template<class ContainerAllocator>
struct AgentsStateArray_
{
  using Type = AgentsStateArray_<ContainerAllocator>;

  explicit AgentsStateArray_(rosidl_runtime_cpp::MessageInitialization _init = rosidl_runtime_cpp::MessageInitialization::ALL)
  : header(_init)
  {
    if (rosidl_runtime_cpp::MessageInitialization::ALL == _init ||
      rosidl_runtime_cpp::MessageInitialization::ZERO == _init)
    {
      this->tick_index = 0ul;
      this->dt = 0.0f;
      this->map_hash = "";
      this->map_version = 0ul;
    }
  }

  explicit AgentsStateArray_(const ContainerAllocator & _alloc, rosidl_runtime_cpp::MessageInitialization _init = rosidl_runtime_cpp::MessageInitialization::ALL)
  : header(_alloc, _init),
    map_hash(_alloc)
  {
    if (rosidl_runtime_cpp::MessageInitialization::ALL == _init ||
      rosidl_runtime_cpp::MessageInitialization::ZERO == _init)
    {
      this->tick_index = 0ul;
      this->dt = 0.0f;
      this->map_hash = "";
      this->map_version = 0ul;
    }
  }

  // field types and members
  using _header_type =
    std_msgs::msg::Header_<ContainerAllocator>;
  _header_type header;
  using _tick_index_type =
    uint32_t;
  _tick_index_type tick_index;
  using _dt_type =
    float;
  _dt_type dt;
  using _map_hash_type =
    std::basic_string<char, std::char_traits<char>, typename std::allocator_traits<ContainerAllocator>::template rebind_alloc<char>>;
  _map_hash_type map_hash;
  using _map_version_type =
    uint32_t;
  _map_version_type map_version;
  using _states_type =
    std::vector<warehouse_msgs::msg::AgentState_<ContainerAllocator>, typename std::allocator_traits<ContainerAllocator>::template rebind_alloc<warehouse_msgs::msg::AgentState_<ContainerAllocator>>>;
  _states_type states;

  // setters for named parameter idiom
  Type & set__header(
    const std_msgs::msg::Header_<ContainerAllocator> & _arg)
  {
    this->header = _arg;
    return *this;
  }
  Type & set__tick_index(
    const uint32_t & _arg)
  {
    this->tick_index = _arg;
    return *this;
  }
  Type & set__dt(
    const float & _arg)
  {
    this->dt = _arg;
    return *this;
  }
  Type & set__map_hash(
    const std::basic_string<char, std::char_traits<char>, typename std::allocator_traits<ContainerAllocator>::template rebind_alloc<char>> & _arg)
  {
    this->map_hash = _arg;
    return *this;
  }
  Type & set__map_version(
    const uint32_t & _arg)
  {
    this->map_version = _arg;
    return *this;
  }
  Type & set__states(
    const std::vector<warehouse_msgs::msg::AgentState_<ContainerAllocator>, typename std::allocator_traits<ContainerAllocator>::template rebind_alloc<warehouse_msgs::msg::AgentState_<ContainerAllocator>>> & _arg)
  {
    this->states = _arg;
    return *this;
  }

  // constant declarations

  // pointer types
  using RawPtr =
    warehouse_msgs::msg::AgentsStateArray_<ContainerAllocator> *;
  using ConstRawPtr =
    const warehouse_msgs::msg::AgentsStateArray_<ContainerAllocator> *;
  using SharedPtr =
    std::shared_ptr<warehouse_msgs::msg::AgentsStateArray_<ContainerAllocator>>;
  using ConstSharedPtr =
    std::shared_ptr<warehouse_msgs::msg::AgentsStateArray_<ContainerAllocator> const>;

  template<typename Deleter = std::default_delete<
      warehouse_msgs::msg::AgentsStateArray_<ContainerAllocator>>>
  using UniquePtrWithDeleter =
    std::unique_ptr<warehouse_msgs::msg::AgentsStateArray_<ContainerAllocator>, Deleter>;

  using UniquePtr = UniquePtrWithDeleter<>;

  template<typename Deleter = std::default_delete<
      warehouse_msgs::msg::AgentsStateArray_<ContainerAllocator>>>
  using ConstUniquePtrWithDeleter =
    std::unique_ptr<warehouse_msgs::msg::AgentsStateArray_<ContainerAllocator> const, Deleter>;
  using ConstUniquePtr = ConstUniquePtrWithDeleter<>;

  using WeakPtr =
    std::weak_ptr<warehouse_msgs::msg::AgentsStateArray_<ContainerAllocator>>;
  using ConstWeakPtr =
    std::weak_ptr<warehouse_msgs::msg::AgentsStateArray_<ContainerAllocator> const>;

  // pointer types similar to ROS 1, use SharedPtr / ConstSharedPtr instead
  // NOTE: Can't use 'using' here because GNU C++ can't parse attributes properly
  typedef DEPRECATED__warehouse_msgs__msg__AgentsStateArray
    std::shared_ptr<warehouse_msgs::msg::AgentsStateArray_<ContainerAllocator>>
    Ptr;
  typedef DEPRECATED__warehouse_msgs__msg__AgentsStateArray
    std::shared_ptr<warehouse_msgs::msg::AgentsStateArray_<ContainerAllocator> const>
    ConstPtr;

  // comparison operators
  bool operator==(const AgentsStateArray_ & other) const
  {
    if (this->header != other.header) {
      return false;
    }
    if (this->tick_index != other.tick_index) {
      return false;
    }
    if (this->dt != other.dt) {
      return false;
    }
    if (this->map_hash != other.map_hash) {
      return false;
    }
    if (this->map_version != other.map_version) {
      return false;
    }
    if (this->states != other.states) {
      return false;
    }
    return true;
  }
  bool operator!=(const AgentsStateArray_ & other) const
  {
    return !this->operator==(other);
  }
};  // struct AgentsStateArray_

// alias to use template instance with default allocator
using AgentsStateArray =
  warehouse_msgs::msg::AgentsStateArray_<std::allocator<void>>;

// constant definitions

}  // namespace msg

}  // namespace warehouse_msgs

#endif  // WAREHOUSE_MSGS__MSG__DETAIL__AGENTS_STATE_ARRAY__STRUCT_HPP_
