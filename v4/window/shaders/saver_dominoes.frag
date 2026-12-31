#version 440
#extension GL_GOOGLE_include_directive : require
#include "saver.glsl"
// core/savers/dominoes.py: V0 time, seconds of this round; V2 where the fall comes in, when, and its pace along and up; V3 when they stand up again, when the last one fell, how much faster, the seed;
// V4 the picture that they make: kind, turned, how fine, off; V5-7 its colors
// The table is seen from steeply above and without perspective, so a row of pieces is a row of pixels: each pixel looks along its ray in the plane of one column
const float DX = 9.4, WIDE = 7.9, DY = 12.6, TALL = 19.5, THICK = 3.;
const float SINE = .866, COT = .577;
float falls(float x, float y) { return V(2).y + abs(x - V(2).x) / V(2).z + max(y, 0.) / V(2).w; }
vec3 art(float x, float y) {
    vec4 k = V(4); float v; x = x - k.w; y = y - .28;
    if (k.x < .5) v = length(vec2(x, y)) * 13. * k.z + k.y;
    else if (k.x < 1.5) v = (x * cos(k.y) + y * sin(k.y)) * 9. * k.z + 1.3 * sin((y * cos(k.y) - x * sin(k.y)) * 7. + k.y);
    else if (k.x < 2.5) v = atan(y, x) * 3. + length(vec2(x, y)) * 5. * k.z + k.y;
    else v = 2.6 * sin(x * 5.5 * k.z + k.y) * cos(y * 6.5 + k.y * 2.) + 2. * x + k.y;
    v = .5 + .5 * cos(v);
    return v < .5 ? mix(V(5).rgb, V(6).rgb, v * 2.) : mix(V(6).rgb, V(7).rgb, v * 2. - 1.);
}
vec3 look(vec2 p) {
    vec4 s = V(1); float now = V(0).y, x = p.x - s.x, col = floor(x / DX), lx = x - (col + .5) * DX, cx = s.x + (col + .5) * DX, gy = (p.y - s.y) / SINE + 2.;
    float best = -1., face = 0., along_ = 0., row = 0., turned = 0.;
    if (abs(lx) < WIDE * .5) for (int k = 0; k < 5; k++) {
        float j = floor((gy + THICK) / DY) - float(k), yj = j * DY, when = falls(cx, yj * SINE), since = now - when, up = now - V(3).x - (V(3).y - when) / V(3).z;
        float f = clamp(since / .26, 0., 1.), a = 1.36 * f * f * (1. + .05 * sin(clamp((since - .26) * 24., 0., PI)) * exp(-max(since - .26, 0.) * 9.));
        a *= 1. - smoothstep(0., .22, up);
        vec2 up_ = vec2(sin(a), cos(a)), out_ = vec2(cos(a), -sin(a)), r = vec2(gy - yj, 0.), d = vec2(-COT, 1.);
        vec2 o = vec2(dot(r, up_), dot(r, out_)), e = vec2(dot(d, up_), dot(d, out_)), one = (vec2(0., -THICK) - o) / e, two = (vec2(TALL, 0.) - o) / e;
        vec2 near = min(one, two), far = max(one, two); float in_ = max(near.x, near.y), out2 = min(far.x, far.y);
        if (in_ < out2 && out2 > 0. && out2 > best) { best = out2; face = far.x < far.y ? 1. : 0.; along_ = (o.x + out2 * e.x) / TALL; row = j; turned = a / 1.36; }
    }
    float mine = now - falls(p.x, p.y - s.y), front = exp(-sq(mine / .20)) + .35 * exp(-max(mine, 0.) * 2.6) * step(0., mine);
    if (now > V(3).x) front *= 0.;
    vec3 warm = art((p.x - s.x) / s.z, (p.y - s.y) / s.z), c = vec3(.0016, .0018, .0024) + warm * front * .05;
    if (best < 0.) return c;
    float yj = row * DY * SINE, since = now - falls(cx, yj); vec3 tint = art((cx - s.x) / s.z, yj / s.z);
    vec2 box_ = vec2(lx, (along_ - .5) * TALL); float edge = -box(box_, vec2(WIDE, TALL) * .5, 1.7); float bevel = smoothstep(0., 1.4, edge), shine_ = .26 + .95 * exp(-max(since, 0.) / .9);
    float some = .9 + .2 * hash(vec2(col, row) + V(3).w);
    if (face < .5) {                    // the side that it shows when it lies, with a line across the middle and a gloss that runs over it as it falls
        float line_ = smoothstep(.2, .7, abs(along_ - .5) * TALL), gloss = exp(-sq((turned - .62) * 5.));
        // the dots of its upper half: 1 to 6 as on dice
        vec2 d = vec2(lx / WIDE, (along_ - .75) * TALL / WIDE) * 3.4; int n = 1 + int(5.99 * hash(vec2(row, col) * 1.7 + V(3).w)); float dot_ = 9.;
        if (n % 2 == 1) dot_ = length(d);
        if (n > 1) dot_ = min(dot_, min(length(d - 1.), length(d + 1.)));
        if (n > 3) dot_ = min(dot_, min(length(d - vec2(-1, 1)), length(d - vec2(1, -1))));
        if (n == 6) dot_ = min(dot_, min(length(d - vec2(1, 0)), length(d + vec2(1, 0))));
        float e = 1.5 * px() / WIDE * 3.4; dot_ = smoothstep(.36 + e, .36 - e, dot_) * smoothstep(1.6, .5, px());
        c = mix(tint, tint * .12, dot_) * shine_ * turned * (.35 + .65 * bevel) * (.55 + .45 * line_) * some;
        c += (tint * .5 + .5) * gloss * .55 * bevel + vec3(.006, .007, .010) * (1. - turned) * along_;
        c *= .12 + .88 * smoothstep(.30, .62, along_);     // the foot of it lies under the one before
    } else c = mix(vec3(.050, .056, .070), tint * shine_ * .9 + .03, turned) * (.6 + .4 * smoothstep(0., .8, WIDE * .5 - abs(lx))) * some;   // its narrow end, which is all that one sees of those that stand
    return c + (tint * .6 + .4) * front * (face > .5 ? .55 : .10) * bevel;
}
vec3 scene(vec2 p) {
    float e = .25 * px(); vec4 s = V(1); vec2 o = (p - s.xy - vec2(0, s.w * .5)) / s.zw;
    vec3 c = .5 * (look(p + vec2(-e, -e)) + look(p + vec2(e, e)));
    return c * (1. - .35 * dot(o, o) * 2.);
}
