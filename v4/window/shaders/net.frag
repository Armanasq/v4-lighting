#version 440
// The net over the desk with the light that each node has now: a dot for a node, and a line to the next one that goes from its color to
// that of the other. A ring for a node with a light, a faint edge for all, so that a dark net can be read too.
layout(location = 0) in vec2 qt_TexCoord0;
layout(location = 0) out vec4 fragColor;
layout(std140, binding = 0) uniform buf {
    mat4 qt_Matrix;
    float qt_Opacity;
    float edge;      // pixels around the net
    vec2 size;       // of all of it
    vec2 nodes;      // how many across and down
    float dots;      // half the width of a dot
};
layout(binding = 1) uniform sampler2D colors;   // above a color for each node, below white where a light is

vec4 over(vec4 top, vec4 low) { return top + low * (1. - top.a); }
vec3 at(vec2 n, float half_) { return texture(colors, (n + vec2(.5, .5 + half_ * nodes.y)) / vec2(nodes.x, 2. * nodes.y)).rgb; }

void main() {
    vec2 last = nodes - 1., step_ = (size - 2. * edge) / max(last, 1.), p = qt_TexCoord0 * size - edge;
    vec2 g = clamp(p / step_, vec2(0.), last), n = floor(g + .5), low = min(floor(g), max(last - 1., 0.)), f = g - low;
    vec4 seen = vec4(0.);
    vec2 away = abs(p - n * step_), wire = 1. - smoothstep(vec2(.6), vec2(1.6), away);   // of the lines through the nearest node
    float inx = step(-1., p.x) * step(p.x, last.x * step_.x + 1.), iny = step(-1., p.y) * step(p.y, last.y * step_.y + 1.);
    vec3 across = mix(at(vec2(low.x, n.y), 0.), at(vec2(min(low.x + 1., last.x), n.y), 0.), f.x);
    vec3 down = mix(at(vec2(n.x, low.y), 0.), at(vec2(n.x, min(low.y + 1., last.y)), 0.), f.y);
    float a = wire.y * inx, b = wire.x * iny;
    vec3 line = max(across * a, down * b);
    float strong = max(line.r, max(line.g, line.b));
    seen = vec4(line * .8, max(strong * .8, max(a, b) * .1));
    float d = distance(p, n * step_);
    vec3 c = at(n, 0.);
    float lit = at(n, 1.).r, dot_ = 1. - smoothstep(dots - .6, dots + .6, d), rim = 1. - smoothstep(.5, 1.5, abs(d - dots));
    float bright = max(c.r, max(c.g, c.b));
    seen = over(vec4(bright < .05 ? vec3(.05) : c, 1.) * dot_, seen);
    seen = over(vec4(vec3(.62, .66, .74), 1.) * rim * mix(.45, .12, bright), seen);
    float ring = (1. - smoothstep(.6, 1.6, abs(d - dots - 2.6))) * lit;
    seen = over(vec4(1., .875, .62, 1.) * ring, over(vec4(.06, .07, .09, 1.) * lit * (1. - smoothstep(.6, 1.6, abs(d - dots - .9))) * .8, seen));
    fragColor = seen * qt_Opacity;
}
