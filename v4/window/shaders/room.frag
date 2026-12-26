VARYING vec3 at;      // mm in the room: x right, y up, z toward the user
VARYING vec3 side;
VARYING vec2 cell;    // in `falling`, the light that arrives, from engine/room_light.py
VARYING vec2 lamp;    // the light of a device that shines here: its number, and how much of it is seen
VARYING vec4 paint;   // linear, and what is drawn on it (see mesh.py)
VARYING vec3 inside;  // mm in the thing itself

float hash(vec2 p) { return fract(sin(dot(p, vec2(12.9898, 78.233))) * 43758.5453); }
float noise(vec2 p)
{
    vec2 i = floor(p), f = fract(p); f = f * f * (3. - 2. * f);
    return mix(mix(hash(i), hash(i + vec2(1., 0.)), f.x), mix(hash(i + vec2(0., 1.)), hash(i + vec2(1., 1.)), f.x), f.y);
}
// Boards of 140 mm, each of another tone, with a thin gap that fades where it would be finer than a pixel.
float boards(vec2 p)
{
    float row = floor(p.y / 140.), x = p.x + hash(vec2(row, 3.)) * 1800., board = floor(x / 1800.);
    float tone = .84 + .26 * hash(vec2(row, board)) + .10 * (noise(vec2(p.x / 260., p.y / 9.)) - .5);
    vec2 edge = vec2(min(fract(x / 1800.), 1. - fract(x / 1800.)) * 1800., min(fract(p.y / 140.), 1. - fract(p.y / 140.)) * 140.), soft = fwidth(p) + 1.;
    vec2 gap = (1. - smoothstep(vec2(1.), vec2(1.) + soft, edge)) * min(vec2(1.), 4. / soft);
    return tone * (1. - .55 * max(gap.x, gap.y));
}

void MAIN()
{
    vec3 base = paint.rgb;
    if (paint.a > .4 && paint.a < .6) base *= boards(at.xz);
    else if (paint.a > .7 && paint.a < .8) {   // cloth: a weave of 7 mm, gone where it would be finer than a pixel
        vec2 weave = vec2(inside.x + .7 * inside.z, inside.y + .7 * inside.z) / 7.;
        base *= 1. + .22 * (noise(weave) - .5) * clamp(1.5 - length(fwidth(weave)), 0., 1.);
    }
    else if (paint.a < .4) base *= .88 + .26 * noise(vec2(inside.x / 340., (inside.z + inside.y) / 11.)) + .06 * noise(vec2(inside.x / 40., (inside.z + inside.y) / 3.));
    vec3 n = normalize(side);
    // The work light is only in the picture: as from the sky and a little from the user's side, so that shapes can be told apart.
    vec3 seen = base * (texture(falling, cell).rgb * gain + work * vec3(.94, .97, 1.) * (.42 + .30 * n.y + .16 * n.z + .10 * n.x));
    vec3 own = lamp.x < -.5 || lamp.y <= 0. ? vec3(0.) : texelFetch(glowing, ivec2(int(lamp.x + .5), 0), 0).rgb * lamp.y;
    seen = lamp.x < -.5 ? paint.rgb : seen + own;
    float most = max(seen.r, max(seen.g, seen.b));   // like film, but one factor for all three, so that a hue stays what it is
    seen *= most < .55 ? 1. : (.55 + .45 * (1. - exp(-(most - .55) / .45))) / most;
    seen = pow(max(seen, 0.), vec3(1. / 2.2)) + (hash(FRAGCOORD.xy) - .5) / 200.;
    float edge = strength < 1. ? clamp(length(fwidth(n)) * 2.5, 0., 1.) : 0.;   // like glass, whose edges are seen
    FRAGCOLOR = vec4(mix(seen, vec3(.42, .48, .58), edge * .7), max(max(strength, edge * .5), clamp(2.5 * max(own.r, max(own.g, own.b)), 0., 1.)));   // and its light
}
