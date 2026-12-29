cmake_minimum_required(VERSION 3.21)
project(PixletGo VERSION 3.0.0 LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_AUTOMOC ON)

find_package(Qt6 REQUIRED COMPONENTS Widgets WebEngineWidgets WebEngineCore)

add_executable(Pixlet-Go src/main.cpp)
target_link_libraries(Pixlet-Go PRIVATE
    Qt6::Widgets Qt6::WebEngineWidgets Qt6::WebEngineCore)

if(WIN32)
    set_target_properties(Pixlet-Go PROPERTIES WIN32_EXECUTABLE ON)
endif()
if(APPLE)
    set_target_properties(Pixlet-Go PROPERTIES
        MACOSX_BUNDLE ON
        MACOSX_BUNDLE_BUNDLE_NAME "Pixlet-Go"
        MACOSX_BUNDLE_GUI_IDENTIFIER "studio.ca.pixletgo")
endif()

install(TARGETS Pixlet-Go
    RUNTIME DESTINATION bin
    BUNDLE DESTINATION .)

# Plain-C++ URL tests (no Qt needed):
#   cmake -S native -B build -DPIXLET_TESTS=ON && cmake --build build
option(PIXLET_TESTS "Build url_utils tests" OFF)
if(PIXLET_TESTS)
    enable_testing()
    add_executable(test_url_utils tests/test_url_utils.cpp)
    target_include_directories(test_url_utils PRIVATE src)
    add_test(NAME url_utils COMMAND test_url_utils)
endif()
