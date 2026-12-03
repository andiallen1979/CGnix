#include "cgnix_display.h"
#include "esp_err.h"

/* Headless build: preserve the API without linking a hardware display driver. */
esp_err_t cgnix_display_init(void) { return ESP_ERR_NOT_SUPPORTED; }
esp_err_t cgnix_display_clear(void) { return ESP_ERR_NOT_SUPPORTED; }
esp_err_t cgnix_display_set_enabled(bool enabled) { (void)enabled; return ESP_ERR_NOT_SUPPORTED; }
bool cgnix_display_is_ready(void) { return false; }
esp_err_t cgnix_display_draw_text_line(unsigned row,const char *text)
{
    (void)row;
    (void)text;
    return ESP_ERR_NOT_SUPPORTED;
}
