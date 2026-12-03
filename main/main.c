/*
 * CGNIX initial ESP32-S3 console seed.
 *
 * This is a reconstruction of the documented console baseline, not a
 * byte-for-byte import of the previously tested local source tree.
 * Display initialization and the original ps/screen implementations are
 * intentionally not fabricated here.
 */

#include <stdio.h>
#include <string.h>

#include "esp_console.h"
#include "esp_err.h"
#include "esp_heap_caps.h"
#include "esp_system.h"

#include "freertos/FreeRTOS.h"
#include "freertos/task.h"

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

    const size_t free_8bit = heap_caps_get_free_size(MALLOC_CAP_8BIT);
    const size_t min_8bit = heap_caps_get_minimum_free_size(MALLOC_CAP_8BIT);
    const size_t free_internal =
        heap_caps_get_free_size(MALLOC_CAP_INTERNAL);
    const size_t free_dma = heap_caps_get_free_size(MALLOC_CAP_DMA);
    const size_t free_spiram = heap_caps_get_free_size(MALLOC_CAP_SPIRAM);

    printf("Heap free:       %u bytes\n", (unsigned) free_8bit);
    printf("Heap minimum:    %u bytes\n", (unsigned) min_8bit);
    printf("Internal free:   %u bytes\n", (unsigned) free_internal);
    printf("DMA-capable:     %u bytes\n", (unsigned) free_dma);
    printf("PSRAM free:      %u bytes\n", (unsigned) free_spiram);
    return 0;
}

static int cmd_ps(int argc, char **argv)
{
    (void) argc;
    (void) argv;

    TaskHandle_t current = xTaskGetCurrentTaskHandle();
    const char *name = current ? pcTaskGetName(current) : "unknown";

    printf("FreeRTOS tasks: %u\n", (unsigned) uxTaskGetNumberOfTasks());
    printf("Current task:   %s\n", name ? name : "unknown");
    return 0;
}

static int cmd_reboot(int argc, char **argv)
{
    (void) argc;
    (void) argv;

    printf("Restarting CGNIX...\n");
    fflush(stdout);
    esp_restart();
    return 0;
}

static void register_command(const char *command,
                             const char *help,
                             esp_console_cmd_func_t function)
{
    const esp_console_cmd_t definition = {
        .command = command,
        .help = help,
        .hint = NULL,
        .func = function,
        .argtable = NULL,
    };

    ESP_ERROR_CHECK(esp_console_cmd_register(&definition));
}

void app_main(void)
{
    esp_console_repl_t *repl = NULL;

    esp_console_repl_config_t repl_config =
        ESP_CONSOLE_REPL_CONFIG_DEFAULT();
    repl_config.prompt = "cgnix>";
    repl_config.max_cmdline_length = 256;

    esp_console_dev_usb_serial_jtag_config_t usb_config =
        ESP_CONSOLE_DEV_USB_SERIAL_JTAG_CONFIG_DEFAULT();

    /*
     * The USB Serial/JTAG REPL constructor initializes the console
     * subsystem. Register commands after constructing the REPL and
     * before starting it.
     */
    ESP_ERROR_CHECK(esp_console_new_repl_usb_serial_jtag(
        &usb_config, &repl_config, &repl));

    register_command("uname", "Show CGNIX platform identity", cmd_uname);
    register_command("mem", "Show heap and memory capability metrics", cmd_mem);
    register_command("ps", "Show basic FreeRTOS task information", cmd_ps);
    register_command("reboot", "Restart the device", cmd_reboot);

    ESP_ERROR_CHECK(esp_console_start_repl(repl));
}
