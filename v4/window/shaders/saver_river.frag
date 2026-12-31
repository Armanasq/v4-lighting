#version 440
#extension GL_GOOGLE_include_directive : require
#include "saver.glsl"
// core/savers/river.py: V0 time; V2 middle and half width of the fall, first speed, how it speeds up; V3 rainbow, which river, two rhythms of the surge; V4; V5 the water's light, V6 the moon's, V7 the rocks'
float rise(float h) { return (sqrt(V(2).z * V(2).z + 2. * V(2).w * max(h, 0.)) - V(2).z) / V(2).w; }       // seconds from the lower edge up to h
float surge(float before) { return .55 + .45 * max(0., sin(V(3).w - before * V(3).z) + .35 * sin(V(4).x - before * 2. * PI / 7.3 + V(4).y)) / 1.35; }
float ridge(vec2 p) { float a = .5, s = 0.; for (int i = 0; i < 4; i++) { float n = 1. - abs(2. * noise(p) - 1.); s += a * n * n; p = mat2(1.6, 1.2, -1.2, 1.6) * p + 11.; a *= .5; } return s; }
vec3 scene(vec2 p) {
    vec4 s = V(1); vec3 water = V(5).rgb, moon = V(6).rgb, stone = V(7).rgb; float t = V(0).x, which = V(3).y;
    float h = p.y - s.y, up = h / s.w, x = p.x - V(2).x, half_ = V(2).y, secs = rise(h);
    vec2 q = (p - s.xy) / s.z;
    // it narrows as it speeds up, then frays
    float narrow = half_ * mix(1.35, .72, smoothstep(0., .55, up)) * (1. + .55 * smoothstep(.70, 1.05, up)), edge = narrow * (1. + .16 * (noise(vec2(p.y * .035, which)) - .5) + .10 * (noise(vec2(p.y * .13, which + 5.)) - .5) * (1. - up));
    float now = t - secs, much = surge(secs);
    // night, and rocks on both sides that the moon and the water light
    vec3 c = moon * mix(.004, .014, up);
    float valley = .10 + .20 * up * up + .05 * noise(vec2(q.y * 9., which)) + .025 * noise(vec2(q.y * 31., 2.)), wall = abs(q.x - V(2).x / s.z + s.x / s.z) - valley;
    {
        vec2 r = p * vec2(.010, .0135) + which; float a = ridge(r), dx = ridge(r + vec2(.05, 0)) - a, dy = ridge(r + vec2(0, .05)) - a;
        vec3 n = normalize(vec3(-dx * 4.5, -dy * 4.5, .55)); vec3 from = normalize(vec3(-x, 0., 95.));
        float wet = exp(-max(abs(x) - narrow, 0.) / 55.), near = exp(-max(abs(x) - narrow, 0.) / 120.);
        float moss = smoothstep(.45, .75, noise(p * .045 + 9.)) * smoothstep(-.2, .5, -dy * 6.);
        vec3 skin = stone * (.30 + .80 * a) + vec3(.02, .07, .02) * moss;
        vec3 rock = skin * (moon * max(dot(n, normalize(vec3(-.5, .75, .45))), 0.) * .085 + water * max(dot(n, from), 0.) * near * .22 * much);
        rock += (moon * pow(max(dot(reflect(-normalize(vec3(-.5, .75, .45)), n), vec3(0, 0, 1)), 0.), 18.) * .20 + water * pow(max(dot(reflect(-from, n), vec3(0, 0, 1)), 0.), 12.) * .16 * much) * wet;
        c = mix(c, rock, smoothstep(-.005, .012, wall + .15));
        c *= mix(1., .45 + .55 * a, .8);
    }
    // the fall: threads of water, each drawn long as it speeds up. What is at a height left the edge `secs` ago, so its pattern goes with it
    float in_ = smoothstep(edge + 5., edge - 9., abs(x));
    if (in_ > 0. || abs(x) < edge * 2.) {
        float f = x / narrow, a = 0., thin = 0.;
        for (int k = 0; k < 3; k++) {
            float n = float(k), fine = 7. + 9. * n; vec2 g = vec2(f * fine + .35 * sin(secs * (2. + n) + f * 3. + n * 4.), now * (2.6 + 1.1 * n));
            float v = noise(g + n * 13. + which); a += v * (.52 - .12 * n); thin += pow(noise(vec2(g.x * 2.7, g.y * .55 + n * 5.)), 3.) * (.6 - .1 * n);
        }
        float body = in_ * (.35 + .75 * smoothstep(.30, .75, a)) * (.55 + .45 * much);
        float light = .10 + .55 * pow(a, 2.2) + 1.15 * thin * thin;
        float side = .55 + .45 * sqrt(max(0., 1. - f * f * .8)); float clump = smoothstep(.45, .85, noise(vec2(f * 2.2 + 3., now * 1.35)));
        vec3 w = water * light * (.42 + .55 * clump) * side * much + moon * (thin * thin * .75 + .10 * smoothstep(.55, .9, a)) * (.35 + .65 * clump);
        w += water * .10 * exp(-h / 34.) ;
        c = mix(c, w, clamp(body * (1. - .45 * smoothstep(.72, 1.05, up)), 0., 1.));
        // drops that leave it
        for (int k = 0; k < 2; k++) {
            float n = float(k); vec2 g = vec2(x / (6. + 3. * n), now * (9. - 2. * n)), cell = floor(g); float r = hash(cell + n * 41.), lost = smoothstep(narrow * .5, narrow, abs(x)) * exp(-max(abs(x) - narrow, 0.) / 26.);
            if (r > .93 - .10 * smoothstep(.5, 1., up)) { vec2 o = fract(g) - .5; o.x -= (hash(cell.yx) - .5) * .6; c += (water * .5 + moon * .5) * lost * much * smoothstep(.30, .05, length(o * vec2(1.4, .8))) * (.5 + fract(r * 91.)); }
        }
    }
    // the basin at its foot, from which it is drawn up
    float ripple = noise(vec2(abs(x) * .06 + t * .5, h * .55 + t * .3)) * noise(vec2(x * .11, h * .9 - t * .8)), basin = smoothstep(17., 12., h + 2.5 * noise(vec2(x * .03, which)));
    vec3 pool = water * (.030 + .55 * ripple * ripple * exp(-abs(x) / (half_ * 2.1)) * much) + moon * ripple * ripple * .16;
    c = mix(c, pool, basin);
    // mist: thick where it goes over the top, thin at the foot
    float drift = fbm(vec2(abs(x + 9. * sin(p.y * .021)) * .0085 - t * .030, p.y * .013 - t * .055) + which, 3), high = smoothstep(.52, 1.06, up) * exp(-sq(x / (half_ * (1.6 + 2.2 * up))));
    c = mix(c, (water * .34 * much + moon * .20) * (.4 + .9 * drift), clamp(high * smoothstep(.22, .75, drift) * 1.05, 0., .92));
    c += (water * .10 * much + moon * .02) * exp(-h / 26.) * exp(-abs(x) / (half_ * 1.7)) * drift * 1.6;
    // the rainbow in it: 42 degrees round the point away from the moon, red outside, and a second one, weaker and the other way round
    if (V(3).x > .004) {
        vec2 o = vec2(p.x - s.x, h + s.w * .30); float r = length(o) / (s.w * 1.14), band = (r - .895) / .075, two = (1.205 - r) / .12, mist = smoothstep(.10, .75, drift);
        vec3 hue = vec3(bell(band - .92, .27) + .22 * bell(band + .05, .16), .82 * bell(band - .56, .25), bell(band - .14, .22));      // they overlap, so there is yellow and cyan too
        vec3 hue2 = vec3(bell(two - .92, .27) + .22 * bell(two + .05, .16), .82 * bell(two - .56, .25), bell(two - .14, .22));
        c += (hue * .105 + hue2 * .022 + moon * .010 * smoothstep(.93, .80, r)) * V(3).x * mist * smoothstep(-.02, .25, up);
    }
    return c;
}
