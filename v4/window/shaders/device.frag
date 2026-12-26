#version 440
// The surface of one device, lit by one row of `colors`. Places are millimetres from its back left corner.
layout(location = 0) in vec2 qt_TexCoord0;
layout(location = 0) out vec4 fragColor;
layout(std140, binding = 0) uniform buf {
    mat4 qt_Matrix;
    float qt_Opacity;
    float row, rows, first, count;  // the row of `colors`, how many there are, this device's first light, lights in a row
    float fill;     // how far the top of a key takes the color, 0 to 1
    float legend;   // 0 hides the letters
    float calm;     // 0 to 1 takes strength and color away, for previews that should not shout
    float unit;     // mm per pixel
    float radius;
    float cloth;    // 1 on a mousepad
    vec2 size;
    vec4 area;      // what `glow` covers
    float clear;    // 0 to 1 lets what is below be seen through all that gives no light
};
layout(binding = 1) uniform sampler2D colors;
layout(binding = 2) uniform sampler2D glow;
layout(binding = 3) uniform sampler2D mask;    // letters, whole caps, tops of the caps
layout(binding = 4) uniform sampler2D shade;   // the light of the room on the caps, where light comes out beside them
layout(binding = 5) uniform sampler2D lights;  // which light every spot belongs to, low byte first
layout(binding = 6) uniform sampler2D surface; // how much of each spot is the device, and what is raised or sunk there

float hash(vec2 p) { return fract(sin(dot(p, vec2(12.9898, 78.233))) * 43758.5453); }

void main() {
    vec2 at = qt_TexCoord0 * size, q = abs(at - size * .5) - size * .5 + radius;
    vec2 shape = texture(surface, qt_TexCoord0).rg;
    float d = length(max(q, 0.)) + min(max(q.x, q.y), 0.) - radius, on = clamp(.5 - d / unit, 0., 1.) * shape.r;
    float raise = shape.g - 128. / 255.;   // 0 where the surface is flat
    vec2 which = floor(texture(lights, qt_TexCoord0).rg * 255. + .5);
    float light = which.x + 256. * which.y;
    vec3 own = vec3(0.);
    if (light < 65000. && row >= 0.) own = pow(texture(colors, vec2((first + light + .5) / count, (row + .5) / rows)).rgb, vec3(2.2));
    own = mix(own, vec3(dot(own, vec3(.2126, .7152, .0722))), calm * .35) * (1. - .55 * calm);
    vec3 around = vec3(0.);
    if (row > -.5 && row < .5) { around = texture(glow, (at - area.xy) / area.zw).rgb; around *= around; }

    vec3 m = texture(mask, qt_TexCoord0).rgb;
    vec2 lit = texture(shade, qt_TexCoord0).rg;
    float room = lit.x, out_ = lit.y;
    vec3 body = mix(vec3(.0052, .0055, .0065), vec3(.0062, .0062, .0070) * (.85 + .15 * step(.5, fract((at.x + at.y) * .6)) * step(unit, .6)), cloth);
    body += vec3(.030) * smoothstep(-1.6, -.4, d) * (1. - smoothstep(0., size.y * .5, at.y));  // the edge at the back catches light
    body = max(body + raise * abs(raise) * .14 + raise * .012, vec3(.0006));  // as light, so that the dark stays dark
    body += around * mix(.10, .60, cloth);
    float halo = mix(smoothstep(.12, .95, out_), out_, cloth);
    vec3 k = body + own * halo * 1.15 * (1. - m.g);
    k = mix(k, vec3(.03) + own * 1.25, cloth * max(out_, .75 * smoothstep(.3, .6, fill)));  // in small the whole pad shows the color
    vec3 walls = vec3(.030, .031, .035) * room + own * (.20 + .30 * fill);
    vec3 top = vec3(.030, .031, .036) * room * room * 1.6 + own * (fill * .85 + .035);
    k = mix(k, mix(walls, top, m.b) + around * .05, m.g);
    k = mix(k, max(own * 1.35 + .05, vec3(.11) + own * .4), m.r * legend);
    k = k / (1. + max(max(k.r, max(k.g, k.b)) - .75, 0.));  // strong light stays colored instead of turning white
    k = pow(max(k, 0.), vec3(1. / 2.2)) + (hash(gl_FragCoord.xy) - .5) / 220.;
    float shines = clamp(2.5 * max(own.r, max(own.g, own.b)) * max(halo * (1. - m.g), max(m.r * legend, .3 * m.g)), 0., 1.);
    fragColor = vec4(max(k, 0.), 1.) * on * qt_Opacity * mix(1., shines, clear);
}
