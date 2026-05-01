cmake_minimum_required(VERSION 3.8)
project(warehouse_srvs)

if(CMAKE_COMPILER_IS_GNUCXX OR CMAKE_CXX_COMPILER_ID MATCHES "Clang")
  add_compile_options(-Wall -Wextra -Wpedantic)
endif()

find_package(ament_cmake REQUIRED)
find_package(rosidl_default_generators REQUIRED)
find_package(warehouse_msgs REQUIRED)

rosidl_generate_interfaces(${PROJECT_NAME}
  "srv/AllocateTasks.srv"
  "srv/PlanPaths.srv"
  "srv/ReservationCanReserve.srv"
  "srv/ReservationCommit.srv"
  "srv/ReservationRelease.srv"
  "srv/QueryReservationSlot.srv"
  DEPENDENCIES warehouse_msgs
)

if(BUILD_TESTING)
  find_package(ament_lint_auto REQUIRED)
  set(ament_cmake_copyright_FOUND TRUE)
  set(ament_cmake_cpplint_FOUND TRUE)
  ament_lint_auto_find_test_dependencies()
endif()

ament_package()
