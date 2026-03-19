// generated from rosidl_generator_c/resource/idl__functions.c.em
// with input from warehouse_msgs:msg/AgentState.idl
// generated code does not contain a copyright notice
#include "warehouse_msgs/msg/detail/agent_state__functions.h"

#include <assert.h>
#include <stdbool.h>
#include <stdlib.h>
#include <string.h>

#include "rcutils/allocator.h"


// Include directives for member types
// Member `pose`
#include "geometry_msgs/msg/detail/pose2_d__functions.h"
// Member `v_xy`
#include "geometry_msgs/msg/detail/vector3__functions.h"

bool
warehouse_msgs__msg__AgentState__init(warehouse_msgs__msg__AgentState * msg)
{
  if (!msg) {
    return false;
  }
  // agent_id
  // pose
  if (!geometry_msgs__msg__Pose2D__init(&msg->pose)) {
    warehouse_msgs__msg__AgentState__fini(msg);
    return false;
  }
  // v_xy
  if (!geometry_msgs__msg__Vector3__init(&msg->v_xy)) {
    warehouse_msgs__msg__AgentState__fini(msg);
    return false;
  }
  // omega
  // has_active_path
  // path_version
  // state
  // radius
  return true;
}

void
warehouse_msgs__msg__AgentState__fini(warehouse_msgs__msg__AgentState * msg)
{
  if (!msg) {
    return;
  }
  // agent_id
  // pose
  geometry_msgs__msg__Pose2D__fini(&msg->pose);
  // v_xy
  geometry_msgs__msg__Vector3__fini(&msg->v_xy);
  // omega
  // has_active_path
  // path_version
  // state
  // radius
}

bool
warehouse_msgs__msg__AgentState__are_equal(const warehouse_msgs__msg__AgentState * lhs, const warehouse_msgs__msg__AgentState * rhs)
{
  if (!lhs || !rhs) {
    return false;
  }
  // agent_id
  if (lhs->agent_id != rhs->agent_id) {
    return false;
  }
  // pose
  if (!geometry_msgs__msg__Pose2D__are_equal(
      &(lhs->pose), &(rhs->pose)))
  {
    return false;
  }
  // v_xy
  if (!geometry_msgs__msg__Vector3__are_equal(
      &(lhs->v_xy), &(rhs->v_xy)))
  {
    return false;
  }
  // omega
  if (lhs->omega != rhs->omega) {
    return false;
  }
  // has_active_path
  if (lhs->has_active_path != rhs->has_active_path) {
    return false;
  }
  // path_version
  if (lhs->path_version != rhs->path_version) {
    return false;
  }
  // state
  if (lhs->state != rhs->state) {
    return false;
  }
  // radius
  if (lhs->radius != rhs->radius) {
    return false;
  }
  return true;
}

bool
warehouse_msgs__msg__AgentState__copy(
  const warehouse_msgs__msg__AgentState * input,
  warehouse_msgs__msg__AgentState * output)
{
  if (!input || !output) {
    return false;
  }
  // agent_id
  output->agent_id = input->agent_id;
  // pose
  if (!geometry_msgs__msg__Pose2D__copy(
      &(input->pose), &(output->pose)))
  {
    return false;
  }
  // v_xy
  if (!geometry_msgs__msg__Vector3__copy(
      &(input->v_xy), &(output->v_xy)))
  {
    return false;
  }
  // omega
  output->omega = input->omega;
  // has_active_path
  output->has_active_path = input->has_active_path;
  // path_version
  output->path_version = input->path_version;
  // state
  output->state = input->state;
  // radius
  output->radius = input->radius;
  return true;
}

warehouse_msgs__msg__AgentState *
warehouse_msgs__msg__AgentState__create()
{
  rcutils_allocator_t allocator = rcutils_get_default_allocator();
  warehouse_msgs__msg__AgentState * msg = (warehouse_msgs__msg__AgentState *)allocator.allocate(sizeof(warehouse_msgs__msg__AgentState), allocator.state);
  if (!msg) {
    return NULL;
  }
  memset(msg, 0, sizeof(warehouse_msgs__msg__AgentState));
  bool success = warehouse_msgs__msg__AgentState__init(msg);
  if (!success) {
    allocator.deallocate(msg, allocator.state);
    return NULL;
  }
  return msg;
}

void
warehouse_msgs__msg__AgentState__destroy(warehouse_msgs__msg__AgentState * msg)
{
  rcutils_allocator_t allocator = rcutils_get_default_allocator();
  if (msg) {
    warehouse_msgs__msg__AgentState__fini(msg);
  }
  allocator.deallocate(msg, allocator.state);
}


bool
warehouse_msgs__msg__AgentState__Sequence__init(warehouse_msgs__msg__AgentState__Sequence * array, size_t size)
{
  if (!array) {
    return false;
  }
  rcutils_allocator_t allocator = rcutils_get_default_allocator();
  warehouse_msgs__msg__AgentState * data = NULL;

  if (size) {
    data = (warehouse_msgs__msg__AgentState *)allocator.zero_allocate(size, sizeof(warehouse_msgs__msg__AgentState), allocator.state);
    if (!data) {
      return false;
    }
    // initialize all array elements
    size_t i;
    for (i = 0; i < size; ++i) {
      bool success = warehouse_msgs__msg__AgentState__init(&data[i]);
      if (!success) {
        break;
      }
    }
    if (i < size) {
      // if initialization failed finalize the already initialized array elements
      for (; i > 0; --i) {
        warehouse_msgs__msg__AgentState__fini(&data[i - 1]);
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
warehouse_msgs__msg__AgentState__Sequence__fini(warehouse_msgs__msg__AgentState__Sequence * array)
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
      warehouse_msgs__msg__AgentState__fini(&array->data[i]);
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

warehouse_msgs__msg__AgentState__Sequence *
warehouse_msgs__msg__AgentState__Sequence__create(size_t size)
{
  rcutils_allocator_t allocator = rcutils_get_default_allocator();
  warehouse_msgs__msg__AgentState__Sequence * array = (warehouse_msgs__msg__AgentState__Sequence *)allocator.allocate(sizeof(warehouse_msgs__msg__AgentState__Sequence), allocator.state);
  if (!array) {
    return NULL;
  }
  bool success = warehouse_msgs__msg__AgentState__Sequence__init(array, size);
  if (!success) {
    allocator.deallocate(array, allocator.state);
    return NULL;
  }
  return array;
}

void
warehouse_msgs__msg__AgentState__Sequence__destroy(warehouse_msgs__msg__AgentState__Sequence * array)
{
  rcutils_allocator_t allocator = rcutils_get_default_allocator();
  if (array) {
    warehouse_msgs__msg__AgentState__Sequence__fini(array);
  }
  allocator.deallocate(array, allocator.state);
}

bool
warehouse_msgs__msg__AgentState__Sequence__are_equal(const warehouse_msgs__msg__AgentState__Sequence * lhs, const warehouse_msgs__msg__AgentState__Sequence * rhs)
{
  if (!lhs || !rhs) {
    return false;
  }
  if (lhs->size != rhs->size) {
    return false;
  }
  for (size_t i = 0; i < lhs->size; ++i) {
    if (!warehouse_msgs__msg__AgentState__are_equal(&(lhs->data[i]), &(rhs->data[i]))) {
      return false;
    }
  }
  return true;
}

bool
warehouse_msgs__msg__AgentState__Sequence__copy(
  const warehouse_msgs__msg__AgentState__Sequence * input,
  warehouse_msgs__msg__AgentState__Sequence * output)
{
  if (!input || !output) {
    return false;
  }
  if (output->capacity < input->size) {
    const size_t allocation_size =
      input->size * sizeof(warehouse_msgs__msg__AgentState);
    rcutils_allocator_t allocator = rcutils_get_default_allocator();
    warehouse_msgs__msg__AgentState * data =
      (warehouse_msgs__msg__AgentState *)allocator.reallocate(
      output->data, allocation_size, allocator.state);
    if (!data) {
      return false;
    }
    // If reallocation succeeded, memory may or may not have been moved
    // to fulfill the allocation request, invalidating output->data.
    output->data = data;
    for (size_t i = output->capacity; i < input->size; ++i) {
      if (!warehouse_msgs__msg__AgentState__init(&output->data[i])) {
        // If initialization of any new item fails, roll back
        // all previously initialized items. Existing items
        // in output are to be left unmodified.
        for (; i-- > output->capacity; ) {
          warehouse_msgs__msg__AgentState__fini(&output->data[i]);
        }
        return false;
      }
    }
    output->capacity = input->size;
  }
  output->size = input->size;
  for (size_t i = 0; i < input->size; ++i) {
    if (!warehouse_msgs__msg__AgentState__copy(
        &(input->data[i]), &(output->data[i])))
    {
      return false;
    }
  }
  return true;
}
