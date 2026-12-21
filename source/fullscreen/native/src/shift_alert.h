#ifndef SHIFT_ALERT_H
#define SHIFT_ALERT_H

/* These are the same zero-based lamp indices used by the upper strip. */
enum { first_amber_lamp=6, first_red_lamp=9, last_shift_lamp=11 };
enum shift_cue { shift_normal, shift_amber, shift_orange, shift_now };

static inline unsigned shift_target_rpm(unsigned setting)
{
    return setting>=6000 && setting<=8000 ? setting : 6500;
}

static inline unsigned shift_lamp_rpm(unsigned target, unsigned lamp)
{
    return target-(last_shift_lamp-lamp)*200u;
}

/* surface_tach encodes a valid RPM as RPM+1 and unavailable as zero.
 * Use the live reading, never the rounded digits or eased bar. */
static inline enum shift_cue shift_cue_for(unsigned sample, unsigned target)
{
    if (sample>target) return shift_now;
    if (sample>shift_lamp_rpm(target,first_red_lamp)) return shift_orange;
    if (sample>shift_lamp_rpm(target,first_amber_lamp)) return shift_amber;
    return shift_normal;
}

#endif
