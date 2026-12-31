// What all screen savers share. A saver_<name>.frag includes it and has a function  vec3 scene(vec2 p)  that gives the light at p, in mm on the picture's plane: x right from the middle of
// the desk, y up from its top. V(i) are the numbers of World.picture(), and V(1) says where the main picture is: middle, lower edge, width and height.
#extension GL_GOOGLE_include_directive : require
layout(location = 0) in vec2 qt_TexCoord0;
layout(location = 0) out vec4 fragColor;
layout(std140, binding = 0) uniform buf {
    mat4 qt_Matrix;
    float qt_Opacity;
    float dim;       // 0 dark to 1
    vec2 shift;      // mm that all of it is moved against burn-in
    vec4 rect;       // this picture: left, lower edge, width, height in mm
    vec2 size;       // and in pixels
    vec4 ring;       // a wave of light that answers a touch: where it began, how far it has come, how strong
    mat4 m0; mat4 m1; mat4 m2; mat4 m3; mat4 m4; mat4 m5; mat4 m6; mat4 m7;
    mat4 m8; mat4 m9; mat4 m10; mat4 m11; mat4 m12; mat4 m13; mat4 m14; mat4 m15;
};
#define PI 3.14159265
#define BLOCK(n, m) if (i < 4 * n + 4) return m[i & 3];
vec4 V(int i) {
    BLOCK(0, m0) BLOCK(1, m1) BLOCK(2, m2) BLOCK(3, m3) BLOCK(4, m4) BLOCK(5, m5) BLOCK(6, m6) BLOCK(7, m7)
    BLOCK(8, m8) BLOCK(9, m9) BLOCK(10, m10) BLOCK(11, m11) BLOCK(12, m12) BLOCK(13, m13) BLOCK(14, m14)
    return m15[i & 3];
}
float px() { return rect.z / size.x; }   // mm of a pixel
float sq(float x) { return x * x; }       // pow() of what is under 0 is not a number on some graphics cards
float hash(float n) { return fract(sin(n * 12.9898) * 43758.5453); }
float hash(vec2 p) { vec3 q = fract(vec3(p.xyx) * .1031); q += dot(q, q.yzx + 33.33); return fract((q.x + q.y) * q.z); }
vec2 hash2(vec2 p) { vec3 q = fract(vec3(p.xyx) * vec3(.1031, .1030, .0973)); q += dot(q, q.yzx + 33.33); return fract((q.xx + q.yz) * q.zy); }
float noise(vec2 p) {
    vec2 i = floor(p), f = fract(p);
    f = f * f * f * (f * (f * 6. - 15.) + 10.);
    return mix(mix(hash(i), hash(i + vec2(1, 0)), f.x), mix(hash(i + vec2(0, 1)), hash(i + vec2(1, 1)), f.x), f.y);
}
float fbm(vec2 p, int n) {
    float a = .5, s = 0.;
    for (int i = 0; i < n; i++) { s += a * noise(p); p = mat2(1.6, 1.2, -1.2, 1.6) * p + 17.; a *= .5; }
    return s;
}
float line(vec2 p, vec2 a, vec2 b) { vec2 d = b - a; return length(p - a - d * clamp(dot(p - a, d) / max(dot(d, d), 1e-6), 0., 1.)); }
float box(vec2 p, vec2 b, float r) { vec2 q = abs(p) - b + r; return length(max(q, 0.)) + min(max(q.x, q.y), 0.) - r; }
float cover(float d) { return clamp(.5 - d / px(), 0., 1.); }   // how much of the pixel is within the edge
float cover(float d, float soft) { return smoothstep(soft, -soft, d); }
float bell(float d, float s) { return exp(-.5 * d * d / (s * s)); }
vec2 turn(vec2 p, float a) { float c = cos(a), s = sin(a); return vec2(c * p.x - s * p.y, s * p.x + c * p.y); }
// a paper lantern: a in its flame, b its paper
void lantern(vec2 q, float s, vec3 a, vec3 b, float t, inout vec3 c) {
    vec2 w = q / s; if (max(abs(w.x), abs(w.y)) > 1.3) return; float e = 1.4 * px() / s;
    float wide = .62 * (1. - .22 * smoothstep(.1, -.95, w.y)) * sqrt(max(0., 1. - pow(max(0., (w.y - .35) / .60), 2.4))), d = max(abs(w.x) - wide, max(-w.y - .82, w.y - .95));
    float in_ = smoothstep(e, -e, d), flame = exp(-sq(length((w - vec2(0., -.62)) * vec2(1., .55))) * 3.2), fold = .86 + .14 * cos(w.x / max(wide, .05) * 9.), n = w.x / max(wide, .05), around = sqrt(max(0., 1. - n * n));
    float live = .92 + .08 * sin(t * 9.) * sin(t * 5.3);
    c = mix(c, (mix(b, a, clamp(flame * 1.3, 0., 1.)) * (.16 + .85 * flame * live)) * fold * (.55 + .45 * around), in_);
    c = mix(c, b * .05, smoothstep(e, -e, max(abs(abs(w.y + .82) - .0) - .022, abs(w.x) - wide)));
    c += vec3(1., .85, .6) * 1.1 * live * exp(-sq(length((w - vec2(0., -.74)) * vec2(1.5, .8)) / .10));
}
vec3 scene(vec2 p);
void main() {
    vec2 p = vec2(rect.x + qt_TexCoord0.x * rect.z, rect.y + (1. - qt_TexCoord0.y) * rect.w) + shift;
    vec3 c = max(scene(p), 0.) * dim;
    if (ring.w > 0.) { float d = length(p - ring.xy) - ring.z; c = c * (1. + 5. * ring.w * bell(d, 60.)) + vec3(.9, .95, 1.) * ring.w * .05 * bell(d, 45.); }
    c = c * (1. + c * .12) / (1. + c * .62);                       // soft in what is very bright, and keeps the dark dark
    c = mix(c, vec3(dot(c, vec3(.2126, .7152, .0722))), smoothstep(.75, 1.6, max(c.r, max(c.g, c.b))) * .5);
    c = clamp(c, 0., 1.);
    c = mix(c * 12.92, 1.055 * pow(c, vec3(1. / 2.4)) - .055, step(.0031308, c));
    vec2 q = gl_FragCoord.xy;                                      // a grain as fine as a step of the screen, so that dark skies show no bands
    float grain = hash(q + fract(V(0).x) * 91.) + hash(q + 37. + fract(V(0).x) * 57.) - 1.;
    fragColor = vec4(c + grain / 255., 1.) * qt_Opacity;
}
