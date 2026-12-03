#include <stdio.h>
#include <string.h>

#include "freertos/FreeRTOS.h"
#include "freertos/task.h"

#include "esp_console.h"
#include "esp_err.h"
#include "esp_heap_caps.h"
#include "esp_system.h"
#include "esp_log.h"
#include "esp_console.h"

#include "cgnix_display.h"

static const char *TAG = "cgnix";

static int cmd_uname(int argc, char **argv)
{
    (void) argc;
    (void) argv;
    printf("CGNIX 0.1 | ESP-IDF | ESP32-S3 | FreeRTOS\n");
    return 0;
}

static int cmd_mem(int argc, char **argv)
{
    (void) argc;
    (void) argv;
    printf("Heap free:       %u bytes\n", (unsigned) esp_get_free_heap_size());
    printf("Heap minimum:    %u bytes\n", (unsigned) esp_get_minimum_free_heap_size());
    printf("Internal free:   %u bytes\n",
           (unsigned) heap_caps_get_free_size(MALLOC_CAP_INTERNAL | MALLOC_CAP_8BIT));
    printf("DMA-capable:     %u bytes\n",
           (unsigned) heap_caps_get_free_size(MALLOC_CAP_DMA));
    printf("PSRAM free:      %u bytes\n",
           (unsigned) heap_caps_get_free_size(MALLOC_CAP_SPIRAM));
    return 0;
}

static int cmd_ps(int argc, char **argv)
{
    (void) argc;
    (void) argv;
    printf("Running FreeRTOS tasks: %u\n", (unsigned) uxTaskGetNumberOfTasks());
    printf("Current task: %s\n", pcTaskGetName(NULL));
    return 0;
}

static int cmd_screen(int argc, char **argv)
{
    if (argc == 1 || strcmp(argv[1], "black") == 0) {
        esp_err_t err = cgnix_display_set_enabled(true);
        if (err == ESP_OK) err = cgnix_display_clear();
        if (err != ESP_OK) {
            printf("screen: %s\n", esp_err_to_name(err));
            return 1;
        }
        puts("Display cleared to black.");
        return 0;
    }
    if (strcmp(argv[1], "on") == 0) {
        esp_err_t err = cgnix_display_set_enabled(true);
        if (err != ESP_OK) {
            printf("screen: %s\n", esp_err_to_name(err));
            return 1;
        }
        puts("Display output enabled.");
        return 0;
    }
    if (strcmp(argv[1], "off") == 0) {
        esp_err_t err = cgnix_display_set_enabled(false);
        if (err != ESP_OK) {
            printf("screen: %s\n", esp_err_to_name(err));
            return 1;
        }
        puts("Display output disabled (backlight remains powered).");
        return 0;
    }
    puts("Usage: screen [black|on|off]");
    return 1;
}

static int cmd_reboot(int argc, char **argv)
{
    (void) argc;
    (void) argv;
    puts("Restarting CGNIX...");
    fflush(stdout);
    vTaskDelay(pdMS_TO_TICKS(100));
    esp_restart();
    return 0;
}

static void register_commands(void)
{
    const esp_console_cmd_t commands[] = {
        { .command = "uname", .help = "Show CGNIX and platform information", .func = &cmd_uname },
        { .command = "mem", .help = "Show heap and memory availability", .func = &cmd_mem },
        { .command = "ps", .help = "Show FreeRTOS task count and current task", .func = &cmd_ps },
        { .command = "screen", .help = "Control or clear the display", .func = &cmd_screen },
        { .command = "reboot", .help = "Restart the device", .func = &cmd_reboot },
    };

    ESP_ERROR_CHECK(esp_console_register_help_command());
    for (size_t i = 0; i < sizeof(commands) / sizeof(commands[0]); ++i) {
        ESP_ERROR_CHECK(esp_console_cmd_register(&commands[i]));
    }
}

static void start_console(void)
{
    esp_console_repl_config_t repl_config = ESP_CONSOLE_REPL_CONFIG_DEFAULT();
    repl_config.prompt = "cgnix> ";
    repl_config.max_cmdline_length = 256;

    esp_console_dev_usb_serial_jtag_config_t device_config =
        ESP_CONSOLE_DEV_USB_SERIAL_JTAG_CONFIG_DEFAULT();

    esp_console_repl_t *repl = NULL;

    /* ESP-IDF 6.1's USB Serial/JTAG REPL uses the active stdio backend.
     * Creating the REPL initializes the console subsystem itself.
     */
    ESP_ERROR_CHECK(esp_console_new_repl_usb_serial_jtag(
        &device_config, &repl_config, &repl));

    register_commands();
    ESP_ERROR_CHECK(esp_console_start_repl(repl));
}

void app_main(void)
{
    ESP_LOGI(TAG, "Starting CGNIX on ESP32-S3");

    esp_err_t display_err = cgnix_display_init();
    if (display_err != ESP_OK) {
        ESP_LOGE(TAG, "Display initialization failed: %s", esp_err_to_name(display_err));
        /* The console remains available even if the optional display fails. */
    } else {
        ESP_LOGI(TAG, "ST7789 initialized; screen cleared to black");
    }

    start_console();

    ESP_LOGI(TAG, "CGNIX command console ready");
}
