#version 440
#extension GL_GOOGLE_include_directive : require
#include "saver.glsl"
// core/savers/marble.py: V0 time, count, radius, side; V2-4 marbles x, z, turned, there; V5-7 their colors; V8-13 rails; V14 wheel x, z, size, angle; V15 spring x, z, squeezed, fired;
// V16-20 chimes and V21-22 gongs x, z, how loud, which color; V23-25 where each marble was a moment ago, x, z twice; V26 the lamp x, z
const vec3 BRASS = vec3(1., .66, .27), COPPER = vec3(1., .42, .24), STEEL = vec3(.78, .86, .95);
float away(vec2 p, vec2 a, vec2 b, vec2 c, out float side) {   // from a bent line, after Inigo Quilez, solved once by two steps of Newton from the nearest of a few points
    vec2 d = b - a, e = a - 2. * b + c; float t = 0., best = 1e9;
    for (int i = 0; i <= 6; i++) { float s = float(i) / 6.; vec2 q = a + s * (2. * d + s * e) - p; float l = dot(q, q); if (l < best) { best = l; t = s; } }
    for (int i = 0; i < 2; i++) { vec2 q = a + t * (2. * d + t * e) - p, v = 2. * d + 2. * t * e; t = clamp(t - dot(q, v) / max(dot(v, v) + dot(q, 2. * e), 1.), 0., 1.); }
    vec2 q = a + t * (2. * d + t * e) - p, v = d + t * e;
    side = sign(v.x * q.y - v.y * q.x) * sign(v.x);
    return length(q);
}
vec2 mid; float R0;
vec2 room(vec2 q) { return vec2(mid.x + V(0).w * q.x, mid.y + q.y); }
float rails(vec2 p, out float side) {
    float best = 1e9, s;
    side = 0.;
    for (int i = 0; i < 3; i++) {
        vec4 a = V(8 + 2 * i); vec2 c = V(9 + 2 * i).xy;
        vec2 A = room(a.xy), B = room(a.zw), C = room(c), low = min(min(A, B), C), high = max(max(A, B), C), q = max(max(low - p, p - high), 0.);
        float d = length(q); if (d > 34.) { best = min(best, d); continue; }    // far from it: the way to its box is near enough
        d = away(p, A, B, C, s);
        if (d < best) { best = d; side = s; }
    }
    return best;
}
float gong(int i, vec2 p, out vec2 q) { vec4 b = V(21 + i); q = p - room(b.xy + vec2(sign(b.x) * 19., 0.)); return b.y < -10. ? 1e3 : length(q) - 19.; }
float wheel(vec2 p, out vec2 n, out float round_, out float copper) {   // the metal of the wheel: a broad rim, a ring with teeth, spokes, a hub and the cups. How it is turned there, and how far from the middle of the bar
    vec4 w = V(14); vec2 q = p - room(w.xy); float l = length(q), r = R0; copper = 0.;
    n = l > 1e-3 ? q / l : vec2(0, 1); round_ = 1.;
    if (l > w.z + r * 2.4 + 34.) return l - w.z - r * 2.4;
    float a = atan(q.x * V(0).w, q.y) - w.w, rim = l - w.z - r * 1.55;
    float d = abs(rim) - 4.; round_ = clamp(abs(rim) / 4., 0., 1.); vec2 radial = n; n = radial * sign(rim);
    float in_ = l - w.z * .6, teeth = 2.6 + 1.6 * smoothstep(-.35, .35, sin(a * 60.)) * step(0., in_), e = abs(in_) - teeth;
    if (e < d) { d = e; n = radial * sign(in_); round_ = clamp(abs(in_) / teeth, 0., 1.); }
    float step_ = 2. * PI / 8.; a = a - step_ * floor(a / step_ + .5);
    vec2 s = l * vec2(sin(a), cos(a)), across = vec2(radial.y, -radial.x) * V(0).w;
    float thick = mix(4., 2.2, l / w.z); e = max(abs(s.x) - thick, l - w.z - r * 1.5);
    if (e < d) { d = e; n = across * sign(s.x); round_ = clamp(abs(s.x) / thick, 0., 1.); }
    e = l - 17.; if (e < d) { d = e; n = radial * sign(l - 11.5); round_ = l < 6. ? l / 6. : clamp(abs(l - 11.5) / 5.5, 0., 1.); if (l < 6.) n = radial; }
    vec2 c = s - vec2(0, w.z); float shell = length(c) - r * 1.18; e = max(abs(shell) - 1.8, dot(c, vec2(.94, -.34)) - r * .25);
    if (e < d) { d = e; n = (across * c.x + radial * c.y) / max(length(c), .1) * sign(shell); round_ = clamp(abs(shell) / 1.8, 0., 1.); copper = 1.; }
    return d;
}
float machine(vec2 p) {   // how far all of it is, for shadows
    float s, r, k; vec2 n, q; float d = min(rails(p, s) - 3., wheel(p, n, r, k));
    return min(d, min(gong(0, p, q), gong(1, p, q)));
}
vec3 around_(vec3 r) {   // what metal mirrors: a long lamp over it to the left, a window far to the right, and a warm floor
    vec3 c = mix(vec3(.10, .055, .03), vec3(.03, .045, .07), smoothstep(-.5, .5, r.y));
    c += vec3(1., .84, .62) * (2.6 * smoothstep(.80, .97, dot(r, normalize(vec3(-.42, .78, .5)))) + .5 * smoothstep(.2, .95, dot(r, normalize(vec3(-.3, .7, .6)))));
    return c + vec3(.35, .55, .9) * .8 * smoothstep(.86, .97, dot(r, normalize(vec3(.85, -.12, .45))));
}
vec3 marbles_on(vec3 N, vec2 p, vec3 base, float sharp) {
    vec3 c = vec3(0);
    for (int k = 0; k < int(V(0).y); k++) {
        vec4 m = V(2 + k); if (m.w <= 0.) continue;
        vec3 L = vec3(m.xy - p, 20.); float r2 = dot(L, L); L *= inversesqrt(r2);
        c += V(5 + k).rgb / (1. + r2 / 2600.) * m.w * (base * max(dot(N, L), 0.) * 1.6 + pow(max(dot(reflect(-L, N), vec3(0, 0, 1)), 0.), sharp) * 2.4);
    }
    return c;
}
float pool;   // how much of the lamp's light falls here
vec3 metal(vec3 base, vec2 n, float round_, vec2 p) {
    vec3 N = vec3(n * round_, sqrt(max(0., 1. - round_ * round_))), r = vec3(2. * N.z * N.xy, 2. * N.z * N.z - 1.);
    return base * around_(r) * pool + marbles_on(N, p, base, 24.);
}
vec3 glass(vec2 q, float r, float turned, vec3 color) {   // a marble with a ribbon inside, and light of its own
    float z = sqrt(max(0., r * r - dot(q, q))); vec3 N = vec3(q, z) / r, d = refract(vec3(0, 0, -1), N, 1. / 1.5), col = vec3(0), pale = color * .5 + .5;
    float sum_ = 0.;
    for (int i = 0; i < 10; i++) {
        vec3 a = N + d * (float(i) + .5) / 10. * 1.7; if (dot(a, a) > 1.) break;
        a.xy = turn(a.xy, turned); a.yz = turn(a.yz, .5);
        vec2 s = turn(a.xz, a.y * 2.6);
        float ribbon = exp(-sq(s.x * 6.)) * smoothstep(.85, .35, length(a));
        col += mix(color, vec3(1), exp(-sq(s.x * 16.))) * ribbon * .8 * (1. - min(sum_, 1.)); sum_ += ribbon * .3;
    }
    vec3 c = color * (.55 + .5 * pow(max(1. - N.z, 0.), 1.5)) + col * 1.1 + pale * .5 * exp(-dot(q, q) / (r * r * .16));
    c += pale * sq(sq(max(0., dot(N, normalize(vec3(.3, -.8, .45)))))) * .9 + pow(max(1. - N.z, 0.), 3.) * pale * .8;
    vec3 u = vec3(2. * N.z * N.xy, 2. * N.z * N.z - 1.);
    return c + around_(u) * (.10 + .6 * sq(sq(1. - N.z)));
}
vec4 topC; vec3 topN, topA; float topK;   // the metal that lies on top here: its color and how much of the pixel it has, how it is turned, and its own light
void lay(vec3 base, vec2 n, float round_, float much, vec3 own) { if (much > 0.) { topC = vec4(base, max(much, topC.w)); topN = vec3(n, round_); topA = own; } }
vec3 scene(vec2 p) {
    vec4 s = V(1); mid = s.xy; topC = vec4(0); R0 = V(0).z; float r = R0, side; int count = int(V(0).y);
    vec2 lamp = V(26).xy, o = (p - lamp) / s.w; pool = 1.25 / (1. + 2.2 * dot(o, o)); pool *= pool; pool *= smoothstep(-.02, .2, (p.y - s.y) / s.w) * .7 + .3;
    // the board: planks of walnut, lit by the lamp from the upper left, with the shadow of the machine on it, and by each marble, with shadows that wander
    float plank = floor((p.y - s.y) / (s.w * .2)), seam = abs(fract((p.y - s.y) / (s.w * .2)) - .5);
    vec2 g = p * vec2(.006, .055) + plank * vec2(17.3, 5.1); float knots = noise(g * .7), grain = fbm(g + knots * 1.8, 4), fine = noise(p * vec2(.03, .9) + grain * 6.);
    float wood = .35 + .75 * grain; wood *= .85 + .3 * fine; wood *= .8 + .35 * hash(plank);
    vec3 back = mix(vec3(.21, .115, .07), vec3(.52, .31, .19), wood * wood) * wood * (1. - .8 * smoothstep(.492, .5, seam));
    float dark = smoothstep(-2., 9., machine(p + vec2(-11., 15.)));
    vec3 c = back * vec3(1., .80, .56) * pool * .16 * (.25 + .75 * dark);
    for (int k = 0; k < count; k++) {
        vec4 m = V(2 + k); if (m.w <= 0.) continue;
        vec2 d = p - m.xy; float l2 = dot(d, d), shine = 1. / (1. + l2 / 3000.); shine = (shine * shine * 1.25 + .16 * exp(-sqrt(l2) / 150.)) * m.w;
        if (shine < .0015) continue;
        vec2 q = mix(m.xy, p, .42);    // where the light passes the machine on its way to this place of the board
        float shadow = smoothstep(-.5, 3., machine(q) + 1.2);
        c += back * V(5 + k).rgb * shine * mix(.12, 1., max(shadow, exp(-l2 / (r * r * 1.4)))) * 3.4;
    }
    // what is struck lights the board, and a ring of light runs out from it
    for (int i = 0; i < 7; i++) {
        vec4 b = V(16 + i); if (b.y < -10.) continue;
        vec3 tint = V(5 + int(mod(b.w + 1., 3.))).rgb; vec2 q = p - room(b.xy); float l = length(q);
        if (b.z > .004) {
            float far = 20. - 190. * .9 * log(b.z);
            c += (back * 4. + .03) * tint * b.z * (i > 4 ? 1.1 : .5) * (bell(l, 52.) + .25 * bell(l, 120.)) + back * tint * 2.2 * b.z * bell(l - far, 4.5);
        }
        if (i > 4) continue;
        q.y += b.z * 1.4 * sin(V(0).x * 70.);
        if (abs(q.x) > 26. || q.y > 20. || q.y < -60.) continue;
        float wide = 19. - float(i) * 1.3, post = max(abs(q.x) - 1.1, max(q.y, -q.y - 46.));
        lay(BRASS * .6, vec2(clamp(q.x, -1., 1.), 0), .9, cover(post) * smoothstep(-46., -30., q.y), vec3(0));
        float d = box(q - vec2(0, -3.6), vec2(wide, 3.8), 3.6);     // bars of glass, with the light in them
        lay(mix(STEEL, tint, .5), vec2(0, clamp((q.y + 3.6) / 3.8, -1., 1.)), .95 * abs(clamp((q.y + 3.6) / 3.8, -1., 1.)), cover(d), tint * (.10 + b.z * 1.8));
    }
    for (int i = 0; i < 2; i++) {
        vec2 q; float d = gong(i, p, q), l = d + 19.; if (d > 2.) continue;
        vec4 b = V(21 + i); vec3 tint = V(5 + int(mod(b.w + 1., 3.))).rgb;
        float wave_ = sin(l * 1.15 - b.z * 30.) * (.18 + .3 * b.z) + (l < 6. ? l / 6. * .8 : 0.) + (l > 16. ? (l - 16.) / 3. * .8 : 0.);
        lay(BRASS, l > .1 ? q / l : vec2(0, 1), clamp(wave_, -.95, .95), cover(d), tint * b.z * (.5 + .9 * bell(l, 9.)));
    }
    vec2 n; float round_, copper, d = wheel(p, n, round_, copper);
    c *= 1. - .45 * bell(max(d, 0.), 4.);
    lay(copper > .5 ? COPPER : BRASS, n, round_, cover(d), vec3(0));
    // the spring, a coil of steel under a cap
    { vec4 b = V(15); vec2 q = p - room(b.xy); float down = b.z * 13. - b.w * 6., high = 30. - down; q.y += down + r * .95;
      if (abs(q.x) < r * 1.6 && abs(q.y) < 50.) {
        float pan = box(q, vec2(r * 1.2, 2.6), 2.4), coil = 9.;
        if (q.y < 0. && q.y > -high - 2.) { float a = -q.y / high * 5., f = fract(a * 2.); if (mod(floor(a * 2.), 2.) > .5) f = 1. - f; coil = abs(q.x - (f * 2. - 1.) * r * .7) * high / sqrt(high * high + 196. * r * r) - 1.6; }
        lay(STEEL, vec2(.3, .8), clamp((coil + 1.6) / 1.6, 0., 1.), cover(coil), vec3(0));
        lay(COPPER, vec2(0, clamp(q.y / 2.6, -1., 1.)), .9 * abs(clamp(q.y / 2.6, -1., 1.)), cover(pan), vec3(0)); } }
    // the rails: two rods on posts, the far one behind the marble
    for (int i = 0; i < 3; i++) for (int e = 0; e < 2; e++) {
        vec4 a = V(8 + 2 * i); vec2 z = V(9 + 2 * i).xy; float at = e == 0 ? .14 : .84;
        vec2 q = room(mix(mix(a.xy, a.zw, at), mix(a.zw, z, at), at)); float w = p.x - q.x;
        lay(BRASS * .5, vec2(sign(w), 0), clamp(abs(w) / 1.7, 0., 1.), cover(max(abs(w) - 1.7, p.y - q.y)), vec3(0));
    }
    float up, a = rails(p, side), b2 = 1e3;
    c *= 1. - .5 * bell(max(a - 2.4, 0.), 3.5);
    if (a < 14. + r) { b2 = rails(p - vec2(0, r * .55), up); lay(STEEL * .55, vec2(0, up), clamp(b2 / 1.7, 0., 1.), cover(b2 - 1.7), vec3(0)); }
    if (topC.w > 0.) { c = mix(c, metal(topC.rgb, topN.xy, topN.z, p) + topA, topC.w); topC = vec4(0); }
    // the marbles, their light in the air, and behind them the way that they came
    for (int k = 0; k < count; k++) {
        vec4 m = V(2 + k); if (m.w <= 0.) continue;
        vec4 old = V(23 + k); vec2 q = p - m.xy; float l = length(q); vec3 tint = V(5 + k).rgb;
        float tail = .6 * bell(line(p, m.xy, old.xy), r * .55) + .3 * bell(line(p, old.xy, old.zw), r * .5);
        c += tint * m.w * (.10 * bell(l, 70.) + .30 * exp(-l / 20.) + tail * smoothstep(r * 1.5, r * 4., distance(m.xy, old.zw)));
        if (l < r + 1.) c = mix(c, glass(q, r, m.z, tint) * m.w, cover(l - r));
    }
    lay(STEEL, vec2(0, side), clamp(a / 2.6, 0., 1.), cover(a - 2.6), vec3(0));
    if (topC.w > 0.) c = mix(c, metal(topC.rgb, topN.xy, topN.z, p) + topA, topC.w);
    return c;
}
