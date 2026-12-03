idf_component_register(
    SRCS "main.c"
    INCLUDE_DIRS "."
    REQUIRES cgnix_display console esp_system esp_hw_support freertos log
)
