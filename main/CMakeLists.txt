idf_component_register(
    SRCS "main.c"
    INCLUDE_DIRS "."
    REQUIRES cgnix_init cgnix_display cgnix_console cgnix_hw_profile console esp_system esp_hw_support esp_timer freertos log
)
