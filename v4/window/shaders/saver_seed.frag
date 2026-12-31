#version 440
#extension GL_GOOGLE_include_directive : require
#include "saver.glsl"
// core/savers/seed.py: V0 time, shoots; V2 seconds of this plant, how much of it is there, pulse, its speed; V3 which; V4 leaf's light, V5-6 the blossoms'; V7-10 the stem in two bends, V11-24 seven shoots, each
// (from, bend), (to, how much has grown, how far its foot is from the seed); V25-32 blossoms x, z, size, open (+2: the other color); V33-40 petals x, z, turned, how bright (+2)
float sap(float far) { float now = V(2).x; if (now < far / V(2).w) return 0.; float s = mod(now - far / V(2).w, V(2).z) - 1.; return exp(-s * s / .18); }
vec2 on(vec2 a, vec2 b, vec2 c, float t) { return mix(mix(a, b, t), mix(b, c, t), t); }
#define GLOW 44.        // mm that the light around a shoot reaches: outside nothing is worked out for it
float ends(float l) { float s = max(0., 1. - l / GLOW); return s * s * (3. - 2. * s); }
vec3 leafy, light;      // the colors found so far: of what lies there, and of what shines around it
float full;
void leaf(vec2 p, vec2 root, vec2 way, float size, float open_, float shine, float r) {
    vec2 q = p - root; if (dot(q, q) > size * size * 1.3 || open_ <= .02) return;
    q = vec2(dot(q, way), way.x * q.y - way.y * q.x) / (size * open_); q.y += .16 * q.x * q.x * (r - .5) * 2.;
    if (q.x < 0. || q.x > 1.) return;
    float wide = .30 * pow(max(sin(PI * pow(q.x, .72)), 0.), .9), d = abs(q.y) - wide, e = 1.2 * px() / size, in_ = smoothstep(e, -e, d);
    if (in_ <= 0.) return;
    float mid = exp(-sq(q.y / .016)), rib = abs(fract((q.x - abs(q.y) * 1.1) * 8.) - .5), veins = smoothstep(.12, .0, rib) * smoothstep(wide, wide * .3, abs(q.y)) * .6;
    vec3 base = V(4).rgb * (.026 + .05 * (1. - abs(q.y) / max(wide, .01)) * (.6 + .4 * q.x)) * (q.y > 0. ? 1. : .62);
    base += V(4).rgb * (mid + veins) * (.05 + .75 * shine) + V(4).rgb * shine * .16 + vec3(.8, .9, 1.) * .012 * smoothstep(.4, .0, abs(q.y - wide * .45)) * noise(q * 9. + r * 9.);
    leafy = mix(leafy, base, in_); full = max(full, in_);
}
void shoot(vec2 p, vec2 a, vec2 b, vec2 c, float grown, float far, float thick, float leaves, float r) {
    if (grown <= 0.) return;
    vec2 low = min(min(a, b), c) - GLOW, high = max(max(a, b), c) + GLOW; if (p.x < low.x || p.y < low.y || p.x > high.x || p.y > high.y) return;
    float t = 0., best = 1e9; vec2 d = b - a, e = a - 2. * b + c;
    for (int i = 0; i <= 6; i++) { float s = grown * float(i) / 6.; vec2 q = a + s * (2. * d + s * e) - p; float l = dot(q, q); if (l < best) { best = l; t = s; } }
    for (int i = 0; i < 2; i++) { vec2 q = a + t * (2. * d + t * e) - p, v = 2. * d + 2. * t * e; t = clamp(t - dot(q, v) / max(dot(v, v) + dot(q, 2. * e), 1.), 0., grown); }
    vec2 q = p - on(a, b, c, t), way = normalize(d + t * e + 1e-4); float l = length(q), L = length(c - a), here = sap(far + t * L);
    float w = thick * mix(1., .38, t) * smoothstep(-.02, .10, grown - t + .02) + .25, n = (way.x * q.y - way.y * q.x) / w;
    // leaves, in turn at both sides, that unfold behind the tip
    for (int k = 0; k < 2; k++) {
        float i = floor(t * leaves + float(k) - .0), s = (i + .35) / leaves; if (s > grown || s <= .03 || s > .97) continue;
        float side = mod(i, 2.) * 2. - 1., since = clamp((grown - s) * 5., 0., 1.), z = hash(vec2(i, r * 31.));
        vec2 root = on(a, b, c, s), dir = normalize(d + s * e + 1e-4), at = turn(dir, side * (.95 - .15 * z + .05 * sin(V(0).x * .7 + i + r * 9.)));
        leaf(p, root, at, (15. + 9. * z) * mix(1.15, .75, s), since * since * (3. - 2. * since), sap(far + s * L + 8.), z);
    }
    float tip = length(p - on(a, b, c, grown)), in_ = smoothstep(px(), -px(), l - w); vec3 skin = V(4).rgb * (.030 + .045 * sqrt(max(0., 1. - n * n)) * (.6 - .4 * n)) + V(4).rgb * here * .85;
    leafy = mix(leafy, skin, in_); full = max(full, in_);
    light += V(4).rgb * (here * (.13 * exp(-l / 9.) + .035 * exp(-l / 36.)) * ends(l) + (grown < 1. ? (.5 * exp(-tip / 5.) + .05 * exp(-tip / 26.)) * ends(tip) : 0.));
}
void blossom(vec2 p, vec4 f, float r) {
    float which = step(1.5, f.w), open_ = f.w - 2. * which; if (open_ <= .01) return;
    vec2 q = p - f.xy; float l = length(q), size = f.z; vec3 color = which > .5 ? V(6).rgb : V(5).rgb, inner = which > .5 ? V(5).rgb : V(6).rgb;
    float glow = sap(V(2).x > 0. ? r : r); light += color * open_ * ((.05 + .24 * glow) * exp(-l / (size * .9)) + (.012 + .06 * glow) * exp(-l / (size * 3.6)));
    if (l > size * 1.2) return;
    float a = atan(q.y, q.x);
    for (int k = 0; k < 2; k++) {
        float n = float(k), petals = 6., turned = a + n * PI / petals + r * 7. + .04 * sin(V(0).x * .5 + r), u = mod(turned, 2. * PI / petals) - PI / petals, reach = size * open_ * (1. - .30 * n);
        float x = l / max(reach, .1), wide = .50 * pow(max(sin(PI * clamp(pow(x, .62), 0., 1.)), 0.), .7) * (.75 + .25 * open_), d = abs(u) * x - wide * .98 , e = 1.4 * px() / reach;
        float in_ = smoothstep(e, -e, max(d, x - 1.)); if (in_ <= 0.) continue;
        float vein = .75 + .25 * smoothstep(.2, .7, noise(vec2(u * 40. + n * 9., x * 3.))), fold = smoothstep(.0, .06, abs(u) * x);
        vec3 c = mix(inner * .8 + .25, color, smoothstep(.05, .55, x)) * (.13 + .30 * x * x + .55 * glow * (1. - .5 * x)) * vein * (.55 + .45 * fold) * (n > .5 ? 1.35 : .85);
        c *= .75 + .5 * smoothstep(-.3, .3, u * (hash(floor(turned * petals / 2. / PI)) - .2));
        leafy = mix(leafy, c, in_); full = max(full, in_);
    }
    float ring = l / (size * open_), dots = length(vec2((fract(a * 9. / 2. / PI + .5) - .5) * 2. * PI / 9. * ring, ring - .20)) - .030, heart = ring - .105;
    leafy = mix(leafy, (vec3(1., .85, .45) * .55 + inner * .3) * (.5 + .9 * glow), smoothstep(.02, -.01, min(dots, heart)));
}
vec3 scene(vec2 p) {
    vec4 s = V(1); vec2 q = (p - s.xy) / s.z; float t = V(0).x, up = q.y / .5625, there = V(2).y; vec3 green = V(4).rgb;
    // a garden at night, far out of focus, and what the plant lights of it
    vec3 c = mix(vec3(.0016, .0030, .0042), vec3(.0030, .0060, .0100), up); float bed = noise(vec2(q.x * 5. + V(3).x, 2.)) * .10 + .06;
    c = mix(c, vec3(.0012, .0022, .0018), smoothstep(.10, -.08, q.y - bed));
    for (int k = 0; k < 2; k++) {
        float n = float(k); vec2 g = q * (7. - 2.5 * n) + vec2(t * .006 * (1. + n), V(3).x + n * 5.), cell = floor(g), o = fract(g) - .5; float r = hash(cell + n * 7.), big = .14 + .20 * hash(cell + 3.);
        o -= (hash2(cell + 1.) - .5) * .3; if (r > .62) c += mix(green, V(5 + int(r * 40.) % 2).rgb, .6) * (r - .62) * .022 * smoothstep(big, big * .82, length(o)) * (.7 + .3 * smoothstep(big * .6, big, length(o))) * (.6 + .4 * sin(t * .2 + r * 50.));
    }
    leafy = vec3(0); light = vec3(0); full = 0.;
    if (there > 0.) {
        vec2 sway = vec2(2.4 * sin(t * .43 + p.y * .008) + 1.1 * sin(t * .97 + p.y * .021), 0.) * smoothstep(0., .8, up), g = p - sway;
        for (int k = 0; k < int(V(0).y); k++) { vec4 a = V(11 + 2 * k), b = V(12 + 2 * k); shoot(g, a.xy, a.zw, b.xy, b.z, b.w, 1.5, 7., float(k) * .137 + .05); }
        for (int k = 0; k < 2; k++) { vec4 a = V(7 + 2 * k), b = V(8 + 2 * k); shoot(g, a.xy, a.zw, b.xy, b.z, b.w, k == 0 ? 3.1 : 2.1, 6., float(k) * .3 + .7); }
        for (int k = 0; k < 8; k++) if (V(25 + k).y > -900.) blossom(g, V(25 + k), length(V(25 + k).xy - V(7).xy) + V(8).w);
        c = mix(c, leafy * there + c * .1, full * there) + light * there;
    }
    for (int k = 0; k < 8; k++) {       // petals that fall, seen from all sides as they turn
        vec4 f = V(33 + k); if (f.y < -900.) continue; float which = step(1.5, f.w); vec2 g = p - f.xy; if (dot(g, g) > 1600.) continue;
        vec3 color = V(5 + int(which)).rgb; c += color * .05 * exp(-length(g) / 12.);
        g = turn(g, f.z); g.x /= .35 + .65 * abs(cos(f.z * 1.3)); float d = length(vec2(g.x, g.y * .62 + g.x * g.x * .04)) - 4.2; c = mix(c, color * (.22 + .22 * smoothstep(-5., 5., g.y)), smoothstep(.5, -.5, d));
    }
    // pollen in the light
    vec2 g = p / 17. + vec2(.5 * sin(t * .21 + p.y * .01), -t * .11), cell = floor(g); float r = hash(cell + V(3).x); if (r > .80) { vec2 o = fract(g) - .5 - (hash2(cell) - .5) * .7; c += (light * 5. + green * .006) * smoothstep(.07, .0, length(o)) * (.5 + .5 * sin(t * (.6 + r) + r * 60.)); }
    return c;
}
