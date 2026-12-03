#include <stdbool.h>
#include <stdint.h>
#include <string.h>
#include "cgnix_display.h"
#if __has_include("cgnix_board_config.h")
#include "cgnix_board_config.h"
#endif
#include "esp_err.h"
#include "esp_heap_caps.h"
#include "driver/spi_master.h"
#include "esp_lcd_io_spi.h"
#include "esp_lcd_panel_io.h"
#include "esp_lcd_panel_ops.h"
#include "esp_lcd_panel_st7789.h"

#ifndef CGNIX_LCD_SPI_MODE
#define CGNIX_LCD_SPI_MODE 0
#endif
#ifndef CGNIX_LCD_COLOR_INVERSION
#define CGNIX_LCD_COLOR_INVERSION 1
#endif
#ifndef CGNIX_LCD_RGB_ORDER_BGR
#define CGNIX_LCD_RGB_ORDER_BGR 0
#endif

/* Direct ESP-IDF builds retain the documented first-board defaults. */
#ifndef CGNIX_PIN_LCD_SCLK
#define CGNIX_PIN_LCD_SCLK 12
#define CGNIX_PIN_LCD_MOSI 11
#define CGNIX_PIN_LCD_CS 10
#define CGNIX_PIN_LCD_DC 9
#define CGNIX_PIN_LCD_RST 14
#define CGNIX_LCD_WIDTH 240
#define CGNIX_LCD_HEIGHT 320
#define CGNIX_LCD_CLOCK_HZ 10000000
#define CGNIX_LCD_DMA_STRIPE_LINES 40
#endif

#define PIN_LCD_SCLK CGNIX_PIN_LCD_SCLK
#define PIN_LCD_MOSI CGNIX_PIN_LCD_MOSI
#define PIN_LCD_CS CGNIX_PIN_LCD_CS
#define PIN_LCD_DC CGNIX_PIN_LCD_DC
#define PIN_LCD_RST CGNIX_PIN_LCD_RST
#define LCD_WIDTH CGNIX_LCD_WIDTH
#define LCD_HEIGHT CGNIX_LCD_HEIGHT
#define STRIPE_HEIGHT CGNIX_LCD_DMA_STRIPE_LINES
#define LCD_PCLK_HZ CGNIX_LCD_CLOCK_HZ
#define CELL_W 6
#define CELL_H 8
#define BLACK 0x0000
#define WHITE 0xffff

static esp_lcd_panel_io_handle_t s_io;
static esp_lcd_panel_handle_t s_panel;
static uint8_t *s_black_buffer;
static uint16_t *s_text_row;
static bool s_initialized;
static bool s_enabled;

static const uint8_t *glyph(char c)
{
    static const uint8_t blank[5]={0,0,0,0,0};
    static const uint8_t unknown[5]={2,1,0x51,9,6};
    static const uint8_t digits[10][5]={
        {0x3e,0x51,0x49,0x45,0x3e},{0,0x42,0x7f,0x40,0},
        {0x42,0x61,0x51,0x49,0x46},{0x21,0x41,0x45,0x4b,0x31},
        {0x18,0x14,0x12,0x7f,0x10},{0x27,0x45,0x45,0x45,0x39},
        {0x3c,0x4a,0x49,0x49,0x30},{1,0x71,9,5,3},
        {0x36,0x49,0x49,0x49,0x36},{6,0x49,0x49,0x29,0x1e}
    };
    static const uint8_t letters[26][5]={
        {0x7e,0x11,0x11,0x11,0x7e},{0x7f,0x49,0x49,0x49,0x36},
        {0x3e,0x41,0x41,0x41,0x22},{0x7f,0x41,0x41,0x22,0x1c},
        {0x7f,0x49,0x49,0x49,0x41},{0x7f,9,9,9,1},
        {0x3e,0x41,0x49,0x49,0x7a},{0x7f,8,8,8,0x7f},
        {0,0x41,0x7f,0x41,0},{0x20,0x40,0x41,0x3f,1},
        {0x7f,8,0x14,0x22,0x41},{0x7f,0x40,0x40,0x40,0x40},
        {0x7f,2,0x0c,2,0x7f},{0x7f,4,8,0x10,0x7f},
        {0x3e,0x41,0x41,0x41,0x3e},{0x7f,9,9,9,6},
        {0x3e,0x41,0x51,0x21,0x5e},{0x7f,9,0x19,0x29,0x46},
        {0x46,0x49,0x49,0x49,0x31},{1,1,0x7f,1,1},
        {0x3f,0x40,0x40,0x40,0x3f},{0x1f,0x20,0x40,0x20,0x1f},
        {0x3f,0x40,0x38,0x40,0x3f},{0x63,0x14,8,0x14,0x63},
        {7,8,0x70,8,7},{0x61,0x51,0x49,0x45,0x43}
    };
    if (c>='0' && c<='9') return digits[(unsigned)(c-'0')];
    if (c>='a' && c<='z') c=(char)(c-'a'+'A');
    if (c>='A' && c<='Z') return letters[(unsigned)(c-'A')];
    switch(c) {
    case ' ': return blank;
    case '-': { static const uint8_t g[5]={8,8,8,8,8}; return g; }
    case '_': { static const uint8_t g[5]={0x40,0x40,0x40,0x40,0x40}; return g; }
    case '.': { static const uint8_t g[5]={0,0x60,0x60,0,0}; return g; }
    case ':': { static const uint8_t g[5]={0,0x36,0x36,0,0}; return g; }
    case '/': { static const uint8_t g[5]={0x20,0x10,8,4,2}; return g; }
    case '>': { static const uint8_t g[5]={0x41,0x22,0x14,8,0}; return g; }
    case '<': { static const uint8_t g[5]={0,8,0x14,0x22,0x41}; return g; }
    case '=': { static const uint8_t g[5]={0x14,0x14,0x14,0x14,0x14}; return g; }
    case '!': { static const uint8_t g[5]={0,0,0x5f,0,0}; return g; }
    case '?': return unknown;
    default: return unknown;
    }
}

static void paint_glyph(uint16_t *dst,unsigned x,const uint8_t *bits)
{
    for(unsigned col=0;col<5;++col)
        for(unsigned row=0;row<7;++row)
            if(bits[col]&(1u<<row)) dst[row*LCD_WIDTH+x+col]=WHITE;
}

bool cgnix_display_is_ready(void) { return s_initialized && s_enabled; }

esp_err_t cgnix_display_clear(void)
{
    if(!s_initialized || !s_panel || !s_black_buffer) return ESP_ERR_INVALID_STATE;
    memset(s_black_buffer,0,LCD_WIDTH*STRIPE_HEIGHT*2);
    for(int y=0;y<LCD_HEIGHT;y+=STRIPE_HEIGHT) {
        esp_err_t err=esp_lcd_panel_draw_bitmap(s_panel,0,y,LCD_WIDTH,y+STRIPE_HEIGHT,s_black_buffer);
        if(err!=ESP_OK) return err;
    }
    return ESP_OK;
}

esp_err_t cgnix_display_set_enabled(bool enabled)
{
    if(!s_initialized || !s_panel) return ESP_ERR_INVALID_STATE;
    esp_err_t err=esp_lcd_panel_disp_on_off(s_panel,enabled);
    if(err==ESP_OK) s_enabled=enabled;
    return err;
}

esp_err_t cgnix_display_draw_text_line(unsigned row,const char *text)
{
    if(!cgnix_display_is_ready() || row>=CGNIX_DISPLAY_ROWS || !s_text_row) return ESP_ERR_INVALID_STATE;
    for(unsigned i=0;i<LCD_WIDTH*CELL_H;++i) s_text_row[i]=BLACK;
    if(!text) text="";
    for(unsigned col=0;col<CGNIX_DISPLAY_COLUMNS && text[col];++col)
        paint_glyph(s_text_row,col*CELL_W,glyph(text[col]));
    return esp_lcd_panel_draw_bitmap(s_panel,0,row*CELL_H,LCD_WIDTH,(row+1)*CELL_H,s_text_row);
}

esp_err_t cgnix_display_init(void)
{
    if(s_initialized) return ESP_OK;
    const spi_bus_config_t bus_config={
        .sclk_io_num=PIN_LCD_SCLK,.mosi_io_num=PIN_LCD_MOSI,.miso_io_num=-1,
        .quadwp_io_num=-1,.quadhd_io_num=-1,.max_transfer_sz=LCD_WIDTH*STRIPE_HEIGHT*2,
    };
    esp_err_t err=spi_bus_initialize(SPI2_HOST,&bus_config,SPI_DMA_CH_AUTO);
    if(err!=ESP_OK) return err;
    const esp_lcd_panel_io_spi_config_t io_config={
        .dc_gpio_num=PIN_LCD_DC,.cs_gpio_num=PIN_LCD_CS,.pclk_hz=LCD_PCLK_HZ,
        .lcd_cmd_bits=8,.lcd_param_bits=8,.spi_mode=CGNIX_LCD_SPI_MODE,.trans_queue_depth=10,
    };
    err=esp_lcd_new_panel_io_spi(SPI2_HOST,&io_config,&s_io);
    if(err!=ESP_OK) return err;
    const esp_lcd_panel_dev_config_t panel_config={
        .reset_gpio_num=PIN_LCD_RST,\n        .rgb_ele_order=CGNIX_LCD_RGB_ORDER_BGR ? LCD_RGB_ELEMENT_ORDER_BGR : LCD_RGB_ELEMENT_ORDER_RGB,\n        .bits_per_pixel=16,
    };
    err=esp_lcd_new_panel_st7789(s_io,&panel_config,&s_panel);
    if(err!=ESP_OK) return err;
    if((err=esp_lcd_panel_reset(s_panel))!=ESP_OK) return err;
    if((err=esp_lcd_panel_init(s_panel))!=ESP_OK) return err;
    if((err=esp_lcd_panel_invert_color(s_panel,CGNIX_LCD_COLOR_INVERSION != 0))!=ESP_OK) return err;
    s_black_buffer=heap_caps_malloc(LCD_WIDTH*STRIPE_HEIGHT*2,MALLOC_CAP_DMA|MALLOC_CAP_INTERNAL);
    s_text_row=heap_caps_malloc(LCD_WIDTH*CELL_H*2,MALLOC_CAP_DMA|MALLOC_CAP_INTERNAL);
    if(!s_black_buffer || !s_text_row) return ESP_ERR_NO_MEM;
    s_initialized=true;
    if((err=esp_lcd_panel_disp_on_off(s_panel,true))!=ESP_OK) { s_initialized=false; return err; }
    s_enabled=true;
    return cgnix_display_clear();
}
