#pragma once

#include <stdbool.h>

#include "esp_err.h"

#ifdef __cplusplus
extern "C" {
#endif

/* Initialize the board's existing ST7789 wiring and leave the panel black. */
esp_err_t cgnix_display_init(void);

/* Clear visible pixels to black. The board's backlight is hard-wired on. */
esp_err_t cgnix_display_clear(void);

/* Control the panel display output (does not switch the hard-wired backlight). */
esp_err_t cgnix_display_set_enabled(bool enabled);

#ifdef __cplusplus
}
#endif
