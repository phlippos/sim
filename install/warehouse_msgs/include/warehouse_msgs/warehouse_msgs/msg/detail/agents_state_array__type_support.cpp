// generated from rosidl_typesupport_introspection_cpp/resource/idl__type_support.cpp.em
// with input from warehouse_msgs:msg/AgentsStateArray.idl
// generated code does not contain a copyright notice

#include "array"
#include "cstddef"
#include "string"
#include "vector"
#include "rosidl_runtime_c/message_type_support_struct.h"
#include "rosidl_typesupport_cpp/message_type_support.hpp"
#include "rosidl_typesupport_interface/macros.h"
#include "warehouse_msgs/msg/detail/agents_state_array__struct.hpp"
#include "rosidl_typesupport_introspection_cpp/field_types.hpp"
#include "rosidl_typesupport_introspection_cpp/identifier.hpp"
#include "rosidl_typesupport_introspection_cpp/message_introspection.hpp"
#include "rosidl_typesupport_introspection_cpp/message_type_support_decl.hpp"
#include "rosidl_typesupport_introspection_cpp/visibility_control.h"

namespace warehouse_msgs
{

namespace msg
{

namespace rosidl_typesupport_introspection_cpp
{

void AgentsStateArray_init_function(
  void * message_memory, rosidl_runtime_cpp::MessageInitialization _init)
{
  new (message_memory) warehouse_msgs::msg::AgentsStateArray(_init);
}

void AgentsStateArray_fini_function(void * message_memory)
{
  auto typed_message = static_cast<warehouse_msgs::msg::AgentsStateArray *>(message_memory);
  typed_message->~AgentsStateArray();
}

size_t size_function__AgentsStateArray__states(const void * untyped_member)
{
  const auto * member = reinterpret_cast<const std::vector<warehouse_msgs::msg::AgentState> *>(untyped_member);
  return member->size();
}

const void * get_const_function__AgentsStateArray__states(const void * untyped_member, size_t index)
{
  const auto & member =
    *reinterpret_cast<const std::vector<warehouse_msgs::msg::AgentState> *>(untyped_member);
  return &member[index];
}

void * get_function__AgentsStateArray__states(void * untyped_member, size_t index)
{
  auto & member =
    *reinterpret_cast<std::vector<warehouse_msgs::msg::AgentState> *>(untyped_member);
  return &member[index];
}

void fetch_function__AgentsStateArray__states(
  const void * untyped_member, size_t index, void * untyped_value)
{
  const auto & item = *reinterpret_cast<const warehouse_msgs::msg::AgentState *>(
    get_const_function__AgentsStateArray__states(untyped_member, index));
  auto & value = *reinterpret_cast<warehouse_msgs::msg::AgentState *>(untyped_value);
  value = item;
}

void assign_function__AgentsStateArray__states(
  void * untyped_member, size_t index, const void * untyped_value)
{
  auto & item = *reinterpret_cast<warehouse_msgs::msg::AgentState *>(
    get_function__AgentsStateArray__states(untyped_member, index));
  const auto & value = *reinterpret_cast<const warehouse_msgs::msg::AgentState *>(untyped_value);
  item = value;
}

void resize_function__AgentsStateArray__states(void * untyped_member, size_t size)
{
  auto * member =
    reinterpret_cast<std::vector<warehouse_msgs::msg::AgentState> *>(untyped_member);
  member->resize(size);
}

static const ::rosidl_typesupport_introspection_cpp::MessageMember AgentsStateArray_message_member_array[6] = {
  {
    "header",  // name
    ::rosidl_typesupport_introspection_cpp::ROS_TYPE_MESSAGE,  // type
    0,  // upper bound of string
    ::rosidl_typesupport_introspection_cpp::get_message_type_support_handle<std_msgs::msg::Header>(),  // members of sub message
    false,  // is array
    0,  // array size
    false,  // is upper bound
    offsetof(warehouse_msgs::msg::AgentsStateArray, header),  // bytes offset in struct
    nullptr,  // default value
    nullptr,  // size() function pointer
    nullptr,  // get_const(index) function pointer
    nullptr,  // get(index) function pointer
    nullptr,  // fetch(index, &value) function pointer
    nullptr,  // assign(index, value) function pointer
    nullptr  // resize(index) function pointer
  },
  {
    "tick_index",  // name
    ::rosidl_typesupport_introspection_cpp::ROS_TYPE_UINT32,  // type
    0,  // upper bound of string
    nullptr,  // members of sub message
    false,  // is array
    0,  // array size
    false,  // is upper bound
    offsetof(warehouse_msgs::msg::AgentsStateArray, tick_index),  // bytes offset in struct
    nullptr,  // default value
    nullptr,  // size() function pointer
    nullptr,  // get_const(index) function pointer
    nullptr,  // get(index) function pointer
    nullptr,  // fetch(index, &value) function pointer
    nullptr,  // assign(index, value) function pointer
    nullptr  // resize(index) function pointer
  },
  {
    "dt",  // name
    ::rosidl_typesupport_introspection_cpp::ROS_TYPE_FLOAT,  // type
    0,  // upper bound of string
    nullptr,  // members of sub message
    false,  // is array
    0,  // array size
    false,  // is upper bound
    offsetof(warehouse_msgs::msg::AgentsStateArray, dt),  // bytes offset in struct
    nullptr,  // default value
    nullptr,  // size() function pointer
    nullptr,  // get_const(index) function pointer
    nullptr,  // get(index) function pointer
    nullptr,  // fetch(index, &value) function pointer
    nullptr,  // assign(index, value) function pointer
    nullptr  // resize(index) function pointer
  },
  {
    "map_hash",  // name
    ::rosidl_typesupport_introspection_cpp::ROS_TYPE_STRING,  // type
    0,  // upper bound of string
    nullptr,  // members of sub message
    false,  // is array
    0,  // array size
    false,  // is upper bound
    offsetof(warehouse_msgs::msg::AgentsStateArray, map_hash),  // bytes offset in struct
    nullptr,  // default value
    nullptr,  // size() function pointer
    nullptr,  // get_const(index) function pointer
    nullptr,  // get(index) function pointer
    nullptr,  // fetch(index, &value) function pointer
    nullptr,  // assign(index, value) function pointer
    nullptr  // resize(index) function pointer
  },
  {
    "map_version",  // name
    ::rosidl_typesupport_introspection_cpp::ROS_TYPE_UINT32,  // type
    0,  // upper bound of string
    nullptr,  // members of sub message
    false,  // is array
    0,  // array size
    false,  // is upper bound
    offsetof(warehouse_msgs::msg::AgentsStateArray, map_version),  // bytes offset in struct
    nullptr,  // default value
    nullptr,  // size() function pointer
    nullptr,  // get_const(index) function pointer
    nullptr,  // get(index) function pointer
    nullptr,  // fetch(index, &value) function pointer
    nullptr,  // assign(index, value) function pointer
    nullptr  // resize(index) function pointer
  },
  {
    "states",  // name
    ::rosidl_typesupport_introspection_cpp::ROS_TYPE_MESSAGE,  // type
    0,  // upper bound of string
    ::rosidl_typesupport_introspection_cpp::get_message_type_support_handle<warehouse_msgs::msg::AgentState>(),  // members of sub message
    true,  // is array
    0,  // array size
    false,  // is upper bound
    offsetof(warehouse_msgs::msg::AgentsStateArray, states),  // bytes offset in struct
    nullptr,  // default value
    size_function__AgentsStateArray__states,  // size() function pointer
    get_const_function__AgentsStateArray__states,  // get_const(index) function pointer
    get_function__AgentsStateArray__states,  // get(index) function pointer
    fetch_function__AgentsStateArray__states,  // fetch(index, &value) function pointer
    assign_function__AgentsStateArray__states,  // assign(index, value) function pointer
    resize_function__AgentsStateArray__states  // resize(index) function pointer
  }
};

static const ::rosidl_typesupport_introspection_cpp::MessageMembers AgentsStateArray_message_members = {
  "warehouse_msgs::msg",  // message namespace
  "AgentsStateArray",  // message name
  6,  // number of fields
  sizeof(warehouse_msgs::msg::AgentsStateArray),
  AgentsStateArray_message_member_array,  // message members
  AgentsStateArray_init_function,  // function to initialize message memory (memory has to be allocated)
  AgentsStateArray_fini_function  // function to terminate message instance (will not free memory)
};

static const rosidl_message_type_support_t AgentsStateArray_message_type_support_handle = {
  ::rosidl_typesupport_introspection_cpp::typesupport_identifier,
  &AgentsStateArray_message_members,
  get_message_typesupport_handle_function,
};

}  // namespace rosidl_typesupport_introspection_cpp

}  // namespace msg

}  // namespace warehouse_msgs


namespace rosidl_typesupport_introspection_cpp
{

template<>
ROSIDL_TYPESUPPORT_INTROSPECTION_CPP_PUBLIC
const rosidl_message_type_support_t *
get_message_type_support_handle<warehouse_msgs::msg::AgentsStateArray>()
{
  return &::warehouse_msgs::msg::rosidl_typesupport_introspection_cpp::AgentsStateArray_message_type_support_handle;
}

}  // namespace rosidl_typesupport_introspection_cpp

#ifdef __cplusplus
extern "C"
{
#endif

ROSIDL_TYPESUPPORT_INTROSPECTION_CPP_PUBLIC
const rosidl_message_type_support_t *
ROSIDL_TYPESUPPORT_INTERFACE__MESSAGE_SYMBOL_NAME(rosidl_typesupport_introspection_cpp, warehouse_msgs, msg, AgentsStateArray)() {
  return &::warehouse_msgs::msg::rosidl_typesupport_introspection_cpp::AgentsStateArray_message_type_support_handle;
}

#ifdef __cplusplus
}
#endif
