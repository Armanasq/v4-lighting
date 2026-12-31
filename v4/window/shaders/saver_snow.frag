#version 440
#extension GL_GOOGLE_include_directive : require
#include "saver.glsl"
// core/savers/snow.py: V0 time, how much; V2 lamp x, z, how far the piece has gone, whether there is one; V3 that piece's middle, width, its number, which wood; V4 ice, V5 the lamp's light, V6 snow; V7-16 the
// heap at 40 places, V17-26 the piece
float at(int first, float x) {
    x = clamp(x * 40. - .5, 0., 38.999); int i = int(x); float a = V(first + i / 4)[i & 3], b = V(first + (i + 1) / 4)[(i + 1) & 3], f = x - float(i); f = f * f * (3. - 2. * f);
    return mix(a, b, f);
}
float fir(vec2 q, float tall, float r) {        // a fir with its foot at 0: under 0 inside
    float y = q.y / tall; if (y < 0. || y > 1.) return 1.;
    float tier = fract(y * 7.5 + .35 * sin(r * 40.)), wide = (1. - y) * .30 * (.62 + .38 * (1. - tier)) + .004;
    return abs(q.x) / tall - wide * (.86 + .28 * noise(vec2(y * 60., r * 9. + sign(q.x))));
}
vec3 scene(vec2 p) {
    vec4 s = V(1), l = V(2); vec3 ice = V(4).rgb, warm = V(5).rgb, white = V(6).rgb; float t = V(0).x, which = V(3).w;
    vec2 q = (p - s.xy) / s.z, lamp = (l.xy - s.xy) / s.z; float up = q.y / .5625;
    float flick = 1. + .03 * sin(t * 7.1) * sin(t * 2.3);
    vec2 d = q - lamp; float far = length(d);
    // night over the wood: snow clouds, a little lit from below
    vec3 c = ice * mix(.017, .006, up) + white * .0016;
    c += ice * .006 * fbm(vec2(q.x * 3. + t * .006, q.y * 5.), 2);
    float haze = .046 * exp(-far * 7.) + .009 * exp(-far * 2.2);
    c += warm * haze * flick;
    // woods, one behind the other; snow lies on their branches, and the lamp lights the near ones
    for (int k = 0; k < 3; k++) {
        float n = float(k), wide = .040 + .030 * n, x = q.x / wide + n * 5.3 + which, ground = .175 - .035 * n + .012 * sin(q.x * (5. + 3. * n) + n * 2. + which); vec3 tree = c;
        float in_ = 0.;
        for (int j = -1; j <= 1; j++) {
            float id = floor(x) + float(j), r = hash(vec2(id, n + 3.)), r2 = hash(vec2(id, n + 8.)); if (k == 2 && r2 < .38) continue;
            float mid = (id + .5 + (r2 - .5) * .7 - n * 5.3 - which) * wide, tall = (.105 + .085 * n) * (.65 + .6 * r); vec2 f = vec2(q.x - mid, q.y - ground + .012);
            float a = fir(f, tall, r); if (a > 0.) continue;
            float y = f.y / tall, tier = fract(y * 7.5 + .35 * sin(r * 40.));
            vec2 to = lamp - q; float side = clamp(.5 + .5 * sign(to.x) * f.x / (tall * .16), 0., 1.), lit_ = exp(-length(to) * 5.5) * (.25 + .75 * side);
            float snowy = smoothstep(.36, .02, tier) * smoothstep(.0, -.05, a) * (.6 + .5 * noise(f * 500.)) + .5 * smoothstep(-.03, -.003, a) * step(.5, noise(vec2(y * 55., r * 7.)));
            tree = ice * (.0022 + .0016 * (2. - n)) + warm * lit_ * .012 * flick + (ice * .014 + warm * lit_ * .34 * flick) * snowy * (.35 + .25 * n) * white;
            tree = mix(tree, c, .30 - .13 * n); in_ = 1.;
        }
        c = mix(c, tree, in_);
        // the ground of each, with the hollows that the light finds
        float g = ground - q.y; if (g > 0.) {
            float dune = noise(vec2(q.x * 14. + n * 3., q.y * 60.)), pool = exp(-pow(length((q - vec2(lamp.x, ground - .03)) * vec2(1., 2.6)) * 4.6, 1.4));
            vec3 land = white * ice * (.030 + .016 * dune) * (.5 + .25 * n) + white * warm * pool * (.42 + .34 * dune) * .32 * flick;
            land += white * warm * pool * step(.985, hash(floor(p * 1.3))) * (.4 + .6 * sin(t * 1.3 + hash(floor(p)) * 60.)) * .5;      // crystals
            c = mix(c, land, smoothstep(0., .003, g));
        }
    }
    // the lamp: a post, an arm, a bell of iron with snow on it
    float foot = .115; vec2 a = d; float post = max(abs(a.x - .024 * sign(lamp.x)) - .0022, max(q.y - lamp.y - .030, foot - q.y));
    float arm = max(abs(length(a - vec2(.012 * sign(lamp.x), .018)) - .013) - .0011, .018 - a.y), hat = max(abs(a.x) - .013 * smoothstep(.020, .004, a.y) - .0015, max(a.y - .018, .003 - a.y));
    float iron = min(min(post, arm), hat);
    c = mix(c, vec3(.004, .004, .006) + warm * .05 * exp(-far * 40.), smoothstep(.0007, -.0004, iron));
    c = mix(c, white * (ice * .05 + warm * .02), smoothstep(.0007, -.0004, max(abs(a.x) - .010, abs(a.y - .0185 - .0022 * cos(a.x * 150.)) - .0016)));
    c += warm * (1.5 * smoothstep(.0062, .0040, length(a * vec2(1., 1.25))) + .20 * exp(-far * 60.)) * flick;
    float cone = smoothstep(.62, .50, abs(atan(a.x, -a.y))) * exp(-far * 6.5) * step(a.y, 0.); c += warm * cone * .036 * flick;
    // flakes, far ones first: each layer a raster in which every flake sways on its own, and all shine where the lamp reaches
    for (int k = 0; k < 6; k++) {
        float n = float(k), big = 5.5 + n * n * 2.1; vec2 g = p / big; float how = (16. + 7.5 * n) / big;
        g += vec2(.55 * sin(t * (.23 + .05 * n) + n * 2. + g.y * .16) + t * (.05 + .02 * n), t * how + n * 9.7);
        vec2 cell = floor(g); float r = hash(cell + n * 57. + which); if (r > .16 + .13 * V(0).y) continue;
        vec2 o = fract(g) - .5 - (hash2(cell + n) - .5) * .56 - .10 * vec2(sin(t * (1. + r * 5.) + r * 70.), 0.);
        float size = (.045 + .30 * hash(cell + 3.) * .35) * (k > 4 ? 1.35 : 1.), flake = smoothstep(size, size * (k > 3 ? .1 : .4), length(o));
        c += flake * white * (ice * .055 + warm * (.80 * exp(-far * 7.) + .10 * exp(-far * 2.2))) * (k > 4 ? .5 : 1.);
    }
    // the heap on the edge of the monitor, near and out of the lamp's reach, but for what comes from behind it
    float x = (p.x - s.x) / s.z + .5, mm = p.y - s.y, h = at(7, x) , rough = .9 * (noise(vec2(p.x * .22, which)) - .5) + .4 * (noise(vec2(p.x * .9, 3.)) - .5);
    h += rough * min(h, 2.);
    if (mm < h + 1. && h > .3) {
        float slope = (at(7, x + .008) - at(7, x - .008)) / (.016 * s.z), deep = (h - mm);
        vec3 snow = white * (ice * (.10 + .10 * exp(-deep * .25)) + warm * .30 * exp(-abs(x - .5 - lamp.x) * 5.) * exp(-deep * .16) * clamp(.75 - slope * sign(x - .5 - lamp.x) * -1.2, .2, 1.4));
        snow *= .82 + .30 * noise(p * .8) + step(.988, hash(floor(p * 2.2))) * 1.6;
        c = mix(c, snow, smoothstep(-px(), px(), deep));
    }
    if (l.w > .5) {     // the piece that goes
        float tilt = l.z * .012 * (p.x - V(3).x) / max(V(3).y, 1.), z = mm + l.z + tilt * 8., k = at(17, x); k += rough * min(k, 2.);
        if (k > .3) c = mix(c, white * (ice * .20 + warm * .16) * (.8 + .4 * noise(p * .9 + 7.)), smoothstep(-px(), px(), k - z) * smoothstep(-2.5, -1.5, z));
        vec2 g = floor(p * .8 + vec2(0., t * 60.)); c += white * ice * .5 * step(.988, hash(g)) * exp(-sq(sq((p.x - V(3).x) / (V(3).y * .6)))) * exp(-mm / 16.);   // powder
    }
    return c;
}
