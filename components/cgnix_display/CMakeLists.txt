set(cgnix_display_sources "cgnix_display_stub.c")
set(cgnix_display_include_dirs "include")

if(CONFIG_CGNIX_DISPLAY_BUILD)
    set(cgnix_display_sources "cgnix_display.c")
    list(APPEND cgnix_display_include_dirs "${CMAKE_BINARY_DIR}/generated")
endif()

idf_component_register(
    SRCS ${cgnix_display_sources}
    INCLUDE_DIRS ${cgnix_display_include_dirs}
    REQUIRES esp_lcd esp_hw_support
    PRIV_REQUIRES esp_driver_spi
)
