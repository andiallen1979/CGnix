cmake_minimum_required(VERSION 3.16)

# A validated target specification generates the authoritative ESP-IDF defaults.
set(CGNIX_GENERATED_DEFAULTS "${CMAKE_CURRENT_LIST_DIR}/build/generated/sdkconfig.defaults.generated")
if(EXISTS "${CGNIX_GENERATED_DEFAULTS}")
    set(SDKCONFIG_DEFAULTS "${CGNIX_GENERATED_DEFAULTS}")
else()
    # Compatibility path for direct ESP-IDF builds before target configuration.
    set(SDKCONFIG_DEFAULTS "${CMAKE_CURRENT_LIST_DIR}/sdkconfig.defaults")
endif()

include($ENV{IDF_PATH}/tools/cmake/project.cmake)
project(cgnix)
