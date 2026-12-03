#include <stdio.h>
#include <string.h>
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "esp_console.h"
#include "esp_err.h"
#include "esp_heap_caps.h"
#include "esp_system.h"
#include "esp_timer.h"
#include "cgnix_display.h"
#include "cgnix_console.h"
#include "cgnix_init.h"

static int cmd_uname(int argc,char **argv)
{
    (void)argc;(void)argv;
    cgnix_console_printf("CGNIX 0.2 | ESP-IDF | ESP32-S3 | FreeRTOS\n");
    return 0;
}
static int cmd_version(int argc,char **argv)
{
    (void)argc;(void)argv;
    cgnix_console_printf("CGNIX development firmware 0.2\nTarget: ESP32-S3\nRuntime: ESP-IDF / FreeRTOS\n");
    return 0;
}
static int cmd_uptime(int argc,char **argv)
{
    (void)argc;(void)argv;
    uint64_t seconds=(uint64_t)(esp_timer_get_time()/1000000LL);
    cgnix_console_printf("Uptime: %llu days %02llu:%02llu:%02llu\n",
        (unsigned long long)(seconds/86400),
        (unsigned long long)((seconds/3600)%24),
        (unsigned long long)((seconds/60)%60),
        (unsigned long long)(seconds%60));
    return 0;
}
static int cmd_mem(int argc,char **argv)
{
    (void)argc;(void)argv;
    cgnix_console_printf("Heap free:       %u bytes\n",(unsigned)esp_get_free_heap_size());
    cgnix_console_printf("Heap minimum:    %u bytes\n",(unsigned)esp_get_minimum_free_heap_size());
    cgnix_console_printf("Internal free:   %u bytes\n",(unsigned)heap_caps_get_free_size(MALLOC_CAP_INTERNAL|MALLOC_CAP_8BIT));
    cgnix_console_printf("DMA-capable:     %u bytes\n",(unsigned)heap_caps_get_free_size(MALLOC_CAP_DMA));
    cgnix_console_printf("PSRAM free:      %u bytes\n",(unsigned)heap_caps_get_free_size(MALLOC_CAP_SPIRAM));
    return 0;
}
static int cmd_ps(int argc,char **argv)
{
    (void)argc;(void)argv;
    cgnix_console_printf("Running FreeRTOS tasks: %u\n",(unsigned)uxTaskGetNumberOfTasks());
    cgnix_console_printf("Current task: %s\n",pcTaskGetName(NULL));
    return 0;
}
static int cmd_echo(int argc,char **argv)
{
    for(int i=1;i<argc;++i) cgnix_console_printf("%s%s",i==1?"":" ",argv[i]);
    cgnix_console_printf("\n");
    return 0;
}
static int cmd_screen(int argc,char **argv)
{
    if(argc==1 || strcmp(argv[1],"status")==0) {
        cgnix_display_boot_state_t state=cgnix_init_display_state();
        if(state==CGNIX_DISPLAY_BOOT_DISABLED)
            cgnix_console_printf("Display: disabled by build configuration\n");
        else if(state==CGNIX_DISPLAY_BOOT_FAILED)
            cgnix_console_printf("Display: configured but initialization failed\n");
        else
            cgnix_console_printf("Display: %s\n",cgnix_display_is_ready()?"enabled":"initialized, output disabled");
        return 0;
    }
    if(strcmp(argv[1],"black")==0) {
        esp_err_t err=cgnix_display_set_enabled(true);
        if(err==ESP_OK) err=cgnix_display_clear();
        if(err==ESP_OK) cgnix_console_clear();
        if(err!=ESP_OK) { cgnix_console_printf("screen: %s\n",esp_err_to_name(err)); return 1; }
        return 0;
    }
    if(strcmp(argv[1],"on")==0) {
        esp_err_t err=cgnix_display_set_enabled(true);
        if(err==ESP_OK) cgnix_console_refresh();
        if(err!=ESP_OK) { cgnix_console_printf("screen: %s\n",esp_err_to_name(err)); return 1; }
        cgnix_console_printf("Display output enabled.\n");
        return 0;
    }
    if(strcmp(argv[1],"off")==0) {
        esp_err_t err=cgnix_display_set_enabled(false);
        if(err!=ESP_OK) { cgnix_console_printf("screen: %s\n",esp_err_to_name(err)); return 1; }
        cgnix_console_printf("Display output disabled; hard-wired backlight remains powered.\n");
        return 0;
    }
    cgnix_console_printf("Usage: screen [status|black|on|off]\n");
    return 1;
}
static int cmd_clear(int argc,char **argv)
{
    (void)argc;(void)argv;
    cgnix_console_clear();
    return 0;
}
static int cmd_reboot(int argc,char **argv)
{
    (void)argc;(void)argv;
    cgnix_console_printf("Restarting CGNIX...\n");
    fflush(stdout);
    vTaskDelay(pdMS_TO_TICKS(100));
    esp_restart();
    return 0;
}

static void register_commands(void)
{
    const esp_console_cmd_t commands[]={
        {.command="uname",.help="Show OS and platform identity",.func=&cmd_uname},
        {.command="version",.help="Show firmware version and runtime",.func=&cmd_version},
        {.command="uptime",.help="Show time since boot",.func=&cmd_uptime},
        {.command="echo",.help="Write text to the shared console",.func=&cmd_echo},
        {.command="mem",.help="Show heap, internal RAM, DMA RAM and PSRAM",.func=&cmd_mem},
        {.command="ps",.help="Show FreeRTOS task count and current task",.func=&cmd_ps},
        {.command="screen",.help="Inspect or control the display",.func=&cmd_screen},
        {.command="clear",.help="Clear console scrollback and display",.func=&cmd_clear},
        {.command="reboot",.help="Restart the device",.func=&cmd_reboot},
    };
    ESP_ERROR_CHECK(esp_console_register_help_command());
    for(size_t i=0;i<sizeof(commands)/sizeof(commands[0]);++i)
        ESP_ERROR_CHECK(esp_console_cmd_register(&commands[i]));
}

static void start_console(void)
{
    esp_console_repl_config_t repl_config=ESP_CONSOLE_REPL_CONFIG_DEFAULT();
    repl_config.prompt="cgnix> ";
    repl_config.max_cmdline_length=256;
    esp_console_dev_usb_serial_jtag_config_t device_config=
        ESP_CONSOLE_DEV_USB_SERIAL_JTAG_CONFIG_DEFAULT();
    esp_console_repl_t *repl=NULL;
    ESP_ERROR_CHECK(esp_console_new_repl_usb_serial_jtag(&device_config,&repl_config,&repl));
    ESP_ERROR_CHECK(esp_console_start_repl(repl));
}

void app_main(void)
{
    ESP_ERROR_CHECK(cgnix_init_run());
    esp_console_config_t console_config=ESP_CONSOLE_CONFIG_DEFAULT();
    ESP_ERROR_CHECK(esp_console_init(&console_config));
    register_commands();
    cgnix_console_write("USB Serial/JTAG console ready. Type help.\n");
    start_console();
}
