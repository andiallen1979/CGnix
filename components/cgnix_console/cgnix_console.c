#include <stdbool.h>
#include <stdarg.h>
#include <stdio.h>
#include <string.h>
#include "cgnix_console.h"
#include "cgnix_display.h"

static char s_lines[CGNIX_CONSOLE_ROWS][CGNIX_CONSOLE_COLUMNS + 1];
static unsigned s_head;
static unsigned s_col;
static bool s_ready;

static unsigned line_index(unsigned visible_row) {
    return (s_head + visible_row) % CGNIX_CONSOLE_ROWS;
}

void cgnix_console_refresh(void) {
    if (!cgnix_display_is_ready()) return;
    for (unsigned row=0; row<CGNIX_CONSOLE_ROWS; ++row)
        (void)cgnix_display_draw_text_line(row,s_lines[line_index(row)]);
}

void cgnix_console_init(void) {
    memset(s_lines,0,sizeof(s_lines));
    s_head=0;
    s_col=0;
    s_ready=true;
    cgnix_console_refresh();
}

void cgnix_console_clear(void) {
    memset(s_lines,0,sizeof(s_lines));
    s_head=0;
    s_col=0;
    if (cgnix_display_is_ready()) (void)cgnix_display_clear();
}

void cgnix_console_write(const char *text) {
    if (!text) return;
    fputs(text,stdout);
    fflush(stdout);
    if (!s_ready) return;
    while (*text) {
        char c=*text++;
        if (c=='\r') continue;
        if (c=='\n' || s_col>=CGNIX_CONSOLE_COLUMNS) {
            s_head=(s_head+1)%CGNIX_CONSOLE_ROWS;
            memset(s_lines[(s_head+CGNIX_CONSOLE_ROWS-1)%CGNIX_CONSOLE_ROWS],0,CGNIX_CONSOLE_COLUMNS+1);
            s_col=0;
            if (c=='\n') continue;
        }
        if ((unsigned char)c>=32 && (unsigned char)c<127 && s_col<CGNIX_CONSOLE_COLUMNS)
            s_lines[(s_head+CGNIX_CONSOLE_ROWS-1)%CGNIX_CONSOLE_ROWS][s_col++]=c;
    }
    cgnix_console_refresh();
}

void cgnix_console_printf(const char *format, ...) {
    char buffer[384];
    va_list args;
    va_start(args,format);
    int n=vsnprintf(buffer,sizeof(buffer),format,args);
    va_end(args);
    if (n<0) return;
    buffer[sizeof(buffer)-1]='\0';
    cgnix_console_write(buffer);
}

/* ESP-IDF log adapter: preserve the normal USB output while mirroring logs. */
int cgnix_console_log_vprintf(const char *format, va_list args)
{
    char buffer[384];
    va_list copy;
    va_copy(copy,args);
    int written=vsnprintf(buffer,sizeof(buffer),format,copy);
    va_end(copy);
    if(written<0) return written;
    buffer[sizeof(buffer)-1]='\0';
    cgnix_console_write(buffer);
    return written;
}
