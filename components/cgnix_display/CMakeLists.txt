if(CONFIG_CGNIX_DISPLAY_BUILD)
    idf_component_register(
        SRCS "cgnix_display.c"
        INCLUDE_DIRS "include" "${CMAKE_BINARY_DIR}/generated"
        REQUIRES esp_lcd esp_hw_support
        PRIV_REQUIRES esp_driver_spi
    )
else()
    idf_component_register(
        SRCS "cgnix_display_stub.c"
        INCLUDE_DIRS "include"
        REQUIRES esp_hw_support
    )
endif()
