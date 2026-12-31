#version 440
#extension GL_GOOGLE_include_directive : require
#include "saver.glsl"
// core/savers/whale.py: V0 time, fish; V2 head x, way, length, there; V3 her path: height, how far up and down, how often, since; V4 stroke, which sea; V5 the sea's light; V6 the fish's; V7-28 fish x, z, heading, how bright
float bend(float u) { return (.004 + .040 * u * u) * sin(V(4).x - 4.6 * u); }
float back(float u) { return .064 * pow(clamp(1. - pow(abs(u - .34) / (u < .34 ? .3405 : .62), 2.3), 0., 1.), .62) + .0115 * smoothstep(1.04, .9, u) * smoothstep(0., .3, u); }
float belly(float u) { return .084 * pow(clamp(1. - sq(abs(u - .30) / (u < .30 ? .3005 : .56)), 0., 1.), .70) + .0125 * smoothstep(1.04, .9, u) * smoothstep(0., .3, u); }
vec3 scene(vec2 p) {
    vec4 s = V(1); vec3 sea = V(5).rgb, silver = V(6).rgb; float t = V(0).x, which = V(4).y;
    vec2 q = (p - s.xy) / s.z;                                       // across -.5 to .5, up from 0
    float up = q.y / .5625;
    vec3 deep = mix(vec3(.0008, .0030, .0075), vec3(.003, .020, .036), pow(clamp(up, 0., 1.), 1.7)), c = deep;
    // light that comes down in shafts, which wander as the waves above them do
    float a = (q.x + .18 * (1. - up)) * 9.;
    float shaft = noise(vec2(a + t * .05, t * .06 + which)) * noise(vec2(a * 2.3 - t * .07, t * .05 + 7.));
    c += vec3(.012, .070, .095) * pow(shaft, 1.6) * pow(clamp(up, 0., 1.), 1.6) * .85;
    float near = 0., wake = 0., her = 0.; vec4 w = V(2);
    if (w.w > .5) {
        float L = w.z, u = w.y * (w.x - p.x) / L; vec4 h = V(3);
        float mid = h.x + h.y * sin(h.z * p.x + h.w), v = (p.y - mid) / L - bend(clamp(u, -.05, 1.1));
        float hi = back(clamp(u, 0., 1.)), lo = belly(clamp(u, 0., 1.));
        float d = max(v > 0. ? v - hi : -v - lo, max(-u, u - .955));            // under 0 in her body, in parts of her length
        near = exp(-max(d, 0.) * L / 15.) * step(-.06, u) * smoothstep(1.02, .9, u); wake = smoothstep(.72, 1.02, u) * exp(-max(u - .95, 0.) * 3.2) * bell(v, .034 + .045 * max(u - .9, 0.));
        if (u > -.03 && u < 1.13 && abs(v) < .34) {
            float e = 1.2 * px() / L, n = clamp(v > 0. ? v / max(hi, 1e-3) : v / max(lo, 1e-3), -1., 1.), round_ = sqrt(max(0., 1. - n * n));
            float in_ = smoothstep(e, -e, d); her = in_;
            // skin: dark above, pale and grooved below, with the scars and the dapple of the waves
            float line_ = -.30 + .55 * smoothstep(.0, .5, u) - .9 * smoothstep(.5, .95, u) + .10 * noise(vec2(u * 26., 3.)), pale = smoothstep(line_ + .10, line_ - .16, n);
            float groove = 1. - .45 * smoothstep(.5, -.35, sin(n * 34. + u * 5.)) * smoothstep(.58, .47, u);
            float skin = .75 + .5 * noise(vec2(u * 60., v * 190.)) * noise(vec2(u * 17., v * 60. + 5.));
            float dapple = pow(noise(vec2(p.x * .021 + t * .32, p.y * .030 - t * .21)) * noise(vec2(p.x * .034 - t * .25, p.y * .022 + 9.)), 1.3) * 4.;
            vec3 body = mix(vec3(.012, .023, .034), vec3(.105, .155, .175) * groove, pale) * skin * (.30 + .70 * round_);
            body *= .45 + .55 * smoothstep(-1., .9, n);
            body += vec3(.030, .105, .125) * dapple * smoothstep(-.1, .9, n) * round_ * (.35 + .65 * up);
            body += sea * pow(1. - round_, 3.) * .20;                            // the water shines at her edge
            vec2 eye = vec2(u - .148, (v + .026) * 1.3); float l = length(eye); body *= smoothstep(.0052, .0062, l) * .8 + .2; body += vec3(.4, .55, .6) * smoothstep(.0014, .0006, length(eye - vec2(.0011, .0016)));
            float mouth = abs(v + .020 + .055 * pow(max(.15 - u, 0.), .9) - .02 * smoothstep(.1, .17, u)); if (u < .165) body *= 1. - .55 * smoothstep(.0022, .0004, mouth);
            // fluke: seen a little from above, so that both halves show
            float beat = cos(V(4).x - 4.6), k = (u - .925) / .105;
            vec2 f = vec2(u - .93, v + (u - .93) * beat * .35); float span = .062 * (.35 + .4 * abs(beat)) + .012;
            float lobe = abs(f.y) - span * smoothstep(-.01, .085, f.x) * (1. - .28 * smoothstep(.07, .10, f.x)), end = f.x - (.085 + .55 * abs(f.y) - 3.5 * f.y * f.y);
            float tail = max(max(lobe, end), -f.x);
            vec3 tailskin = mix(vec3(.018, .032, .045), vec3(.13, .18, .20), smoothstep(.0, .05, abs(f.y)) * .6) * (.6 + .6 * noise(f * 160.));
            c = mix(c, tailskin + sea * exp(-abs(tail) * L / 3.) * .05, smoothstep(e, -e, tail));
            // the small fin on her back
            float b = u - .655; vec2 o = vec2(b, v - back(.655)); float fin = max(o.y - .020 * smoothstep(-.030, .004, b) * smoothstep(.022, .008, b), max(-b - .03, b - .022));
            c = mix(c, vec3(.012, .022, .032), smoothstep(e, -e, fin) * step(-.02, o.y));
            c = mix(c, body, in_);
            // her long arm
            float swing = -.95 + .28 * sin(V(4).x * .5 + 1.); vec2 g = turn(vec2(u - .265, v + .040), -swing); float r = g.x / .29;
            float arm = max(abs(g.y + .05 * r * r) - .025 * pow(clamp(1. - r, 0., 1.), .55) * (.75 + .5 * smoothstep(0., .25, r)) - .0012 * sin(r * 40.) * r, max(-g.x, g.x - .29));
            vec3 white = mix(vec3(.022, .036, .048), vec3(.15, .21, .23), smoothstep(-.010, .012, g.y + .05 * r * r + .006 * sin(r * 21.))) * (.55 + .45 * noise(g * vec2(90., 260.)));
            c = mix(c, white * (.7 + .5 * dapple * .3) + sea * exp(-abs(arm) * L / 2.) * .06, smoothstep(e, -e, arm));
            c = mix(c, deep, .10 + .22 * (1. - up) * (1. - near * .3));             // the water between
        }
    }
    // algae that shine where the water is stirred, and drift past in the dark
    float stirred = near * .9 + wake * .8;
    for (int k = 0; k < 3; k++) {
        float n = float(k), size = 9. - 2. * n; vec2 g = p / size + vec2(t * (.10 + .05 * n) + n * 17., t * .04 * (n - 1.)), cell = floor(g); float r = hash(cell + n * 31. + which);
        if (r > .60) { vec2 o = fract(g) - .5 - (hash2(cell + n) - .5) * .7; float dot_ = smoothstep(.16, .02, length(o)); c += sea * dot_ * (1. - .93 * her) * ((r - .6) * 2.2 * stirred * (.6 + .4 * sin(t * 3. + r * 90.)) * 1.7 + .010 * (r - .6)); }
    }
    c += sea * (near * near * .085 * (1. - .8 * her) + wake * .09) * (.5 + noise(p * .035 + vec2(t * .3, 0)));
    // the fish
    int count = int(V(0).y);
    for (int i = 0; i < count; i++) {
        vec4 f = V(7 + i); vec2 d = p - f.xy; float l2 = dot(d, d); if (l2 > 1600.) continue;
        c += silver * f.w * .10 * exp(-sqrt(l2) / 9.);
        vec2 g = turn(d, -f.z); g.y += .5 * sin(g.x * .55 - t * 9. + float(i));
        float thick = 1.75 * sqrt(max(0., 1. - sq((g.x - .8) / 5.4))), fish = abs(g.y) - thick, tail = max(abs(g.y) - (-g.x - 4.) * .85, max(-g.x - 7.4, g.x + 4.2)); fish = min(g.x > -4.6 && g.x < 6. ? fish : 9., tail);
        c = mix(c, silver * f.w * (.35 + .9 * smoothstep(-1.4, 1.2, g.y)) + vec3(.02, .05, .06), smoothstep(.35, -.35, fish));
        c *= 1. - .8 * smoothstep(.55, .3, length(g - vec2(4.3, .35)));
    }
    return c;
}
