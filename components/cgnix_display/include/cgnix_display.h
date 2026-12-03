#pragma once
#include <stdbool.h>
#include "esp_err.h"
#ifdef __cplusplus
extern "C" {
#endif
#define CGNIX_DISPLAY_COLUMNS 40
#define CGNIX_DISPLAY_ROWS 40
esp_err_t cgnix_display_init(void);
esp_err_t cgnix_display_clear(void);
esp_err_t cgnix_display_set_enabled(bool enabled);
bool cgnix_display_is_ready(void);
esp_err_t cgnix_display_draw_text_line(unsigned row, const char *text);
#ifdef __cplusplus
}
#endif
