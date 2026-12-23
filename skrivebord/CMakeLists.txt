set_property(TARGET spacemouse PROPERTY POSITION_INDEPENDENT_CODE ON)
add_library(monitor MODULE monitor.cpp)
target_link_libraries(monitor PRIVATE spacemouse)
configure_file(SpaceMouse.desktop.in SpaceMouse.desktop @ONLY)
