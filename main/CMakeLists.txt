idf_component_register(
    SRCS "main.c"
    INCLUDE_DIRS "."
    REQUIRES cgnix_display cgnix_console console esp_system esp_hw_support esp_timer freertos log
)
