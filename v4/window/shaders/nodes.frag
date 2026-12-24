VARYING vec2 spot;  // -1 to 1 across the node
VARYING vec2 lamp;  // the number of its light
void MAIN()
{
    float d = length(spot), soft = fwidth(d);
    vec3 light = pow(clamp(texelFetch(glowing, ivec2(int(lamp.x + .5), 0), 0).rgb, 0., 1.), vec3(1. / 2.2));
    float rim = smoothstep(.62 - soft, .62 + soft, d);  // also a dark light has to be seen
    vec3 seen = mix(max(light, vec3(.07)), mix(vec3(.62, .66, .74), vec3(1.), max(light.r, max(light.g, light.b)) * .8), rim * .8);
    FRAGCOLOR = vec4(seen, 1. - smoothstep(1. - soft, 1., d));
}
