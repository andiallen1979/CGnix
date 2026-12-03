#include "sdkconfig.h"
#include "cgnix_init.h"
#include "cgnix_console.h"
#include "cgnix_display.h"
#include "esp_log.h"
#include "esp_err.h"

static const char *TAG="cgnix-init";
static cgnix_display_boot_state_t s_display_state=CGNIX_DISPLAY_BOOT_DISABLED;

esp_err_t cgnix_init_run(void)
{
    cgnix_console_init();
    esp_log_set_vprintf(cgnix_console_log_vprintf);
    cgnix_console_write("CGNIX boot sequence starting...\n");
#if CONFIG_CGNIX_DISPLAY_ENABLE
    esp_err_t err=cgnix_display_init();
    if(err==ESP_OK) {
        s_display_state=CGNIX_DISPLAY_BOOT_READY;
        cgnix_console_write("Display backend initialized: GMT020-02 / ST7789\n");
        cgnix_console_refresh();
    } else {
        s_display_state=CGNIX_DISPLAY_BOOT_FAILED;
        ESP_LOGW(TAG,"Optional display initialization failed: %s",esp_err_to_name(err));
        cgnix_console_printf("Display unavailable; continuing headless: %s\n",esp_err_to_name(err));
    }
#else
    s_display_state=CGNIX_DISPLAY_BOOT_DISABLED;
    cgnix_console_write("Display disabled by build configuration; continuing headless.\n");
#endif
    return ESP_OK;
}

cgnix_display_boot_state_t cgnix_init_display_state(void)
{
    return s_display_state;
}
