#include "surface_animation.h"
#include "deck_theme.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>

/* For an optional independent comparison, link an upstream surface_draw.c
 * with its public entry points renamed to upstream_* at compile time. */
#ifdef REFERENCE
void upstream_surface_draw_themed(struct canvas, const struct surface_state *, unsigned, unsigned);
#else
#define upstream_surface_draw_themed surface_draw_themed
#endif
static unsigned char a[1920*720*4], b[sizeof a];
static struct canvas c={a,1280,480,1280*4,canvas_rgba,0x77e5de};
static struct surface_state state={.page=surface_shift,.selection=216,.shift_target=6500};
static struct shift_nameplate plate;

static void config(void)
{
    assert(shift_name_read(&plate,"packages/nameplate.txt"));
    assert(!shift_name_read(&plate,"build/nonexistent.txt") && !plate.text[0]);
    assert(shift_name_parse(&plate," A B \r\n",7) && !strcmp(plate.text,"A B"));
    assert(!shift_name_parse(&plate,"a\nb",3));
    assert(!shift_name_parse(&plate,"a\0b",3));
    assert(!shift_name_parse(&plate,"\x80",1));
    assert(!shift_name_parse(&plate,"   ",3));
    assert(!shift_name_parse(&plate,"",0));
    assert(!shift_name_parse(&plate,"0123456789012345678901234",25));
    assert(shift_name_parse(&plate,"SAGED\n",6));
}

/* Count fully opaque ink in the caption, excluding the digits and tach. */
static int count(int red)
{
    int n=0;
    for (int y=230;y<272;y++) for(int x=364;x<916;x++) {
        unsigned char *p=a+c.stride*y+x*4;
        if (red ? (p[0]==255 && p[1]==75 && p[2]==80)
                : (p[0]<80 && p[1]>130 && p[2]==255)) ++n;
    }
    return n;
}

static void draw(int rpm)
{
    if (rpm<0) strcpy(state.values[1],"--");
    else snprintf(state.values[1],surface_text_size,"%d rpm",rpm);
    surface_draw_configured(c,&state,0,0,&plate);
}

static void thresholds(void)
{
    for (unsigned target=6000;target<=8000;target+=100) {
        state.shift_target=target;
        state.tach_visual=0;
        draw(0);
        assert(!count(0) && !count(1));
        draw(target/2);
        int half=count(0);
        assert(half>0 && !count(1));
        draw(target-1);
        assert(count(0)>half && !count(1));
        state.tach_visual=1+target/2;
        draw(target-1);
        assert(count(0)==half);
        draw(target);
        assert(count(1)>half && !count(0)); /* red despite eased bar lag */
        draw(target+10);
        assert(count(1)>half);
        draw(-1);
        assert(!count(0) && !count(1));
    }
    state.tach_visual=0;
    state.shift_target=0;
    draw(6499);
    assert(!count(1));
    draw(6500);
    assert(count(1));
    state.shift_target=7000;
    draw(6500);
    assert(count(0) && !count(1));
    c.order=canvas_bgra;
    draw(7000);
    c.order=canvas_rgba;
    memcpy(b,a,sizeof a);
    draw(7000);
    for (int i=0;i<c.stride*c.height;i+=4)
        assert(a[i]==b[i+2] && a[i+1]==b[i+1] && a[i+2]==b[i]);
}

/* Sample the bottom row of each slanted segment at 1280 x 480. The 400
 * painted columns (ignoring gaps) each represent 20 RPM. */
static unsigned bar_pixel(unsigned column)
{
    unsigned segment=column/10;
    unsigned x=25+14*segment+(31+segment/4)/6+column%10;
    const unsigned char *p=a+358*c.stride+2*x*4;
    return (unsigned)p[0]<<16 | (unsigned)p[1]<<8 | p[2];
}

static void red_zones(void)
{
    for(unsigned target=6000;target<=8000;target+=100) {
        state.shift_target=target;
        unsigned edge=target==8000 ? 398 : target/20;
        state.tach_visual=0;
        draw(0);
        for(unsigned x=0;x<400;x++)
            assert(bar_pixel(x)==(x<edge ? 0x1b222d : 0x432124));
        draw(target-1);
        assert(bar_pixel(edge)==0x432124);
        draw(target);
        assert(bar_pixel(edge-1)==0xf4a941);
        assert(bar_pixel(edge)==0xff4b50);
        draw(8000);
        for(unsigned x=0;x<400;x++) {
            unsigned expected=x>=edge ? 0xff4b50 : x>=(target-1200)/20 ? 0xf4a941 :
                              x>=170 ? 0x647bff : 0x22adfa;
            assert(bar_pixel(x)==expected);
        }
        /* Crossings use the latest sample even while the bar is catching up. */
        state.tach_visual=4001;
        draw(target);
        assert(bar_pixel(edge)==0xff4b50);
        state.tach_visual=8001;
        draw(target-1);
        assert(bar_pixel(edge)==0x432124);
        draw(-1);
        assert(bar_pixel(edge)==0x432124);
    }
    state.tach_visual=0;
    state.shift_target=0;
    draw(0);
    assert(bar_pixel(324)==0x1b222d && bar_pixel(325)==0x432124);
}

/* Exclude the chevrons and RPM unit so they cannot mask missing digits. */
static unsigned ink_pixels(unsigned top, unsigned bottom, unsigned rgb)
{
    unsigned n=0;
    for(unsigned y=2*top;y<2*bottom;y++)
        for(unsigned x=540;x<740;x++) {
            const unsigned char *p=a+c.stride*y+4*x;
            if (((unsigned)p[0]<<16 | (unsigned)p[1]<<8 | p[2])==rgb) ++n;
        }
    return n;
}

static void alerts(void)
{
    struct surface_animation anim={0};
    for(unsigned t=6000;t<=8000;t+=100) {
        state.shift_target=t;
        state.tach_visual=2001; /* Confirm the alert ignores the lagging bar. */
        draw(t-1001);
        assert(ink_pixels(61,115,0xf4f8ff));
        draw(t-1000);
        assert(ink_pixels(61,115,0xffb34a));
        draw(t-401);
        assert(ink_pixels(61,115,0xffb34a));
        draw(t-400);
        assert(ink_pixels(61,115,0xff782b));
        draw(t-1);
        assert(ink_pixels(61,115,0xff782b));
        draw(t);
        assert(ink_pixels(65,112,0xff4b50) && count(1));
        assert(ink_pixels(59,62,0xff303c)>1000);
        assert(ink_pixels(65,112,0x090b0e)>5000);
        surface_draw_frame(c,&state,0,0,&plate,true);
        assert(ink_pixels(65,112,0xffffff) && ink_pixels(115,136,0xffffff));
        assert(ink_pixels(59,62,0x851021)>1000);
        assert(ink_pixels(65,112,0xbf1023)>5000);
        assert(!ink_pixels(61,139,0xff4b50));
        surface_draw_frame(c,&state,0,0,NULL,true);
        assert(ink_pixels(61,115,0xffffff));
    }
    state.shift_target=6500;
    state.tach_visual=0;
    draw(6500);
    tach_animation_update(&anim,&state,100);
    assert(!shift_flash_inverted(&anim,100) && shift_flash_delay(&anim,100)==300);
    tach_animation_update(&anim,&state,300); /* unchanged keepalive */
    assert(!shift_flash_inverted(&anim,399) && shift_flash_delay(&anim,399)==1);
    assert(shift_flash_inverted(&anim,400) && shift_flash_delay(&anim,400)==300);
    draw(6600);
    tach_animation_update(&anim,&state,430);
    assert(shift_flash_inverted(&anim,430) && !shift_flash_inverted(&anim,700));
    state.shift_target=6700;
    tach_animation_update(&anim,&state,1010);
    assert(!shift_flash_inverted(&anim,1010) && !shift_flash_delay(&anim,1010));
    state.shift_target=6500;
    tach_animation_update(&anim,&state,1020);
    assert(!shift_flash_inverted(&anim,1020) && shift_flash_inverted(&anim,1320));
    draw(6499);
    tach_animation_update(&anim,&state,1330);
    assert(!shift_flash_delay(&anim,1330));
    draw(6500);
    tach_animation_update(&anim,&state,1340);
    assert(!shift_flash_inverted(&anim,1340) && shift_flash_delay(&anim,1340)==300);
    draw(-1);
    tach_animation_update(&anim,&state,1650);
    assert(!shift_flash_delay(&anim,1650) && !shift_flash_inverted(&anim,1650));
    assert(!ink_pixels(61,139,0xff4b50));
    draw(6500);
    tach_animation_update(&anim,&state,1700);
    state.page=surface_hidden;
    tach_animation_update(&anim,&state,2020);
    assert(!shift_flash_delay(&anim,2020));
    state.page=surface_shift;
}

static void animation(void)
{
    struct surface_animation anim={0};
    draw(1000);
    tach_animation_update(&anim,&state,100);
    draw(5000);
    tach_animation_update(&anim,&state,120);
    assert(tach_animation_value(&anim,120)==1001);
    assert(tach_animation_value(&anim,136)==4001);
    assert(tach_animation_value(&anim,152)==5001);
    draw(-1);
    tach_animation_update(&anim,&state,153);
    assert(!tach_animation_value(&anim,153));
}

static void displays(void)
{
    const int panels[][2]={{800,480},{960,480},{1280,480},{1440,540},{1920,720}};
    const char *names[]={"SAGED","W","WWWWWWWWWWWWWWWWWWWWWWWW","Track car 01"};
    /* At 6800 the new threshold coincides with upstream’s fixed boundary. */
    state.shift_target=6800;
    strcpy(state.values[1],"5260 rpm");
    strcpy(state.values[0],"73 km/h");
    for(int i=0;i<5;i++) {
        c.width=panels[i][0];
        c.height=panels[i][1];
        c.stride=c.width*4;
        struct canvas stock=c;
        stock.buffer=b;
        for(int theme=0;theme<theme_count;theme++) {
            upstream_surface_draw_themed(stock,&state,theme,0);
            assert(!shift_name_parse(&plate,"",0));
            surface_draw_configured(c,&state,theme,0,&plate);
            assert(!memcmp(a,b,c.height*c.stride));
            for (int j=0;j<4;j++) {
                assert(shift_name_parse(&plate,names[j],strlen(names[j])));
                surface_draw_configured(c,&state,theme,0,&plate);
                int changed=0;
                for(int y=0;y<c.height;y++){
                    int off=y*c.stride;
                    if(y<94*c.height/240 || y>=140*c.height/240)
                        assert(!memcmp(a+off,b+off,c.stride));
                    else {
                        int side=160*c.width/640*4;
                        assert(!memcmp(a+off,b+off,side));
                        assert(!memcmp(a+off+c.stride-side,b+off+c.stride-side,side));
                        if(y>=115*c.height/240 && memcmp(a+off,b+off,c.stride)) changed++;
                    }
                }
                assert(changed);
            }

            /* Only the central warning may change between the two phases. */
            strcpy(state.values[1],"6800 rpm");
            surface_draw_frame(stock,&state,theme,0,&plate,false);
            surface_draw_frame(c,&state,theme,0,&plate,true);
            assert(memcmp(a,b,c.height*c.stride));
            int left=168*c.width/640*4, right=472*c.width/640*4;
            for (int y=0;y<c.height;y++) {
                int off=y*c.stride;
                if (y<59*c.height/240 || y>=139*c.height/240) {
                    assert(!memcmp(a+off,b+off,c.stride));
                } else {
                    assert(!memcmp(a+off,b+off,left));
                    assert(!memcmp(a+off+right,b+off+right,c.stride-right));
                }
            }
            strcpy(state.values[1],"5260 rpm");
        }

        /* All other pages must stay identical to upstream, including themes. */
        for (int page=surface_boost;page<=surface_hud;page++) {
            if(page==surface_shift || page==8 ||
               (page>surface_hidden && !companion_surface_page(page)))continue;
            state.launch_mode=companion_surface_page(page) ? 100 : 0;
            state.page=page;
            for (int theme=0;theme<theme_count;theme++) {
                surface_draw_configured(c,&state,theme,0,&plate);
                upstream_surface_draw_themed(stock,&state,theme,0);
                assert(!memcmp(a,b,c.stride*c.height));
            }
        }
        state.page=surface_shift;
        state.launch_mode=0;
    }
}

int main(void)
{
    config();
    thresholds();
    red_zones();
    alerts();
    animation();
    displays();
    puts("Passed configuration, 21 targets and red zones, synchronized alerts, animation, channel order, 5 panels, 4 themes and isolation checks.");
}
