cmake_minimum_required(VERSION 3.16)

# Each exact hardware specification gets its own ESP-IDF sdkconfig state.
set(CGNIX_GENERATED_DIR "${CMAKE_CURRENT_LIST_DIR}/build/generated")
set(CGNIX_GENERATED_DEFAULTS "${CGNIX_GENERATED_DIR}/sdkconfig.defaults.generated")
set(CGNIX_SDKCONFIG_NAME_FILE "${CGNIX_GENERATED_DIR}/sdkconfig.filename")
if(EXISTS "${CGNIX_GENERATED_DEFAULTS}" AND EXISTS "${CGNIX_SDKCONFIG_NAME_FILE}")
    file(READ "${CGNIX_SDKCONFIG_NAME_FILE}" CGNIX_SDKCONFIG_NAME)
    string(STRIP "${CGNIX_SDKCONFIG_NAME}" CGNIX_SDKCONFIG_NAME)
    set(SDKCONFIG "${CGNIX_GENERATED_DIR}/${CGNIX_SDKCONFIG_NAME}")
    set(SDKCONFIG_DEFAULTS "${CGNIX_GENERATED_DEFAULTS}")
else()
    # Compatibility path for direct ESP-IDF use before target configuration.
    set(SDKCONFIG "${CMAKE_CURRENT_LIST_DIR}/sdkconfig")
    set(SDKCONFIG_DEFAULTS "${CMAKE_CURRENT_LIST_DIR}/sdkconfig.defaults")
endif()

include($ENV{IDF_PATH}/tools/cmake/project.cmake)
project(cgnix)
