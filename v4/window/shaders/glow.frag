#version 440
// The light around a device, added to whatever is below.
layout(location = 0) in vec2 qt_TexCoord0;
layout(location = 0) out vec4 fragColor;
layout(std140, binding = 0) uniform buf {
    mat4 qt_Matrix;
    float qt_Opacity;
    float strength;
};
layout(binding = 1) uniform sampler2D glow;

float hash(vec2 p) { return fract(sin(dot(p, vec2(12.9898, 78.233))) * 43758.5453); }

// Four samples between the texels hide the grid of the small picture (cubic B-spline).
vec3 soft(vec2 uv) {
    vec2 size = vec2(textureSize(glow, 0)), p = uv * size - .5, f = fract(p), i = p - f;
    vec2 w0 = (1. - f) * (1. - f) * (1. - f) / 6., w1 = 2. / 3. - f * f * (1. - .5 * f);
    vec2 w3 = f * f * f / 6., w2 = 1. - w0 - w1 - w3, a = w0 + w1, b = w2 + w3;
    vec2 u = (i + w1 / a - .5) / size, v = (i + w3 / b + 1.5) / size;
    return mix(mix(texture(glow, v).rgb, texture(glow, vec2(u.x, v.y)).rgb, a.x),
               mix(texture(glow, vec2(v.x, u.y)).rgb, texture(glow, u).rgb, a.x), a.y);
}

void main() {
    vec3 c = soft(qt_TexCoord0);
    c = c * c * strength;
    c = c / (1. + max(max(c.r, max(c.g, c.b)) - .6, 0.));
    c = pow(c, vec3(1. / 2.2));
    c += (hash(gl_FragCoord.xy) - .5) / 160. * smoothstep(0., .03, c);
    fragColor = vec4(max(c, 0.), 0.) * qt_Opacity;
}
