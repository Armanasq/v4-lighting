#version 440
#extension GL_GOOGLE_include_directive : require
#include "saver.glsl"
// core/savers/lighthouse.py: V0 time, ships; V2 lamp x, z, where the beam points, how wide it is; V3 which coast, side; V4 its light, V5 the night's, V6 the ships' lanterns; V7-9 ships: across, how far, way, roll
// A sea in depth: the eye is 1 above it, the picture 1.6 wide at the distance 1. The lighthouse stands 9 away
const float EYE = 1.1, FAR = 9., LENS = 1.15; const float HORIZON = .335;    // of the picture's width: FROM its lower edge .. see at()
vec2 at(vec3 v, float hz) { return vec2(v.x, v.y - EYE) * LENS / v.z + vec2(0., hz); }     // x, height, away
float lobe(float a) { a = mod(a + PI, 2. * PI) - PI; return exp(-.5 * a * a / (V(2).w * V(2).w)); }
float ship(vec2 g, float way) {     // a freighter, 2 long, standing at 0
    g.x *= way; float hull = max(abs(g.x + .02) - .98 - .16 * g.y * sign(g.x), max(g.y - .20 - .10 * smoothstep(.72, .95, g.x), -g.y - .02));
    float house = box(g - vec2(-.68, .42), vec2(.17, .24), .02), top = box(g - vec2(-.66, .70), vec2(.10, .08), .01), stack = box(g - vec2(-.80, .74), vec2(.045, .14), .01);
    float load = 9.; for (int i = 0; i < 4; i++) load = min(load, box(g - vec2(-.30 + .27 * float(i), .31), vec2(.118, .11 + .035 * mod(float(i), 2.)), .01));
    float mast = min(box(g - vec2(.76, .48), vec2(.008, .26), .0), box(g - vec2(-.62, .92), vec2(.007, .15), .0));
    return min(min(min(hull, house), min(top, stack)), min(load, mast));
}
vec3 scene(vec2 p) {
    vec4 s = V(1), l = V(2); vec3 lamp = V(4).rgb, night = V(5).rgb, lantern = V(6).rgb; float t = V(0).x, which = V(3).x, turned = l.z;
    vec2 q = (p - s.xy) / s.z, L = (l.xy - s.xy) / s.z; float hz = .235, big = smoothstep(.75, 1., sin(turned)) , look = pow(max(sin(turned), 0.), 30.);
    // where the lamp is in depth, so that it stands in the picture where the lights know it
    float hl = EYE + (L.y - hz) * FAR / LENS; vec3 W = vec3(L.x * FAR / LENS, hl, FAR); float c1 = cos(turned), s1 = sin(turned);
    vec3 c = night * mix(.020, .0045, smoothstep(.0, .33, q.y - hz)) + lamp * .0008; float up = q.y - hz;
    if (up > 0.) {
        vec2 g = floor(q * 165.); float star = hash(g + which); float veil = smoothstep(.42, .78, fbm(vec2(q.x * 2.6 - t * .004, q.y * 6. + which), 4));
        if (star > .974) c += vec3(.82, .9, 1.) * (star - .974) * 8. * (.7 + .3 * sin(t * (1. + star) + star * 800.)) * smoothstep(.22, .03, length(fract(q * 165.) - .5)) * smoothstep(.01, .14, up) * (1. - veil);
        c += night * .012 * veil + lamp * .010 * veil * exp(-length(q - L) * 5.);
    }
    // the beam in the haze: a line in depth from the lamp to where it goes out of sight, or toward the eye and past it
    vec3 air = vec3(0);
    {
        float co = c1, si = s1; vec2 way = vec2(LENS * co + L.x * si, (L.y - hz) * si); float n = length(way);
        way /= max(n, 1e-4); vec2 d = q - L; float a = dot(d, way), side = abs(d.x * way.y - d.y * way.x); if (a < 0.) { a = 0.; side = length(d); }
        // how far along the arm in depth: the picture's place a belongs to the distance r from the lamp
        float close = si > 0. ? si : 0., gone = si < 0. ? n / max(-si, 1e-3) : 1e3;                          // to the vanishing point
        float r = a * FAR / max(LENS * n / LENS + (si > 0. ? a * si : a * si), .02) ; r = si < 0. ? a * FAR / max(n + a * si, .012) : a * FAR / (n + a * si);
        float deep = max(FAR - r * si, .35), wide = (.05 + r * .085) * LENS / deep + .0018;
        float thick = exp(-.5 * side * side / (wide * wide)) / (1. + 9. * r * .10) * smoothstep(gone, gone * .985, a);
        float haze = .55 + .75 * fbm(vec2(q.x * 7. - t * .05, q.y * 15. + t * .02) + which, 2);
        air += lamp * thick * haze * (.17 + .55 * pow(close, 6.)) * .85;
    }
    // the sea: each place of it lies so far out, and its waves are drawn in that size
    float sea = 0.;
    if (up < 0.) {
        float D = EYE * LENS / max(-up, .0012), X = q.x * D / LENS; vec2 w = vec2(X, D);
        float fade = exp(-D * .030), a1 = noise(w * vec2(.9, 2.6) + vec2(t * .20, -t * .75)), a2 = noise(w * vec2(2.6, 7.) + vec2(-t * .35, -t * 1.25)), a3 = noise(w * vec2(8., 19.) + vec2(t * .5, -t * 2.1));
        float slope = (a1 - .5) * .9 + (a2 - .5) * .75 * smoothstep(60., 6., D) + (a3 - .5) * .6 * smoothstep(22., 2., D);
        vec2 from = w - W.xz; float r = length(from), th = atan(-from.y, from.x), lit_ = lobe(th - turned);
        for (int i = 0; i < int(V(0).y); i++) {         // behind a ship there is no light
            vec4 v = V(7 + i); float off = 0.; vec2 o = vec2(v.x * s.w / s.z * 0. + v.x, 0.); float Ds = 6.4 * v.y; vec2 to = vec2(v.x * Ds / LENS, Ds) - W.xz; float rs = length(to), ts = atan(-to.y, to.x), dth = th - ts; dth -= 2. * PI * floor(dth / (2. * PI) + .5);
            if (r > rs) lit_ *= 1. - .85 * smoothstep(.62 / rs, .40 / rs, abs(dth));
        }
        c = night * (.0075 + .017 * smoothstep(.15, .9, slope + .5) * fade) ;
        c += lamp * lit_ * (.05 + 1.5 * pow(clamp(slope + .42, 0., 1.), 5.) * (.6 + a3)) / (1. + r * r * .035) * (.55 + .45 * smoothstep(0., .02, -up));
        // the road of light that the lamp lays on the water toward the eye
        float road = exp(-sq((q.x - L.x * (1. - 0.)) / (.012 + .10 * -up * 1.6))); c += lamp * road * pow(clamp(slope + .45, 0., 1.), 6.) * (.10 + 1.8 * look * step(0., 1.)) * .8;
        c += night * .10 * smoothstep(.80, .95, a1 * .6 + a2 * .4 + a3 * .12) * smoothstep(18., 3., D);     // foam
        sea = 1.;
    }
    c = mix(c, night * .020 + lamp * .003, exp(-abs(up) * 150.) * .7);
    // ships
    for (int i = 0; i < int(V(0).y); i++) {
        vec4 v = V(7 + i); float D = 6.4 * v.y, foot = hz - EYE * LENS / D, size = .50 * LENS / D; vec2 g = (q - vec2(v.x, foot + .0010 * v.w)) / size; g = turn(g, .018 * v.w);
        if (abs(g.x) < 1.3 && g.y > -.6 && g.y < 1.3) {
            vec2 to = vec2(v.x * D / LENS, D) - W.xz; float lit_ = lobe(atan(-to.y, to.x) - turned), in_ = smoothstep(px() / s.z / size, -px() / s.z / size, ship(g, v.z));
            vec3 body = night * .010 + lamp * lit_ * (.018 + .075 * noise(g * vec2(26., 9.))) * (.45 + .9 * smoothstep(-.1, .7, g.y)) * (.7 + .3 * noise(vec2(g.y * 60., 1.)));
            float row = abs(g.x * v.z + .68) < .15 ? step(.45, fract((g.x * v.z + .68) * 22.)) * smoothstep(.022, .012, abs(abs(g.y - .50) - .055)) : 0.;
            c = mix(c, body + lantern * row * .8, in_ * step(-.02, g.y));
            float m = length(g - vec2(.76 * v.z, .75)), h = length(g - vec2(-.62 * v.z, 1.08)); c += (vec3(1., .95, .85) * (exp(-m * m * 1300.) + exp(-h * h * 1300.)) + lantern * .10 * exp(-m * 9.)) * .9;
            vec3 red = v.z > 0. ? vec3(.05, 1., .25) : vec3(1., .10, .05); float n = length(g - vec2(-.50 * v.z, .60)); c += red * exp(-n * n * 1500.) * .9;
        }
        if (up < 0. && abs(q.x - v.x) < size * 1.2) { float below = (foot - q.y) / size; c += lantern * .16 * exp(-below * 1.3) * step(0., below) * smoothstep(.52, .72, noise(vec2(q.x * 260., q.y * 900. - t * 2.))) * smoothstep(1., .3, abs((q.x - v.x) / size + .68 * v.z) * 3.); }
    }
    c += air;
    // the coast, the tower and its lamp
    float x = (q.x - L.x) * V(3).y, crag = .5 * noise(vec2(x * 11., which)) + .28 * noise(vec2(x * 37., which + 2.)) + .16 * noise(vec2(x * 110., 5.)), base = hz - .040;
    float land = base + .075 * smoothstep(-.13, .03, x) * (.35 + .75 * crag) + .045 * smoothstep(.02, .30, x) * crag - .10 * smoothstep(-.08, -.20, x);
    float inland = smoothstep(.0016, -.0010, q.y - land) * smoothstep(-.012, .006, q.y - base - .010 * noise(vec2(q.x * 60. + t * .3, t * .7)) + .004);
    float grain = fbm(q * vec2(70., 95.), 3); vec3 rock = night * (.0055 + .012 * grain * smoothstep(land - .035, land, q.y)) + lamp * .012 * grain * exp(-length(q - L) * 9.);
    rock += lamp * sq(big) * .02 * grain; c = mix(c, rock, inland);
    c += (night * .5 + .25) * .07 * inland * smoothstep(.010, .0, abs(q.y - base - .006 * noise(vec2(q.x * 60. + t * .3, t * .7)))) * noise(vec2(q.x * 190., t));
    {   // the tower
        float foot = base + .055, y = (q.y - foot) / (L.y - foot), wide = mix(.0170, .0105, clamp(y, 0., 1.)), e = 1.3 * px() / s.z, a = q.x - L.x, n = clamp(a / wide, -1., 1.);
        float body = max(abs(a) - wide, max(q.y - L.y + .0125, foot - .012 - q.y)); float band = step(.5, fract(y * 2.5 + .25));
        vec3 stone = mix(night * .5 + .25, vec3(.55, .07, .05), band) * (.015 + .030 * pow(max(0., .5 - .7 * n * V(3).y), 1.5)) ; stone += lamp * .05 * smoothstep(.75, 1., y) * (1. - abs(n));
        float win = box(vec2(a - .002, mod(q.y - foot, .034) - .017), vec2(.0014, .0026), .0006); stone += lantern * .9 * smoothstep(e, -e, win) * step(y, .8) * step(.1, y) * step(.4, hash(floor((q.y - foot) / .034) + which));
        c = mix(c, stone, smoothstep(e, -e, body));
        float rim = box(q - L - vec2(0., -.0115), vec2(.0150, .0013), .0006), posts = max(abs(a) - .0085, abs(q.y - L.y) - .0105), roof = max(abs(a) - .0108 * (1. - (q.y - L.y - .0100) / .0125), max(q.y - L.y - .0225, L.y + .0095 - q.y));
        c = mix(c, night * .012 + lamp * .01, smoothstep(e, -e, min(rim, roof)));
        c += lamp * smoothstep(e, -e, posts) * (.30 + .10 * cos(a * 900.)) * step(.0006, abs(mod(a + .0043, .0043) - .00215) - .0002);
    }
    float d = length(q - L); vec2 r = q - L; float toward = max(s1, 0.); toward = pow(toward, 60.);
    c += lamp * (.9 * exp(-d * d * 26000.) + .040 * exp(-d * 26.));
    float rays = pow(abs(cos(atan(r.y, r.x) * 4. + .4)), 24.) + .6 * pow(abs(cos(atan(r.y, r.x) * 7. + 1.)), 40.);
    c += lamp * toward * (1.8 * exp(-d * 60.) + .34 * exp(-d * 9.) + .06 * exp(-d * 2.6) + rays * .35 * exp(-d * 15.));   // it looks at you
    return c;
}
