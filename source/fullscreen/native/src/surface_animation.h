#ifndef ID6_SURFACE_ANIMATION_H
#define ID6_SURFACE_ANIMATION_H

#include "surface_draw.h"
#include "shift_alert.h"

enum { tach_transition_ms = 32, shift_half_period_ms = 300 };

struct surface_animation {
    uint32_t page;
    unsigned start, target;
    uint64_t since;
    uint64_t shift_since;
    bool shifting;
};

static inline unsigned tach_animation_value(const struct surface_animation *a, uint64_t now)
{
    if (a->start == a->target || now >= a->since + tach_transition_ms)
        return a->target;
    int delta = (int)a->target - (int)a->start;
    const int remaining = tach_transition_ms - (int)(now-a->since);
    return a->target - delta*remaining*remaining/(tach_transition_ms*tach_transition_ms);
}

static inline void tach_animation_update(struct surface_animation *a,
                                        const struct surface_state *s, uint64_t now)
{
    unsigned target = surface_tach(s);
    bool shifting=shift_cue_for(target,shift_target_rpm(s->shift_target))==shift_now;
    if (shifting && (!a->shifting || a->page!=s->page)) a->shift_since=now;
    a->shifting=shifting;
    if (s->page != a->page || !target || !a->target) {
        a->page = s->page;
        a->start = a->target = target;
        a->since = now;
    } else if (target != a->target) {
        a->start = tach_animation_value(a,now);
        a->target = target;
        a->since = now;
    }
}

/* Phase belongs to the renderer. Keep the telemetry protocol unchanged and
 * avoid restarting the flash on each incoming sample or idle keepalive. */
static inline bool shift_flash_inverted(const struct surface_animation *a, uint64_t now)
{
    return a->shifting && ((now-a->shift_since)/shift_half_period_ms)%2u;
}

static inline unsigned shift_flash_delay(const struct surface_animation *a, uint64_t now)
{
    return a->shifting ? shift_half_period_ms-(now-a->shift_since)%shift_half_period_ms : 0;
}

#endif
