// The room as a net of lines, and the waves where they cut it. The corners come from room.vert.
VARYING vec3 at;      // mm in the room: x right, y up, z toward the user
VARYING vec3 side;
VARYING vec2 cell;
VARYING vec2 lamp;
VARYING vec4 paint;
VARYING vec3 inside;  // mm in the thing itself

float lines(vec2 p, vec2 apart, vec2 first)
{
    vec2 thin = max(fwidth(p), vec2(1e-4)), off = abs(fract((p - first) / apart - .5) - .5) * apart;
    vec2 here = (1. - smoothstep(thin * .4, thin * 1.4, off)) * clamp(apart / thin / 6. - .6, 0., 1.);  // none where they would run together
    return max(here.x, here.y);
}

vec3 wave(vec4 w)
{
    float d = distance(at, w.xyz), soft = max(6., 2.6 * fwidth(d)), behind = w.w - d;
    return vec3(1., .87, .62) * (.95 * (1. - smoothstep(0., soft, abs(behind))) + (behind > 0. ? .16 * exp(-behind / 160.) : 0.));
}

void MAIN()
{
    vec3 n = normalize(side), a = abs(n);
    float net = a.y > .7 ? lines(inside.xz, mesh.xz, origin.xz) : a.x > a.z ? lines(inside.zy, mesh.zy, origin.zy) : lines(inside.xy, mesh.xy, origin.xy);
    float edge = clamp(length(fwidth(n)) * 2.5, 0., 1.);
    vec3 seen = ground * (.75 + .25 * n.y) + vec3(.30, .36, .47) * max(faint * net, edge * rim);
    if (lamp.x < -.5) seen = pow(paint.rgb, vec3(1. / 2.2));
    else if (lamp.y > 0.) seen += pow(texelFetch(glowing, ivec2(int(lamp.x + .5), 0), 0).rgb, vec3(1. / 2.2)) * min(lamp.y, 1.) * .3;
    FRAGCOLOR = vec4(seen + wave(wave0) + wave(wave1) + wave(wave2) + wave(wave3), 1.);
}
