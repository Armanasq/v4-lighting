VARYING vec2 spot;  // -1 to 1 across the node
VARYING vec2 lamp;  // the number of its light, or a node of the net: -1 without a light, -2 with one, -3 chosen, -4 where the keys are
void MAIN()
{
    float d = length(spot), soft = fwidth(d);
    float whole = 1. - smoothstep(1. - soft, 1., d);
    if (lamp.x < -.5) {
        vec3 warm = vec3(1., .875, .62);
        float ring = smoothstep(.55 - soft, .55 + soft, d);
        FRAGCOLOR = lamp.x > -1.5 ? vec4(.62, .66, .74, .5 * whole) : lamp.x > -2.5 ? vec4(mix(vec3(.06, .07, .09), warm, ring), whole)
                  : lamp.x > -3.5 ? vec4(warm, whole) : vec4(1., 1., 1., whole * smoothstep(.74 - soft, .74 + soft, d));
        return;
    }
    int number = int(lamp.x + .4), wide = textureSize(glowing, 0).x;
    vec3 light = pow(clamp(texelFetch(glowing, ivec2(number % wide, number / wide), 0).rgb, 0., 1.), vec3(1. / 2.2));
    if (fract(lamp.x + .05) > .15) {   // a node of the net that is simulated: its number and .2 without a light of its own, .4 with one, which gets a ring
        float bright = max(light.r, max(light.g, light.b)), ring = smoothstep(.72 - soft, .72 + soft, d) * step(.35, fract(lamp.x + .05));
        float edge = smoothstep(.8 - soft, .8 + soft, d), on = min(1., 4.5 * bright);   // a dark one hides nothing that is behind it, and a dim one adds its light to that
        vec3 seen = mix(mix(light / max(on, .001), vec3(.62, .66, .74), edge * mix(1., .25, on)), vec3(1., .875, .62), ring);
        FRAGCOLOR = vec4(seen, whole * max(max(on, .2 * edge), .75 * ring));
        return;
    }
    float rim = smoothstep(.62 - soft, .62 + soft, d);  // also a dark light has to be seen
    vec3 seen = mix(max(light, vec3(.07)), mix(vec3(.62, .66, .74), vec3(1.), max(light.r, max(light.g, light.b)) * .8), rim * .8);
    FRAGCOLOR = vec4(seen, whole);
}
