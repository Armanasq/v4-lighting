#version 440
#extension GL_GOOGLE_include_directive : require
#include "saver.glsl"
// core/savers/own.py: V0 time, how many; V2 which thing, its size, how its tail goes out, the seed; V3-4 the colors; then from V8 on six for each thing: x, z, heading, how much of it is there
// (+2: the colors changed over), and ten points of its tail, two in each
float at(vec2 q, float r) { return cover(length(q) - r); }
void comet(vec2 q, float s, vec3 a, inout vec3 c) { float l = length(q); c += a * (1.4 * exp(-l * l / (s * s * .06)) + .55 * exp(-l / (s * .5)) + .05 * exp(-l / (s * 3.5))); }
void butterfly(vec2 q, float s, vec3 a, vec3 b, float t, inout vec3 c) {
    float beat = .30 + .70 * abs(cos(t * 9.)); vec2 w = vec2(q.x, abs(q.y) / beat) / s; if (max(abs(w.x), w.y) > 1.4) return;
    float way = atan(w.y, w.x - .04), l = length(w - vec2(.04, 0.)), fore = l - 1.16 * pow(max(0., cos((way - .98) * 1.95)), .36) * (1. + .13 * cos((way - .62) * 3.)), hind = l - .74 * pow(max(0., cos((way - 2.30) * 1.85)), .42) * (1. + .025 * cos(way * 17.));
    float d = min(fore, hind), e = 1.5 * px() / s;
    float in_ = smoothstep(e, -e, d), rim = smoothstep(-.13, -.04, d) * (1. - .55 * smoothstep(.025, .0, abs(d + .06))), r = length(w - vec2(-.02, .0)), vein = .82 + .18 * sin(atan(w.y, w.x + .1) * 22.);
    vec3 wing = mix(a, b, smoothstep(.15, .95, r)) * (.30 + .30 * beat) * vein * (hind < fore ? .72 : 1.); wing = mix(wing, b * .06, rim);
    vec2 eye = w - vec2(.56, .74); wing += vec3(1.) * .35 * smoothstep(.07, .04, length(eye)) * (1. - rim);
    c = mix(c, wing, in_ * .94);
    c = mix(c, a * .10 + .012, smoothstep(e, -e, length(vec2((w.x - .06) * .17, q.y / s)) - .062));
    float feel = abs(q.y / s - .5 * (w.x - .22) * (w.x - .1) - .02); if (w.x > .22 && w.x < .55) c += a * .10 * smoothstep(.02, .0, abs(abs(q.y / s) - .9 * (w.x - .22) * (w.x + .1)));
}
void plane(vec2 q, float s, vec3 a, vec3 b, inout vec3 c) {     // a folded sheet, seen a little from above: the far wing, the keel and the near wing
    vec2 w = q / s; if (max(abs(w.x), abs(w.y)) > 1.2) return; float e = 1.2 * px() / s;
    #define SIDE(p, u, v) (((p).y - (u).y) * ((v).x - (u).x) - ((p).x - (u).x) * ((v).y - (u).y)) / length(v - u)
    vec2 nose = vec2(1., .06), mid = vec2(-.72, .02), far_ = vec2(-.66, .46), near = vec2(-.92, -.40), keel = vec2(-.62, -.26);
    float one = max(max(SIDE(w, nose, mid), SIDE(w, mid, far_)), SIDE(w, far_, nose)), two = max(max(SIDE(w, nose, keel), SIDE(w, keel, mid)), SIDE(w, mid, nose)), three = max(max(SIDE(w, nose, near), SIDE(w, near, mid)), SIDE(w, mid, nose));
    c = mix(c, mix(a, vec3(1.), .25) * (.30 + .10 * w.x), smoothstep(e, -e, one)); c = mix(c, b * .10, smoothstep(e, -e, two)); c = mix(c, mix(a, vec3(1.), .35) * (.50 + .16 * w.x), smoothstep(e, -e, three));
    c += a * .25 * smoothstep(.02, .0, abs(SIDE(w, nose, mid))) * step(three, .01);
}
void bubble(vec2 q, float s, vec3 a, vec3 b, float t, inout vec3 c) {
    float wob = 1. + .02 * sin(atan(q.y, q.x) * 2. + t * 2.3), l = length(q) / (s * wob); if (l > 1.1) return; float e = 1.3 * px() / s, in_ = smoothstep(1. + e, 1. - e, l);
    float z = sqrt(max(0., 1. - min(l, 1.) * min(l, 1.))), film = 5. * (1. - z) + 1.6 * fbm(q / s * 1.4 + vec2(t * .10, -t * .16), 3) + .8 * q.y / s;
    vec3 skin = .5 + .5 * cos(2. * PI * (film * vec3(1., 1.18, 1.42) + vec3(0., .1, .25))); skin = mix(skin, mix(a, b, .5 + .5 * sin(film * 4.)), .55);     // the colors of a thin film
    c = mix(c, c * .75 + skin * (.03 + .55 * pow(1. - z, 1.6)), in_);
    c += vec3(1.) * (.85 * exp(-sq(length(q / s - vec2(-.38, .46)) / .10)) + .30 * exp(-sq(length(q / s - vec2(.42, -.48)) / .13))) * in_;
}
vec3 scene(vec2 p) {
    vec4 s = V(1); vec2 q = (p - s.xy) / s.z; float t = V(0).x, up = q.y / .5625, size = V(2).y; int what = int(V(2).x);
    // night with far stars, and a haze that the things light
    float haze = fbm(q * 2.6 + vec2(V(2).w, t * .008), 3); vec3 c = mix(vec3(.0012, .0016, .0030), V(4).rgb * .009 + vec3(.0010, .0016, .0036), smoothstep(.25, .85, haze) * (1. - .5 * up)), glow = vec3(0.);
    vec2 g = q * 62., cell = floor(g); float r = hash(cell + V(2).w); if (r > .955) { vec2 o = fract(g) - .5 - (hash2(cell) - .5) * .6; c += mix(vec3(.75, .85, 1.), V(3).rgb, .3) * (r - .955) * 5. * smoothstep(.11, .0, length(o)) * (.7 + .3 * sin(t * (.4 + r) + r * 90.)); }
    for (int n = 0; n < int(V(0).y); n++) {
        vec4 h = V(8 + 6 * n); float turned = step(1.5, h.w), much = h.w - 2. * turned; vec3 a = turned > .5 ? V(4).rgb : V(3).rgb, b = turned > .5 ? V(3).rgb : V(4).rgb;
        vec2 one = h.xy; float best = 0., gone = 0., wide = size * (what == 0 ? .34 : .16);
        for (int k = 0; k < 9; k++) {
            vec4 pair = V(9 + 6 * n + (k + 1) / 2); vec2 two = (k + 1) % 2 == 0 ? pair.xy : pair.zw, from = k == 0 ? h.xy : one;
            if (from.y > -900. && two.y > -900.) {
                vec2 low = min(from, two) - 26., high = max(from, two) + 26.;
                if (p.x > low.x && p.y > low.y && p.x < high.x && p.y < high.y) {
                    vec2 d = two - from; float f = clamp(dot(p - from, d) / max(dot(d, d), 1e-6), 0., 1.), l = length(p - from - d * f), old = (float(k) + f) / 9., w = wide * (1. - .75 * old) + .3, ends = max(0., 1. - l / 26.);
                    best = max(best, exp(-V(2).z * old) * (1. - old) * (.85 * exp(-l * l / (w * w)) + .16 * exp(-l / (w * 3. + 2.)) * ends * ends));
                }
            }
            one = two;
        }
        c += mix(b, a, best * .6) * best * much * (what == 0 ? 1.1 : what == 2 ? .22 : .30);
        if (h.y < -900.) continue;
        vec2 o = p - h.xy; float far = length(o); glow += a * much * (.05 * exp(-far / 30.) + .075 * bell(far, 72.));
        if (far > size * 1.7 && what > 0) continue;
        float since = t + float(n) * 1.7; vec3 before = c;
        if (what == 0) comet(o, size, mix(a, vec3(1.), .35), c);
        else if (what == 1) butterfly(turn(o, -h.z), size, a, b, since, c);
        else if (what == 2) { if (cos(h.z) < 0.) { o.x = -o.x; plane(turn(o, -(PI - h.z)), size, a, b, c); } else plane(turn(o, -h.z), size, a, b, c); }
        else if (what == 3) lantern(turn(o, .07 * sin(since * .8)), size, a, b, since, c);
        else bubble(o, size, a, b, since, c);
        c = mix(before, c, much);
    }
    return c + glow * (.7 + .9 * haze);
}
