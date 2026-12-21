#ifndef ID6_SURFACE_DRAW_H
#define ID6_SURFACE_DRAW_H

#include "surface_protocol.h"
#include "shift_nameplate.h"

enum canvas_channel_order { canvas_rgba, canvas_bgra };

struct canvas {
    unsigned char *buffer;
    int width, height, stride;
    enum canvas_channel_order order;
    unsigned accent_rgb;
};

unsigned surface_tach(const struct surface_state *state);
void surface_draw(struct canvas canvas, const struct surface_state *state);
void surface_draw_frame(struct canvas canvas, const struct surface_state *state,
                        unsigned theme, unsigned wallpaper, const struct shift_nameplate *plate,
                        bool inverted_alert);
void surface_draw_configured(struct canvas canvas, const struct surface_state *state,
                             unsigned theme, unsigned wallpaper, const struct shift_nameplate *plate);
void surface_draw_themed(struct canvas canvas, const struct surface_state *state, unsigned theme, unsigned wallpaper);

#endif
