#version 440
#extension GL_GOOGLE_include_directive : require
#include "saver.glsl"
// The place around the picture, for the page Screen saver (window/savers.py): the wall above y 0, below it the desk, seen flat (FLAT), and the floor before it. V0 how many lamps, width and depth
// of the desk, whether there is a picture; V1 where; from V2 on two for each lamp: x, z, 0, what it is (2 behind the monitor, 3 at the desk's rear edge, 4 below it), and its light
#define FLAT .42
float fall(float l, float h) { float s = h * h / (h * h + l * l); return s * s; }
vec3 wall(vec2 p) {
    vec3 c = vec3(0.);
    for (int n = 0; n < int(V(0).x); n++) { vec4 l = V(2 + 2 * n); if (l.w < 3.5) c += V(3 + 2 * n).rgb * (l.w < 2.5 ? .95 * fall(length(p - l.xy), 80.) : 1.05 * fall(length((p - l.xy) * vec2(.55, 1.)), 62.)); }
    return c;
}
vec3 scene(vec2 p) {
    float front = -V(0).z * FLAT, half_ = V(0).y / 2.;
    vec3 lit = vec3(0.);
    if (p.y > 0.) lit = vec3(.0105, .0115, .0150) * (.55 + .45 * exp(-abs(p.x) / 900.)) + wall(p) * (.94 + .06 * noise(p * .35));
    else if (p.y > front && abs(p.x) < half_) {
        float s = -p.y / FLAT, grain = noise(vec2(p.x * .012, p.y * .35)) * .5 + noise(vec2(p.x * .05, p.y * 1.4)) * .5;
        lit = vec3(.0210, .0165, .0140) * (.75 + .5 * grain) + wall(vec2(p.x, s * .55)) * .10 * exp(-s / 240.);
        lit += vec3(.02) * smoothstep(2.2, .0, p.y - front);
    } else {
        for (int n = 0; n < int(V(0).x); n++) { vec4 l = V(2 + 2 * n); if (l.w > 3.5) lit += V(3 + 2 * n).rgb * .60 * fall(p.x - l.x, 230.) * smoothstep(front - 150., front - 12., p.y); }
        lit += vec3(.0045, .0048, .0060);
    }
    return lit;
}
