/* Independent host render of one machine-readable ShiftDeck frame for ARM tests. */
#include "surface_draw.h"
#include "deck_accent.h"
#include <stdlib.h>

int main(int argc, char **argv)
{
    if (argc != 5) return 1;
    int w=atoi(argv[1]), h=atoi(argv[2]);
    struct surface_state sample;
    struct shift_nameplate plate;
    if (!shift_name_parse(&plate,argv[3],strlen(argv[3])) ||
        fread(&sample,1,sizeof sample,stdin)!=sizeof sample) return 1;
    size_t n=(size_t)w*h*4;
    unsigned char *image=malloc(n);
    if (!image) return 1;
    struct canvas c = {image,w,h,w*4,canvas_bgra,id6_default_accent};
    surface_draw_frame(c,&sample,0,0,&plate,atoi(argv[4])!=0);
    int ok=fwrite(image,1,n,stdout)==n;
    free(image);
    return !ok;
}
