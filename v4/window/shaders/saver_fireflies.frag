#version 440
#extension GL_GOOGLE_include_directive : require
#include "saver.glsl"
// core/savers/fireflies.py: V0 time, count; V2-41 flies x, z, how bright, how turned; V42 their color; V43 the night's; V44 which meadow, how much in step, flashes since the start; V45 moon x, z, how large
// a wood of spruces that stand on `base`: how much of the pixel at height v over it is tree, `size` the tallest
float spruces(float x, float v, float size, float n, float e) {
    float c = 0., wide = size * .30; float at = x / wide;
    for (int j = -1; j <= 1; j++) {
        float id = floor(at) + float(j), r = hash(vec2(id, n)), tall = size * (.42 + .58 * r * r), mid = (id + .5 + (hash(vec2(id, n + 3.)) - .5) * .8) * wide, h = v / tall;
        if (h < 1.) { float tier = fract(h * 6.5 + r), half_ = tall * .235 * (1. - h) * (1.15 - .55 * tier) + size * .006; c = max(c, smoothstep(e, -e, abs(x - mid) - half_)); }
    }
    return c;
}
float hills(float x, float n) { return .55 * noise(vec2(x * 1.7, n)) + .28 * noise(vec2(x * 5.1, n + 3.)) + .17 * noise(vec2(x * 17., n + 7.)); }
vec3 scene(vec2 p) {
    vec4 s = V(1); vec3 fly = V(42).rgb, night = V(43).rgb; float w = s.z, t = V(0).x, place = V(44).x;
    vec2 q = vec2(p.x - s.x, p.y - s.y) / w;                         // across -.5 to .5, up from 0
    vec3 light = vec3(0), air = vec3(0), body = vec3(0); int count = int(V(0).y);
    for (int i = 0; i < count; i++) {
        vec4 f = V(2 + i);        vec2 d = p - f.xy; float l2 = dot(d, d);
        light += fly * f.z * (900. / (900. + l2)) * exp(-l2 * 1.1e-5);
        float l = sqrt(l2);
        air += fly * f.z * (.16 * exp(-l / 26.) + .75 * exp(-l / 5.));
        body += (fly + .55) * f.z * 2.4 * smoothstep(2.3, .5, length(turn(d, f.w * .6) * vec2(1., 1.7)));
    }
    // the sky, with stars that the dark leaves
    float up = q.y / .56;
    vec3 c = night * (.010 + .030 * exp(-3.2 * max(up - .28, 0.)));
    vec3 M = V(45).xyz, silver = mix(vec3(.80, .88, 1.), night / max(night.b, .01), .25); vec2 m = (p - M.xy) / M.z; float lm = length(m);
    float veil = fbm(vec2(q.x * 3.2 - t * .006, q.y * 8. + place), 3);
    c += silver * (.075 * exp(-lm * .16) + .030 * exp(-lm * .045)) * (.55 + .9 * veil);
    if (lm < 1.1) {
        float seas = .66 + .34 * smoothstep(.30, .62, fbm(m * 1.6 + 7., 3)); c = mix(c, vec3(1., .96, .86) * .92 * seas * (.75 + .25 * sqrt(max(0., 1. - lm * lm))), smoothstep(1. + px() / M.z, 1. - px() / M.z, lm));
    }
    c *= 1. - .35 * smoothstep(.52, .75, veil) * smoothstep(3., .0, lm);
    vec2 cell = floor(q * 150.); float star = hash(cell + place), when = hash(cell + 9.);
    if (star > .972 && up > .3) { vec2 o = fract(q * 150.) - .5 - (hash2(cell) - .5) * .7; c += vec3(.8, .88, 1.) * (star - .972) * 7. * (.75 + .25 * sin(t * (1. + 2. * when) + when * 40.)) * smoothstep(.16, .0, length(o)) * smoothstep(.3, .6, up); }
    // woods behind woods, the mist between them, and what the flies light of it
    float mist = q.y < .5 ? noise(vec2(q.x * 3. + t * .012, q.y * 7. - t * .006)) * .6 + .25 : 0.;
    if (q.y < .5) for (int k = 0; k < 3; k++) {
        float n = float(k), far = .40 - .085 * n, top = far + (.13 - .03 * n) * hills(q.x * (1. + .4 * n) + place + n * 11., n * 5.) - .06;
        float v = q.y - top;
        float e = .0009, in_ = v < 0. ? 1. : v > .09 ? 0. : spruces(q.x + n * 3.1, v, .052 + .018 * n, n + place, e), rim = v < -.002 || v > .09 ? 0. : in_ * (1. - spruces(q.x + n * 3.1 + .0022 * sign(M.x - p.x), v + .0016, .052 + .018 * n, n + place, e));
        vec3 wood = night * (.0060 - .0022 * n) + light * (.0022 + .0035 * n) * vec3(.5, .8, .4) + silver * (.022 - .003 * n) * rim * step(0., v);      // the moon on the edges of the trees
        c = mix(c, wood, in_);
        float low = far - .045; c += (night * .011 + silver * .050 + light * .030) * mist * exp(-sq((q.y - low) * 17.));
        // more of them far away between the woods: small, each in a room of its own, in step when the near ones are
        float size = .034 + .020 * n; vec2 g = vec2(q.x + n * .37, q.y) / size, id = floor(g); float r = hash(id + n * 31. + place);
        if (r > .5 && abs((id.y + .5) * size - far + .045) < .085) {
            vec2 h = hash2(id + n * 7.) * 6.283; vec2 at = .5 + .27 * vec2(sin(t * (.23 + .3 * r) + h.x) + .3 * sin(t * .9 + h.y), sin(t * (.31 + .2 * r) + h.y));
            float turn_ = fract(V(44).z + (1. - V(44).y) * r * 7.3 - V(44).y * (.25 + .35 * n * .3 + abs(q.x) * .3)) * 3.5, shine = smoothstep(0., .12, turn_) * exp(-max(0., turn_ - .12) / .5);
            float l = length(fract(g) - at) * size; c += fly * shine * (.9 * smoothstep(.0016 + .0005 * n, .0004, l) + .20 * exp(-l / (.0032 + .0012 * n)) * smoothstep(.5, .2, max(abs(fract(g).x - .5), abs(fract(g).y - .5))));
        }
    }
    // the ground, then grass before grass: each blade a bent line that sways
    float ground = .055 + .02 * noise(vec2(q.x * 3., place));
    c = mix(c, night * .002 + light * vec3(.05, .10, .03) * .35, smoothstep(.02, -.01, q.y - ground));
    c += silver * .010 * smoothstep(.05, .0, abs(q.y - ground - .02)) * noise(vec2(q.x * 90., q.y * 40.));      // dew
    c += air * .55;                                                // flies behind the grass
    if (q.y < .28) for (int k = 0; k < 4; k++) {
        float n = float(k), wide = .012 + .0055 * n, x = q.x / wide + n * 7.3; vec3 lit_ = night * (.0050 - .0009 * n) + light * vec3(.10, .17, .05) * (.35 + .20 * n);
        for (int j = -2; j <= 2; j++) {
            float id = floor(x) + float(j), r1 = hash(vec2(id, n + place)), r2 = hash(vec2(id, n + 5.));
            float tall = (.085 + .115 * r1 * r1 + .02 * n) * (1. + .3 * sin(id * wide * 23. + place + n)), h = clamp(q.y / tall, 0., 1.);
            float lean = (r2 - .5) * 2.6 + .5 * sin(t * (.5 + .3 * r1) + id * .35 + n) * (.7 + .3 * sin(id * .11 - t * .6 + n));
            float mid = (id + .5 + (r2 - .5) * .7 + lean * h * h - n * 7.3) * wide, thick = (.0011 + .0006 * n) * (1. - h * .92);
            float in_ = smoothstep(thick + .0007, thick - .0005, abs(q.x - mid)) * step(q.y, tall);
            float rim = smoothstep(-.2, 1., (q.x - mid) / max(thick, 1e-5) * sign(M.x - p.x)); c = mix(c, lit_ * (.45 + .9 * h) * (.75 + .5 * r1) + silver * .055 * rim * h * h * (.5 + .5 * r2), in_ * .95);
        }
    }
    return c + air * .45 + body;
}
