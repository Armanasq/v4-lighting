#version 440
#extension GL_GOOGLE_include_directive : require
#include "saver.glsl"
// core/savers/lanterns.py: V0 time, lanterns; V2 the boat's x, the far shore, the seed, how near a lantern is that starts; V3-5 the colors; V6 the light of all together; V8-33 lanterns x, z, size, 100 parts of light + hue
const float TALL = 27.;
vec3 tone(float v) { return v < .5 ? mix(V(3).rgb, V(4).rgb, v * 2.) : mix(V(4).rgb, V(5).rgb, v * 2. - 1.); }
float ridge(float x, float n) { return fbm(vec2(x * (2.2 + n) + V(2).z + n * 9., n), 5); }
vec3 scene(vec2 p) {
    vec4 s = V(1); vec2 q = (p - s.xy) / s.w; float t = V(0).x, shore = V(2).y, y = q.y; int count = int(V(0).y);
    bool water = y < shore; float deep = max(shore - y, 0.) / shore;    // 0 at the far shore to 1 at the lower edge
    // small waves, that look flatter the farther they are
    float far = 1. / (deep * 1.1 + .05); vec2 w = vec2(q.x * far * 2.2, far * 5.); float wave_ = 0.;
    if (water) wave_ = (noise(w * vec2(1., 3.2) + vec2(t * .22, t * .7)) + .6 * noise(w * vec2(2.3, 7.1) + vec2(-t * .31, t * 1.1)) - .8) * 2.;
    float my = water ? shore + (shore - y) * 1.9 + wave_ * .05 * (.2 + deep) : y, mx = q.x + (water ? wave_ * .012 * (.3 + deep) : 0.);
    // night: a trace of light over the mountains, and stars
    vec3 c = mix(vec3(.010, .015, .034), vec3(.0012, .0022, .0075), smoothstep(shore, 1., my));
    vec2 g = vec2(mx, my) * 42., cell = floor(g); float r = hash(cell + V(2).z);
    if (r > .93 && !water) { vec2 o = fract(g) - .5 - (hash2(cell) - .5) * .7; c += vec3(.8, .88, 1.) * (r - .93) * 3.4 * smoothstep(.09, .0, length(o)) * (.7 + .3 * sin(t * (.5 + r) + r * 80.)); }
    vec3 all_ = V(6).rgb;
    if (my < shore + .32) for (int n = 0; n < 3; n++) {       // the mountains, the near ones darker. The more lanterns hang over them, the more of them one sees
        float k = float(n), top = shore + (.24 - .085 * k) * (.35 + ridge(mx, k)) * (1.1 - .3 * k), d = top - my, e = max(px() / s.w * 1.5, water ? .006 : 0.);
        if (d < -e) continue;
        float rough = d < .09 && all_.r + all_.g + all_.b > .002 ? fbm(turn(vec2(mx * 26., my * 34.), .7 + k), 4) : 0.;
        vec3 stone = mix(vec3(.0075, .011, .023), vec3(.0012, .0018, .0040), k / 2.) + all_ * (.030 - .008 * k) * smoothstep(.09, 0., d) * (.35 + 1.3 * pow(rough, 1.6));
        c = mix(c, stone, smoothstep(-e, e, d));
    }
    if (water) {
        c = c * (.72 + .28 * wave_ * .5) * mix(.95, .55, deep) + vec3(.0006, .0012, .0026);
        for (int i = 0; i < count; i++) {   // the mirror of each, also of those that hang on the wall by now
            vec4 l = V(8 + i); if (l.z <= 0.) continue;
            vec2 o = (l.xy - s.xy) / s.w; float at = min((o.y - shore) / 1.9, shore * .86) , dx = q.x - o.x * mix(1., .93, deep) + wave_ * .030 * (.25 + deep), dy = (shore - y) - at;
            if (abs(dx) > .26) continue;
            float wide = .010 + .034 * deep * l.z, column = exp(-dx * dx / (wide * wide)) * exp(-sq(max(dy, 0.) / .10)) * exp(-sq(max(-dy, 0.) / (.10 + .5 * at)));
            float glints = smoothstep(-.25, .55, wave_ + .25); vec3 a = tone(fract(l.w)) * floor(l.w) / 99.;
            c += a * column * (.10 + .75 * glints) * (.45 + .4 * l.z) + a * exp(-dx * dx / .012) * .010 * (.5 + glints);
        }
    }
    // the boat, and who sits in it
    vec2 b = p - vec2(V(2).x, s.y + s.w * (shore - .135) + .9 * sin(t * .8)); b = turn(b, .018 * sin(t * .6)); float near = V(2).w;
    if (abs(b.x) < 60. && abs(b.y) < 40.) {
        float hull = max(max(b.y - 1.2 - .0052 * b.x * b.x * .55, -b.y - 6.5 + .0019 * b.x * b.x), abs(b.x) - 33.);
        float body = min(length((b - vec2(-6., 6.5)) * vec2(1.15, .72)) - 5.2, length(b - vec2(-5.2, 14.6)) - 2.7), arm = line(b, vec2(-4., 10.5), vec2(6.5 , 13.5 + 3. * near)) - 1.05, oar = line(b, vec2(8., 3.), vec2(33., -8.)) - .55;
        float d = min(min(hull, body), min(arm, oar)), rim = smoothstep(-1.6, 0., d); vec3 warm = tone(.35);
        c = mix(c, vec3(.0020, .0026, .0042) + (warm * .20 * near + all_ * .05 + .004) * rim * smoothstep(-4., 8., b.y + b.x * .12), cover(d, px()));
        if (b.y < -5.) c *= 1. - .55 * smoothstep(42., 26., abs(b.x)) * smoothstep(-5., -8., b.y) * smoothstep(-34., -12., b.y);
    }
    for (int i = 0; i < count; i++) {       // the lanterns themselves
        vec4 l = V(8 + i); if (l.z <= 0.) continue;
        vec2 o = p - l.xy; float size = TALL * l.z, d = length(o), much = floor(l.w) / 99.; if (d > 260.) continue;
        vec3 a = tone(fract(l.w));
        c += a * much * l.z * (water ? .4 : 1.) * (.10 * bell(d, 46. * max(l.z, .6)) + .13 * exp(-d / (size * .75)));
        if (d < size * 1.5) { vec3 with_ = c; lantern(turn(o, .08 * sin(t * .8 + float(i))), size, a * .8 + vec3(.42, .24, .10), a, t + float(i) * 1.7, with_); c = mix(c, with_, much); }
    }
    return c;
}
