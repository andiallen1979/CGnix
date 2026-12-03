#pragma once
#include <stdarg.h>
#define CGNIX_CONSOLE_ROWS 40
#define CGNIX_CONSOLE_COLUMNS 40
void cgnix_console_init(void);
void cgnix_console_write(const char *text);
void cgnix_console_printf(const char *format, ...);
void cgnix_console_clear(void);
void cgnix_console_refresh(void);
int cgnix_console_log_vprintf(const char *format, va_list args);
