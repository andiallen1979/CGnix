idf_component_register(
    SRCS "cgnix_display.c"
    INCLUDE_DIRS "include"
    REQUIRES esp_lcd esp_driver_spi esp_hw_support
)
