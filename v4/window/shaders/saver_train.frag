#version 440
#extension GL_GOOGLE_include_directive : require
#include "saver.glsl"
// core/savers/train.py: V0 time, carriages; V2 front of the train, track, length of a carriage, doors open; V3 hour, share of windows lit, how high the sun is, which round; V4 moon x, z, phase, there;
// V5 which city, those who waited are gone; V6 light of the windows; V7 the night's; V8 the last lamp
#define TRACK (V(2).y)
#define HIGH .075     // how far the city is moved up, so that it is seen above the train
float W() { return V(1).z; }
vec3 sky(vec2 q) {      // q in widths of the picture: 0 to .5625 up
    float high = V(3).z, up = q.y / .5625; vec3 night = V(7).rgb;
    float day = smoothstep(.02, .5, high), dusk = exp(-sq((high - .02) / .20));
    vec3 c = night * mix(.030, .006, smoothstep(.2, 1., up)) * (1. - day);
    c += vec3(.045, .085, .135) * day * (1.25 - .7 * up);                         // a day under thin clouds, never as bright as a real one
    c += (vec3(.55, .16, .035) * exp(-pow(max(up - .30, 0.) * 4.6, 1.3)) + vec3(.10, .035, .10) * exp(-up * 1.6)) * dusk * .30;
    float cloud = smoothstep(.45, .95, fbm(vec2(q.x * 3. + V(0).x * .004, q.y * 13. + V(5).x), 3));
    c *= 1. - .35 * cloud * (1. - dusk); c += vec3(.10, .035, .03) * cloud * dusk * .5;
    return c;
}
vec3 building(vec2 q, vec2 cell, float n, vec3 behind, float roof, float mid, float half_) {
    float lit = V(3).y, which = V(5).x; vec3 warm = V(6).rgb;
    vec3 wall = behind * (.42 - .10 * n) + V(7).rgb * .0016;
    vec2 size = vec2(.0058, .0088) * (1. + .55 * n), g = vec2(q.x - mid + half_, roof - q.y - .006) / size, w = floor(g), f = fract(g) - .5;
    if (g.y > 0. && g.x > 0. && q.x < mid + half_ - size.x * .3) {
        float r = hash(w + cell * 17. + which), turns = floor(V(0).x / 47. + hash(w.yx + cell) * 9.);
        float on = step(hash(vec2(r * 91., turns)), lit * (.6 + .8 * hash(cell + 5.)));
        float pane = smoothstep(.34, .26, abs(f.x)) * smoothstep(.34, .26, abs(f.y));
        vec3 light = mix(warm, vec3(.75, .85, 1.), step(.86, r)) * (.28 + .6 * fract(r * 7.7));
        wall += pane * (light * on * (.42 + .22 * n) + behind * .05);
    }
    return wall;
}
vec3 city(vec2 q, int least) {
    vec3 s = sky(q), c = s; float t = V(0).x, high = V(3).z, night = 1. - smoothstep(-.1, .2, high);
    if (least == 0) {
        vec2 g = floor(q * 170.); float star = hash(g + V(5).x);
        if (star > .978 && q.y > .2) c += vec3(.8, .88, 1.) * (star - .978) * 9. * night * (.7 + .3 * sin(t * (1. + star) + star * 900.)) * smoothstep(.2, .02, length(fract(q * 170.) - .5));
        vec4 m = V(4);
        if (m.w > .5) {
            vec2 d = (q * W() + vec2(V(1).x, V(1).y + HIGH * W()) - m.xy) / (W() * .021); float l = length(d);
            if (l < 1.02) {
                float phase = m.z * 2. * PI, z = sqrt(max(0., 1. - l * l)), sun = dot(vec3(d, z), vec3(sin(phase), 0., -cos(phase)));      // new at 0, the right side first
                float seas = .72 + .28 * smoothstep(.3, .6, fbm(d * 1.7 + 3., 3));
                c = mix(c, vec3(.95, .90, .80) * (seas * smoothstep(-.03, .14, sun) * .85 + .010) * (.35 + .65 * night) + s * .5, smoothstep(1.02, .97, l));
            }
            c += vec3(.8, .85, 1.) * .05 * (1. - cos(m.z * 2. * PI)) * exp(-l * .28) * night;
        }
    }
    c += V(6).rgb * V(3).y * .055 * exp(-max(q.y - .20, 0.) * 9.);                     // the city's own glow
    for (int k = least; k < 3; k++) {
        float n = float(k), wide = .052 + .018 * n, x = q.x / wide + n * 4.7 + V(5).x; float id = floor(x), r = hash(vec2(id, n)), r2 = hash(vec2(id, n + 9.));
        float tall = .205 - .030 * n + (.155 - .035 * n) * r * r + (r2 > .9 ? .05 : 0.) , half_ = wide * (.38 + .14 * r2), mid = (id + .5 - n * 4.7 - V(5).x) * wide;
        float roof = tall - (r2 < .3 ? .010 * step(half_ * .45, abs(q.x - mid)) : 0.) + (r2 > .62 && r2 < .75 ? max(0., .024 - abs(q.x - mid) * 1.3) : 0.);
        c = mix(c, s * (.62 - .14 * n) + V(7).rgb * .002, smoothstep(.0012, -.0004, q.y - (.150 - .012 * n + .012 * noise(vec2(q.x * 40., n)))));     // low roofs between them
        if (q.y < roof && abs(q.x - mid) < half_) c = building(q, vec2(id, n), n, s + V(6).rgb * V(3).y * .012, min(tall, roof), mid, half_);
        if (r2 > .88) c += V(8).rgb * .8 * smoothstep(.0016, .0006, length(q - vec2(mid, tall + .012))) * (.55 + .45 * sin(t * 1.4 + id)) * night;                // the red lamp on a mast
    }
    return c;
}
vec3 lamps_(float a, float n, float car, float z, vec3 warm) {     // what is behind the glass: a warm ceiling, a rack, seats, and those who travel
    float r = hash(vec2(n, car + V(3).w * 3.)), who = hash(vec2(n + 5., car + V(3).w * 3.));
    vec3 c = warm * (.42 + .75 * smoothstep(8.6, 13.2, z)); c += (warm + .3) * 1.3 * smoothstep(.22, .08, abs(z - 13.0)) * step(abs(a), 2.4);
    c *= 1. - .55 * smoothstep(.14, .05, abs(z - 12.35));
    float seat = box(vec2(a - 1.9, z - 9.6), vec2(.55, 1.5), .4); c = mix(c, warm * .10 + vec3(.05, .01, .01), smoothstep(.12, -.12, seat));
    if (r > .35) {
        float x = a - who * 1.6 + 1.3, nod = .10 * sin(V(0).x * .5 + r * 40.);
        float body = min(length((vec2(x - nod, z - 10.75)) * vec2(1.1, 1.)) - .52, box(vec2(x, z - 8.9), vec2(.95, 1.35), .7));
        vec3 coat = mix(vec3(.05, .07, .12), vec3(.14, .05, .04), step(.5, who)) * (.5 + warm);
        c = mix(c, coat * (.35 + .6 * smoothstep(8., 11., z)), smoothstep(.10, -.10, body));
        c += vec3(.35, .55, 1.) * .5 * step(.8, who) * smoothstep(.45, .0, box(vec2(x + .95, z - 9.6), vec2(.18, .28), .05)) * smoothstep(-.1, .1, body);   // one of them reads
    }
    return c;
}
vec4 train(float along_, float z, float cars, vec3 warm, vec3 s, float e) {     // along_ from its front, and up, as if a carriage were 47 long: its color, and how much it covers
    float L = 47., car = floor(along_ / L), a = along_ - car * L; if (along_ < 0. || car >= cars) return vec4(0);
    float nose = car < .5 ? max(0., 9. - a) : 0., body = box(vec2(a - L * .5, z - 9.2), vec2(L * .5 - .7, 7.0), 2.2);
    if (car < .5) body = max(body, (z - 16.2) + nose * nose * .085);
    // painted steel, that takes the light of the sky from above and of the river from below
    vec3 dark = mix(V(7).rgb * .10 + .012, vec3(.03), .3), paint = mix(dark, vec3(.30, .27, .20) * .30, smoothstep(8.0, 8.0 + e, z) * smoothstep(14.4 + e, 14.4, z));
    paint *= .55 + .6 * smoothstep(3., 15., z); paint += (s * .8 + V(7).rgb * .030) * exp(-sq((z - 15.2) / .9)) + V(7).rgb * .012 * exp(-sq((z - 6.6) / 1.4));
    paint += vec3(.55, .38, .16) * .30 * smoothstep(.16 + e, .16, abs(z - 7.7)) * (.6 + .4 * noise(vec2(along_ * .12, 3.)));                                                            // a line of brass
    paint *= 1. - .35 * smoothstep(.06 + e, .0, abs(mod(a, 5.9) - 2.95)) * step(z, 7.2);
    vec2 sum = vec2(0);
    for (int k = 0; k < 4; k++) {          // the four windows that light the desk too: core/savers/train.py PANES
        float at = (k == 0 ? .16 : k == 1 ? .39 : k == 2 ? .61 : .84) * L, wx = a - at, off = step(hash(vec2(float(k) + car * 7., V(3).w + 3.)), .10);
        if (car < .5 && k < 2) continue;
        float pane = box(vec2(wx, z - 11.), vec2(3.0, 2.55), .7), frame = box(vec2(wx, z - 11.), vec2(3.35, 2.9), .9);
        paint = mix(paint, vec3(.012), smoothstep(e, -e, frame));
        vec3 inside = lamps_(wx > 0. ? wx - 1.5 : wx + 1.5, float(k) * 2. + step(0., wx), car, z, warm) * (1. - .94 * off);
        inside *= 1. - .9 * smoothstep(.14 + e, .14, abs(wx));
        inside += s * .10 * smoothstep(1.2, 0., abs(wx + z - 12.));                     // the evening in the glass
        paint = mix(paint, inside, smoothstep(e, -e, pane));
    }
    if (car > .5) for (int k = 0; k < 2; k++) {     // the doors, that open in the station
        float wx = a - (k == 0 ? 3.0 : L - 3.0), go = V(2).w * 1.35, door = box(vec2(wx, z - 8.6), vec2(1.7, 5.2), .3);
        vec3 leaf = paint * .7; leaf = mix(leaf, warm * .65, smoothstep(e, -e, box(vec2(abs(wx) - .85 - go, z - 11.), vec2(.5, 1.7), .3)));
        leaf = mix(leaf, z > 7.6 ? lamps_(wx + (k == 0 ? -.8 : .8), 11. + float(k), car, z, warm) : warm * .35, step(abs(wx), go) * step(.02, go));
        paint = mix(paint, leaf, smoothstep(e, -e, door)); paint *= 1. - .6 * smoothstep(.1 + e, .1, abs(door)) * step(z, 14.);
    } else {
        float glass = max(box(vec2(a - 7.2, z - 11.8), vec2(3.4, 2.2), .6), (z - 15.6) + nose * nose * .085);
        paint = mix(paint, vec3(.010, .012, .018) + s * .35 * smoothstep(9.5, 14., z) + warm * .012 * smoothstep(13., 9., z), smoothstep(e, -e, glass));
        paint = mix(paint, warm * .05 + .008, smoothstep(e, -e, max(length((vec2(a - 8.3, z - 11.1)) * vec2(1.3, 1.)) - .75, glass)));      // the driver
        paint += V(8).rgb * .25 * smoothstep(.45 + e, .45, abs(z - 6.2)) * smoothstep(5., 9., a);
    }
    float cover_ = smoothstep(e, -e, body);
    // wheels, that turn, and what hangs between them
    float w = abs(abs(a - L * .5) - 14.) - 3.2; vec2 hub = vec2(w, z - 1.6); float wheel = length(hub) - 1.75, frame = box(vec2(abs(a - L * .5) - 14., z - 2.6), vec2(5.6, .75), .3), box_ = box(vec2(a - L * .5, z - 2.7), vec2(6.5, 1.0), .3);
    vec3 iron = vec3(.010) + (warm * .035 + s * .12) * (smoothstep(.35, .0, abs(wheel + .25)) + .3 * smoothstep(.6, .4, length(hub)));
    vec4 c = vec4(iron, smoothstep(e, -e, min(wheel, min(frame, box_))));
    c = mix(c, vec4(paint, 1.), cover_);
    if (car > .5) c = mix(c, vec4(vec3(.012), 1.), smoothstep(e, -e, box(vec2(a, z - 8.6), vec2(.9, 5.), .2)));
    float pant = min(line(vec2(a, z), vec2(15., 16.), vec2(20., 18.6)), line(vec2(a, z), vec2(20., 18.6), vec2(16., 21.3))) - .13;
    if (car < .5 || car == 3.) c = mix(c, vec4(vec3(.02) + s * .2, 1.), smoothstep(e, -e, pant) * step(16., z));
    return c;
}
vec3 rail(vec2 p, vec3 c) {     // the viaduct, the station and the train, in mm
    float z = p.y - TRACK, x = p.x - V(1).x, t = V(0).x, night = 1. - smoothstep(-.1, .25, V(3).z); vec3 warm = V(6).rgb, s = sky(vec2(0., .35)), white = vec3(1., .93, .8);
    vec4 tr = V(2); float K = tr.z / 47., cars = V(0).y, along_ = p.x - tr.x, whole = cars * tr.z, e = .7 * px() / K;
    float near = smoothstep(-60., 30., along_) * smoothstep(whole + 60., whole - 30., along_);
    float beam = along_ < 6. ? 1. : 0., ahead = max(-along_, 0.);                                               // what its headlight finds
    float row = fract(along_ / tr.z), pools = near * (.35 + .65 * (bell(row - .16, .055) + bell(row - .39, .055) + bell(row - .61, .055) + bell(row - .84, .055)));     // and its windows
    vec3 stone = s * .30 + vec3(.010, .009, .010);
    // the station, behind the train
    float hall = 236.;
    if (abs(x) < hall + 90. && z > 0.) {
        float lamps = night * .8 + .2, roof = 92. + 24. * cos(clamp(x / hall, -1., 1.) * PI * .5), bay = 78., a = x - bay * floor(x / bay + .5);
        c *= 1. - .55 * smoothstep(roof + .5, roof - .5, z) * smoothstep(hall + 1., hall - 1., abs(x));      // its glass at the back
        float bars = min(abs(mod(x + 6.5, 13.) - 6.5), abs(mod(z - 4., 21.) - 10.5)); c = mix(c, stone * .7, .6 * smoothstep(.45, .1, bars) * step(z, roof) * step(abs(x), hall) * step(60., z));
        c += warm * lamps * .075 * exp(-sq((z - 66.) / 34.)) * smoothstep(hall + 80., hall - 80., abs(x));
        c = mix(c, stone * (.8 + 1.2 * exp(-sq(a / 1.6))) + warm * lamps * .02, smoothstep(.5, -.3, abs(a) - 2.) * step(z, roof) * step(abs(x), hall + 3.));       // columns
        float bow = abs(z - 76. - 9. * cos(a / bay * 2. * PI)) - 1.; c = mix(c, stone * .9 + warm * lamps * .015, smoothstep(.5, -.3, bow) * step(z, roof) * step(abs(x), hall));
        c = mix(c, stone * 1.1 + warm * lamps * .03, smoothstep(.5, -.5, abs(z - roof) - 3.) * smoothstep(hall + 6., hall + 4., abs(x)));
        vec2 l = vec2(abs(a) - 22., z - 70.); if (abs(x) < hall + 40.) c += smoothstep(hall + 40., hall - 4., abs(x)) * warm * lamps * (smoothstep(3.0, 1.8, length(l)) * 1.3 + .22 * exp(-length(l) / 11.) + .035 * exp(-length(l) / 34.));
        vec2 k = vec2(x, z - roof + 2.); float r = length(k) / 1.9;                                          // the clock
        k /= 1.9;
        if (r < 10.) {
            float hour = V(3).x, h = hour / 12. * 2. * PI, m = fract(hour) * 2. * PI;
            vec3 face = vec3(.95, .90, .76) * (.12 + .46 * lamps); float at = atan(k.x, k.y);
            float mark = smoothstep(.09, .05, abs(mod(at + PI / 12., PI / 6.) - PI / 12.) * r / 8.) * step(6.6, r) * step(r, 7.8);
            float hands = min(line(k, vec2(0), 4.4 * vec2(sin(h), cos(h))) - .62, line(k, vec2(0), 6.6 * vec2(sin(m), cos(m))) - .40);
            face = mix(face, vec3(.01), max(mark, smoothstep(.2, -.2, hands)));
            c = mix(c, r < 8.6 ? face : stone * 1.6 + .02, smoothstep(10., 9.6, r));
        }
    }
    // the bridge: a wall of stone with arches, a ledge and a rail before the train
    if (z < 0.) {
        float bay = 168., a = x - bay * floor(x / bay + .5), pier = 62.;
        float open_ = max(abs(a) - pier, z + 24. - sqrt(max(0., pier * pier - a * a)) * .42 + pier * .42 - 14.);
        vec2 b = vec2(x / 13., z / 5.6); b.x += .5 * mod(floor(b.y), 2.); vec2 f = fract(b); float brick = .62 + .55 * hash(floor(b)) + .15 * noise(p * .9); brick *= .55 + .45 * smoothstep(.0, .10, min(f.y, f.x * 2.3)) ;
        vec3 w = stone * brick * (1.5 + .8 * smoothstep(-40., -2., z)); w += warm * pools * .11 * exp(z / 26.) * brick; w += white * beam * (.30 * exp(-ahead / 130.) + .10 * exp(-ahead / 420.)) * smoothstep(0., 24., ahead) * exp(z / 22.) * brick;
        w += V(7).rgb * .010 * brick; c = mix(c, w * (.70 + .30 * smoothstep(0., 7., open_)), smoothstep(-.5, .5, open_));
        float ledge = smoothstep(-6.5, -6., z); vec3 top = stone * 2.2 * (.8 + .3 * noise(vec2(x * .3, z))) + warm * pools * .22 + white * beam * .55 * exp(-ahead / 150.) * smoothstep(0., 14., ahead); c = mix(c, top, ledge); c *= 1. - .5 * bell(z + 7.2, .8);
    }
    // people who wait, and are gone when the doors have closed
    if (abs(x) < 226. && z > 0. && z < 40. && V(5).y < .5) {
        float g = floor(x / 24.), r = hash(vec2(g, V(3).w + V(5).x));
        if (r > .50) { float a = x - (g + .5) * 24. - (r - .75) * 24., tall = 25. + 7. * fract(r * 37.); a += .5 * sin(t * .7 + r * 50.);
            float body = min(length(vec2(a, z - tall)) - 2.7, box(vec2(a, z - tall * .45), vec2(4.2 - 1.1 * z / tall, tall * .43), 2.4)); vec3 coat = vec3(.010, .011, .016) + stone * .4 + warm * .05 * night * smoothstep(1.2, -1.6, -a) * smoothstep(5., 25., z);
            coat += white * beam * .20 * exp(-ahead / 160.) * smoothstep(-2.5, 3., a); c = mix(c, coat, smoothstep(.5, -.4, body) * (1. - V(2).w)); }
    }
    // the beam in the night air, then the train
    if (along_ < 340.) {
        float up = z - 6.2 * K, wide = 3. + ahead * .13, out_ = smoothstep(340., 0., along_) , air = .5 + .7 * fbm(vec2(x * .012 - t * .05, z * .03 + t * .03), 2);
        c += white * air * (.42 * exp(-ahead / 90.) + .10 * exp(-ahead / 330.)) * exp(-.5 * sq((up + ahead * .02) / wide)) * smoothstep(12., -4., along_);
        c += white * (.9 * exp(-length(vec2(along_ - 5., up)) / 6.) + out_ * .16 * exp(-length(vec2(along_ - 5., up)) / 34.));
    }
    if (along_ > -4. && along_ < whole + 4. && z > -6. && z < 24. * K) {
        vec4 tr_ = train(along_ / K, z / K, cars, warm, s, e); c = mix(c, tr_.rgb, tr_.a);
        c += white * 2.4 * smoothstep(1.25 + e, 1.05, length(vec2(along_ / K - 1.9, z / K - 6.2)));
        if (along_ > whole - 5. * K) c += V(8).rgb * (1.8 * smoothstep(.75 + e, .6, length(vec2((along_ - whole) / K + 1.6, z / K - 6.))) + .3 * exp(-length(vec2((along_ - whole) / K + 1.6, z / K - 6.)) / 1.6));
    }
    c += warm * near * .050 * exp(-abs(z - 11. * K) / (13. * K));
    // rail posts before it, and the wire above
    if (z > 0. && z < 9.) c = mix(c, stone * 1.2 + warm * pools * .05, smoothstep(.45, .15, min(abs(z - 7.8), abs(mod(x, 19.) - 9.5))) * .9);
    c = mix(c, stone * .8, .6 * smoothstep(.5, .15, abs(z - 21.4 * K - 1.6 * cos(x / 236. * 2. * PI))) * step(hall, abs(x)));
    return c;
}
vec3 scene(vec2 p) {
    vec4 s = V(1); float shore = .098; vec2 q = (p - s.xy) / s.z, high = vec2(0., HIGH);
    if (q.y > shore) return rail(p, city(max(q - high, vec2(-9., 0.)), 0));
    // the river below, which gives it all back, broken by its waves
    float deep = (shore - q.y) / shore, t = V(0).x; vec2 m = vec2(q.x, 2. * shore - q.y);
    float wave = (noise(vec2(q.x * 30. + t * .25, deep * 36. + t * .9)) - .5) + .5 * (noise(vec2(q.x * 85. - t * .4, deep * 90. - t * 1.3)) - .5);
    m += vec2(wave * .010 * (.4 + deep), wave * .040 * deep); m.y = shore + (m.y - shore) * 2.2;      // seen flat, it holds more of the height than its own
    vec3 c = rail(m * s.z + s.xy, city(max(m - high, vec2(-9., 0.)), 1));
    c = c * (.66 - .30 * deep) * vec3(.80, .92, 1.) + V(7).rgb * .002 + sky(vec2(q.x, .5)) * .10 * max(0., wave);
    // a quay at its edge
    return mix(c, sky(vec2(0., .4)) * .2 + vec3(.004), smoothstep(.0035, .0, shore - q.y) * .8);
}
