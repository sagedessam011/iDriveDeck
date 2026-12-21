#ifndef SHIFT_NAMEPLATE_H
#define SHIFT_NAMEPLATE_H

#include <stdbool.h>
#include <stddef.h>
#include <stdio.h>
#include <string.h>

/* Local renderer configuration. Keep the RHMI wire protocol unchanged. */
enum { shift_name_max = 24 };
struct shift_nameplate { char text[shift_name_max + 1]; };

/* Matches the printable ASCII range of the embedded Barlow Condensed atlas. */
static inline bool shift_name_parse(struct shift_nameplate *out, const char *bytes, size_t n)
{
    out->text[0] = 0;
    if (n > shift_name_max + 2) return false;
    if (n && bytes[n-1] == '\n') {
        --n;
        if (n && bytes[n-1] == '\r') --n;
    }
    if (n > shift_name_max) return false;
    while (n && *bytes == ' ') { ++bytes; --n; }
    while (n && bytes[n-1] == ' ') --n;
    if (!n) return false;
    for (size_t i=0; i<n; ++i)
        if ((unsigned char)bytes[i] < 32 || (unsigned char)bytes[i] > 126) return false;
    memcpy(out->text,bytes,n);
    out->text[n]=0;
    return true;
}

static inline bool shift_name_read(struct shift_nameplate *out, const char *path)
{
    out->text[0]=0;
    FILE *file=fopen(path,"rb");
    if (!file) return false;
    char bytes[shift_name_max + 3];
    size_t n=fread(bytes,1,sizeof bytes,file);
    bool ok=!ferror(file) && feof(file) && shift_name_parse(out,bytes,n);
    fclose(file);
    return ok;
}
#endif
