#version 440
// One straight part of a light strip, with its light around it. Lengths are pixels, along x from the part's start.
layout(location = 0) in vec2 qt_TexCoord0;
layout(location = 0) out vec4 fragColor;
layout(std140, binding = 0) uniform buf {
    mat4 qt_Matrix;
    float qt_Opacity;
    float rows, first, count, lights;  // of `colors`: how many rows, this strip's first light, lights in a row, lights of the strip
    float from, to;    // which stretch of the strip this part is, 0 to 1
    float len, around; // of the part, and how far its light reaches
    float tape;        // half the width of the strip
    float tapes;       // 1 for the strip itself, 0 for only its light
    float before, after; // length of the parts beside it, negative where they lead up
    vec2 size;
};
layout(binding = 1) uniform sampler2D colors;

float hash(vec2 p) { return fract(sin(dot(p, vec2(12.9898, 78.233))) * 43758.5453); }
vec3 one(float n) { return pow(texture(colors, vec2((first + clamp(n, 0., lights - 1.) + .5) / count, .5 / rows)).rgb, vec3(2.2)); }
float side(vec2 p, float length_) { return distance(p, vec2(0., clamp(p.y, min(length_, 0.), max(length_, 0.)))); }

void main() {
    vec2 p = qt_TexCoord0 * size - around;
    float d = distance(p, vec2(clamp(p.x, 0., len), 0.));
    // Beside a corner each pixel belongs to the nearer part, so that no light counts twice, and halfway to both by half.
    float share = 1.;
    if (before != 0.) share *= clamp(side(p, before) - d + .5, 0., 1.);
    if (after != 0.) share *= clamp(side(p - vec2(len, 0.), after) - d + .5, 0., 1.);
    float at = mix(from, to, clamp(p.x / max(len, .001), 0., 1.)) * lights - .5;
    vec3 c = mix(one(floor(at)), one(floor(at) + 1.), fract(at));
    float n = (at + .5), piece = len / max((to - from) * lights, .001);  // each chip lights its stretch evenly, with a gap to the next to tell them apart
    if (tapes > 0. && lights > 1. && piece > 6.)
        c = one(floor(min(n, lights - .001))) * smoothstep(.4, 1.6, min(fract(n), 1. - fract(n)) * piece);
    float on = clamp(tape + .5 - d, 0., 1.) * tapes, beside = max(d - tape, 0.) / around, fade = 1. - smoothstep(.55, 1., beside);
    vec3 light = c * (.34 * exp(-12. * beside) + .05 * exp(-4. * beside)) * fade * share * (1. - tapes);
    vec3 k = mix(light, vec3(.016) + c * 1.2, on);
    k = k / (1. + max(max(k.r, max(k.g, k.b)) - .75, 0.));
    k = pow(k, vec3(1. / 2.2)) + (hash(gl_FragCoord.xy) - .5) / 200. * smoothstep(0., .03, max(k.r, max(k.g, k.b)));
    fragColor = vec4(max(k, 0.), on) * qt_Opacity;
}
