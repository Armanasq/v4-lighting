#version 440
// One straight part of a light strip, with its light around it. Lengths are pixels, along x from the part's start.
layout(location = 0) in vec2 qt_TexCoord0;
layout(location = 0) out vec4 fragColor;
layout(std140, binding = 0) uniform buf {
    mat4 qt_Matrix;
    float qt_Opacity;
    float row, rows, first, count, lights;  // the row of `colors`, how many there are, this strip's first light, lights in a row, lights of the strip
    float from, to;    // which lights of the strip are on this part
    float low, high;   // its colors go over into those of these lights, and not across a cable to others
    float len, around; // of the part, and how far its light reaches
    float tape;        // half the width of the strip
    float tapes;       // 1 for the strip itself, 0 for only its light
    vec2 before, after; // where the parts beside it lead to from its start and its end. (0, 0): none
    vec2 size;
};
layout(binding = 1) uniform sampler2D colors;

float hash(vec2 p) { return fract(sin(dot(p, vec2(12.9898, 78.233))) * 43758.5453); }
vec3 one(float n) { return row < 0. ? vec3(0.) : pow(texture(colors, vec2((first + clamp(n, low, max(low, high - 1.)) + .5) / count, (row + .5) / rows)).rgb, vec3(2.2)); }
float side(vec2 p, vec2 to) { return distance(p, to * clamp(dot(p, to) / dot(to, to), 0., 1.)); }

void main() {
    vec2 p = qt_TexCoord0 * size - around;
    float d = distance(p, vec2(clamp(p.x, 0., len), 0.));
    // Beside a corner each pixel belongs to the nearer part, so that no light counts twice, and halfway to both by half: of what is
    // drawn, as the window adds the two up as they are drawn. Half of the light would look brighter there, with an edge around it.
    float share = 1.;
    if (before != vec2(0.)) share *= clamp(side(p, before) - d + .5, 0., 1.);
    if (after != vec2(0.)) share *= clamp(side(p - vec2(len, 0.), after) - d + .5, 0., 1.);
    float at = mix(from, to, clamp(p.x / max(len, .001), 0., 1.)) - .5;
    float n = (at + .5), piece = len / max(to - from, .001);
    vec3 c = vec3(0.);
    if (tapes > 0.) c = mix(one(floor(at)), one(floor(at) + 1.), fract(at));
    else for (int i = -4; i <= 4; i++) {   // farther away the light of more chips meets, as it leaves each to all sides
        float beyond = at + float(i) * .3 * max(d - tape, 0.) / max(piece, .001);
        c += mix(one(floor(beyond)), one(floor(beyond) + 1.), fract(beyond)) / 9.;
    }  // each chip lights its stretch evenly, with a gap to the next to tell them apart
    if (tapes > 0. && lights > 1. && piece > 6.)
        c = one(floor(min(n, high - .001))) * smoothstep(.4, 1.6, min(fract(n), 1. - fract(n)) * piece);
    float on = clamp(tape + .5 - d, 0., 1.) * tapes, beside = max(d - tape, 0.) / around, fade = 1. - smoothstep(.55, 1., beside);
    vec3 light = c * (.34 * exp(-12. * beside) + .05 * exp(-4. * beside)) * fade * (1. - tapes);
    vec3 k = mix(light, vec3(.016) + c * 1.2, on);
    k = k / (1. + max(max(k.r, max(k.g, k.b)) - .75, 0.));
    k = pow(k, vec3(1. / 2.2)) * mix(share, 1., tapes) + (hash(gl_FragCoord.xy) - .5) / 200. * smoothstep(0., .03, max(k.r, max(k.g, k.b)));
    fragColor = vec4(max(k, 0.), on) * qt_Opacity;
}
