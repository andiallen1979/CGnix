#include <stdbool.h>
#include <stdint.h>
#include <string.h>

#include "cgnix_display.h"

#include "esp_err.h"
#include "esp_heap_caps.h"
#include "driver/spi_master.h"
#include "esp_lcd_io_spi.h"
#include "esp_lcd_panel_io.h"
#include "esp_lcd_panel_ops.h"
#include "esp_lcd_panel_st7789.h"

/* Existing, verified YD-ESP32-23 / GMT020-02 wiring. */
#define PIN_LCD_SCLK       12
#define PIN_LCD_MOSI       11
#define PIN_LCD_CS         10
#define PIN_LCD_DC          9
#define PIN_LCD_RST        14

#define LCD_WIDTH         240
#define LCD_HEIGHT        320
#define STRIPE_HEIGHT      40
#define LCD_PCLK_HZ  (10 * 1000 * 1000)

static esp_lcd_panel_io_handle_t s_io;
static esp_lcd_panel_handle_t s_panel;
static uint8_t *s_black_buffer;
static bool s_initialized;

esp_err_t cgnix_display_clear(void)
{
    if (!s_initialized || s_panel == NULL || s_black_buffer == NULL) {
        return ESP_ERR_INVALID_STATE;
    }

    memset(s_black_buffer, 0, LCD_WIDTH * STRIPE_HEIGHT * 2);

    for (int y = 0; y < LCD_HEIGHT; y += STRIPE_HEIGHT) {
        esp_err_t err = esp_lcd_panel_draw_bitmap(
            s_panel, 0, y, LCD_WIDTH, y + STRIPE_HEIGHT, s_black_buffer);
        if (err != ESP_OK) {
            return err;
        }
    }
    return ESP_OK;
}

esp_err_t cgnix_display_set_enabled(bool enabled)
{
    if (!s_initialized || s_panel == NULL) {
        return ESP_ERR_INVALID_STATE;
    }
    return esp_lcd_panel_disp_on_off(s_panel, enabled);
}

esp_err_t cgnix_display_init(void)
{
    if (s_initialized) {
        return ESP_OK;
    }

    const spi_bus_config_t bus_config = {
        .sclk_io_num = PIN_LCD_SCLK,
        .mosi_io_num = PIN_LCD_MOSI,
        .miso_io_num = -1,
        .quadwp_io_num = -1,
        .quadhd_io_num = -1,
        .max_transfer_sz = LCD_WIDTH * STRIPE_HEIGHT * 2,
    };

    esp_err_t err = spi_bus_initialize(SPI2_HOST, &bus_config, SPI_DMA_CH_AUTO);
    if (err != ESP_OK) {
        return err;
    }

    const esp_lcd_panel_io_spi_config_t io_config = {
        .dc_gpio_num = PIN_LCD_DC,
        .cs_gpio_num = PIN_LCD_CS,
        .pclk_hz = LCD_PCLK_HZ,
        .lcd_cmd_bits = 8,
        .lcd_param_bits = 8,
        .spi_mode = 0,
        .trans_queue_depth = 10,
    };

    err = esp_lcd_new_panel_io_spi(SPI2_HOST, &io_config, &s_io);
    if (err != ESP_OK) {
        return err;
    }

    const esp_lcd_panel_dev_config_t panel_config = {
        .reset_gpio_num = PIN_LCD_RST,
        .rgb_ele_order = LCD_RGB_ELEMENT_ORDER_RGB,
        .bits_per_pixel = 16,
    };

    err = esp_lcd_new_panel_st7789(s_io, &panel_config, &s_panel);
    if (err != ESP_OK) {
        return err;
    }

    err = esp_lcd_panel_reset(s_panel);
    if (err != ESP_OK) {
        return err;
    }
    err = esp_lcd_panel_init(s_panel);
    if (err != ESP_OK) {
        return err;
    }
    err = esp_lcd_panel_invert_color(s_panel, true);
    if (err != ESP_OK) {
        return err;
    }

    s_black_buffer = heap_caps_malloc(
        LCD_WIDTH * STRIPE_HEIGHT * 2, MALLOC_CAP_DMA | MALLOC_CAP_INTERNAL);
    if (s_black_buffer == NULL) {
        return ESP_ERR_NO_MEM;
    }

    s_initialized = true;

    /* Turn the panel output on, then paint every pixel black. */
    err = esp_lcd_panel_disp_on_off(s_panel, true);
    if (err != ESP_OK) {
        s_initialized = false;
        return err;
    }
    return cgnix_display_clear();
}
