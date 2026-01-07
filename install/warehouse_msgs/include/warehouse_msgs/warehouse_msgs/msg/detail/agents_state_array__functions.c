// generated from rosidl_generator_c/resource/idl__functions.c.em
// with input from warehouse_msgs:msg/AgentsStateArray.idl
// generated code does not contain a copyright notice
#include "warehouse_msgs/msg/detail/agents_state_array__functions.h"

#include <assert.h>
#include <stdbool.h>
#include <stdlib.h>
#include <string.h>

#include "rcutils/allocator.h"


// Include directives for member types
// Member `header`
#include "std_msgs/msg/detail/header__functions.h"
// Member `map_hash`
#include "rosidl_runtime_c/string_functions.h"
// Member `states`
#include "warehouse_msgs/msg/detail/agent_state__functions.h"

bool
warehouse_msgs__msg__AgentsStateArray__init(warehouse_msgs__msg__AgentsStateArray * msg)
{
  if (!msg) {
    return false;
  }
  // header
  if (!std_msgs__msg__Header__init(&msg->header)) {
    warehouse_msgs__msg__AgentsStateArray__fini(msg);
    return false;
  }
  // tick_index
  // dt
  // map_hash
  if (!rosidl_runtime_c__String__init(&msg->map_hash)) {
    warehouse_msgs__msg__AgentsStateArray__fini(msg);
    return false;
  }
  // map_version
  // states
  if (!warehouse_msgs__msg__AgentState__Sequence__init(&msg->states, 0)) {
    warehouse_msgs__msg__AgentsStateArray__fini(msg);
    return false;
  }
  return true;
}

void
warehouse_msgs__msg__AgentsStateArray__fini(warehouse_msgs__msg__AgentsStateArray * msg)
{
  if (!msg) {
    return;
  }
  // header
  std_msgs__msg__Header__fini(&msg->header);
  // tick_index
  // dt
  // map_hash
  rosidl_runtime_c__String__fini(&msg->map_hash);
  // map_version
  // states
  warehouse_msgs__msg__AgentState__Sequence__fini(&msg->states);
}

bool
warehouse_msgs__msg__AgentsStateArray__are_equal(const warehouse_msgs__msg__AgentsStateArray * lhs, const warehouse_msgs__msg__AgentsStateArray * rhs)
{
  if (!lhs || !rhs) {
    return false;
  }
  // header
  if (!std_msgs__msg__Header__are_equal(
      &(lhs->header), &(rhs->header)))
  {
    return false;
  }
  // tick_index
  if (lhs->tick_index != rhs->tick_index) {
    return false;
  }
  // dt
  if (lhs->dt != rhs->dt) {
    return false;
  }
  // map_hash
  if (!rosidl_runtime_c__String__are_equal(
      &(lhs->map_hash), &(rhs->map_hash)))
  {
    return false;
  }
  // map_version
  if (lhs->map_version != rhs->map_version) {
    return false;
  }
  // states
  if (!warehouse_msgs__msg__AgentState__Sequence__are_equal(
      &(lhs->states), &(rhs->states)))
  {
    return false;
  }
  return true;
}

bool
warehouse_msgs__msg__AgentsStateArray__copy(
  const warehouse_msgs__msg__AgentsStateArray * input,
  warehouse_msgs__msg__AgentsStateArray * output)
{
  if (!input || !output) {
    return false;
  }
  // header
  if (!std_msgs__msg__Header__copy(
      &(input->header), &(output->header)))
  {
    return false;
  }
  // tick_index
  output->tick_index = input->tick_index;
  // dt
  output->dt = input->dt;
  // map_hash
  if (!rosidl_runtime_c__String__copy(
      &(input->map_hash), &(output->map_hash)))
  {
    return false;
  }
  // map_version
  output->map_version = input->map_version;
  // states
  if (!warehouse_msgs__msg__AgentState__Sequence__copy(
      &(input->states), &(output->states)))
  {
    return false;
  }
  return true;
}

warehouse_msgs__msg__AgentsStateArray *
warehouse_msgs__msg__AgentsStateArray__create()
{
  rcutils_allocator_t allocator = rcutils_get_default_allocator();
  warehouse_msgs__msg__AgentsStateArray * msg = (warehouse_msgs__msg__AgentsStateArray *)allocator.allocate(sizeof(warehouse_msgs__msg__AgentsStateArray), allocator.state);
  if (!msg) {
    return NULL;
  }
  memset(msg, 0, sizeof(warehouse_msgs__msg__AgentsStateArray));
  bool success = warehouse_msgs__msg__AgentsStateArray__init(msg);
  if (!success) {
    allocator.deallocate(msg, allocator.state);
    return NULL;
  }
  return msg;
}

void
warehouse_msgs__msg__AgentsStateArray__destroy(warehouse_msgs__msg__AgentsStateArray * msg)
{
  rcutils_allocator_t allocator = rcutils_get_default_allocator();
  if (msg) {
    warehouse_msgs__msg__AgentsStateArray__fini(msg);
  }
  allocator.deallocate(msg, allocator.state);
}


bool
warehouse_msgs__msg__AgentsStateArray__Sequence__init(warehouse_msgs__msg__AgentsStateArray__Sequence * array, size_t size)
{
  if (!array) {
    return false;
  }
  rcutils_allocator_t allocator = rcutils_get_default_allocator();
  warehouse_msgs__msg__AgentsStateArray * data = NULL;

  if (size) {
    data = (warehouse_msgs__msg__AgentsStateArray *)allocator.zero_allocate(size, sizeof(warehouse_msgs__msg__AgentsStateArray), allocator.state);
    if (!data) {
      return false;
    }
    // initialize all array elements
    size_t i;
    for (i = 0; i < size; ++i) {
      bool success = warehouse_msgs__msg__AgentsStateArray__init(&data[i]);
      if (!success) {
        break;
      }
    }
    if (i < size) {
      // if initialization failed finalize the already initialized array elements
      for (; i > 0; --i) {
        warehouse_msgs__msg__AgentsStateArray__fini(&data[i - 1]);
      }
      allocator.deallocate(data, allocator.state);
      return false;
    }
  }
  array->data = data;
  array->size = size;
  array->capacity = size;
  return true;
}

void
warehouse_msgs__msg__AgentsStateArray__Sequence__fini(warehouse_msgs__msg__AgentsStateArray__Sequence * array)
{
  if (!array) {
    return;
  }
  rcutils_allocator_t allocator = rcutils_get_default_allocator();

  if (array->data) {
    // ensure that data and capacity values are consistent
    assert(array->capacity > 0);
    // finalize all array elements
    for (size_t i = 0; i < array->capacity; ++i) {
      warehouse_msgs__msg__AgentsStateArray__fini(&array->data[i]);
    }
    allocator.deallocate(array->data, allocator.state);
    array->data = NULL;
    array->size = 0;
    array->capacity = 0;
  } else {
    // ensure that data, size, and capacity values are consistent
    assert(0 == array->size);
    assert(0 == array->capacity);
  }
}

warehouse_msgs__msg__AgentsStateArray__Sequence *
warehouse_msgs__msg__AgentsStateArray__Sequence__create(size_t size)
{
  rcutils_allocator_t allocator = rcutils_get_default_allocator();
  warehouse_msgs__msg__AgentsStateArray__Sequence * array = (warehouse_msgs__msg__AgentsStateArray__Sequence *)allocator.allocate(sizeof(warehouse_msgs__msg__AgentsStateArray__Sequence), allocator.state);
  if (!array) {
    return NULL;
  }
  bool success = warehouse_msgs__msg__AgentsStateArray__Sequence__init(array, size);
  if (!success) {
    allocator.deallocate(array, allocator.state);
    return NULL;
  }
  return array;
}

void
warehouse_msgs__msg__AgentsStateArray__Sequence__destroy(warehouse_msgs__msg__AgentsStateArray__Sequence * array)
{
  rcutils_allocator_t allocator = rcutils_get_default_allocator();
  if (array) {
    warehouse_msgs__msg__AgentsStateArray__Sequence__fini(array);
  }
  allocator.deallocate(array, allocator.state);
}

bool
warehouse_msgs__msg__AgentsStateArray__Sequence__are_equal(const warehouse_msgs__msg__AgentsStateArray__Sequence * lhs, const warehouse_msgs__msg__AgentsStateArray__Sequence * rhs)
{
  if (!lhs || !rhs) {
    return false;
  }
  if (lhs->size != rhs->size) {
    return false;
  }
  for (size_t i = 0; i < lhs->size; ++i) {
    if (!warehouse_msgs__msg__AgentsStateArray__are_equal(&(lhs->data[i]), &(rhs->data[i]))) {
      return false;
    }
  }
  return true;
}

bool
warehouse_msgs__msg__AgentsStateArray__Sequence__copy(
  const warehouse_msgs__msg__AgentsStateArray__Sequence * input,
  warehouse_msgs__msg__AgentsStateArray__Sequence * output)
{
  if (!input || !output) {
    return false;
  }
  if (output->capacity < input->size) {
    const size_t allocation_size =
      input->size * sizeof(warehouse_msgs__msg__AgentsStateArray);
    rcutils_allocator_t allocator = rcutils_get_default_allocator();
    warehouse_msgs__msg__AgentsStateArray * data =
      (warehouse_msgs__msg__AgentsStateArray *)allocator.reallocate(
      output->data, allocation_size, allocator.state);
    if (!data) {
      return false;
    }
    // If reallocation succeeded, memory may or may not have been moved
    // to fulfill the allocation request, invalidating output->data.
    output->data = data;
    for (size_t i = output->capacity; i < input->size; ++i) {
      if (!warehouse_msgs__msg__AgentsStateArray__init(&output->data[i])) {
        // If initialization of any new item fails, roll back
        // all previously initialized items. Existing items
        // in output are to be left unmodified.
        for (; i-- > output->capacity; ) {
          warehouse_msgs__msg__AgentsStateArray__fini(&output->data[i]);
        }
        return false;
      }
    }
    output->capacity = input->size;
  }
  output->size = input->size;
  for (size_t i = 0; i < input->size; ++i) {
    if (!warehouse_msgs__msg__AgentsStateArray__copy(
        &(input->data[i]), &(output->data[i])))
    {
      return false;
    }
  }
  return true;
}
