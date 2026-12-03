#pragma once
#include "esp_err.h"
#ifdef __cplusplus
extern "C" {
#endif
typedef enum {
    CGNIX_DISPLAY_BOOT_DISABLED = 0,
    CGNIX_DISPLAY_BOOT_READY,
    CGNIX_DISPLAY_BOOT_FAILED
} cgnix_display_boot_state_t;
/* Start the early console and optional board-profile display. Display failure is non-fatal. */
esp_err_t cgnix_init_run(void);
cgnix_display_boot_state_t cgnix_init_display_state(void);
#ifdef __cplusplus
}
#endif
