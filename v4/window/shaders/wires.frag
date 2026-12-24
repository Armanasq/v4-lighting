// The way from one node of the net to the next, from the light of the one to that of the other.
VARYING vec2 ends;    // their numbers
VARYING float along;  // 0 at the first, 1 at the second
vec3 one(float n)
{
    int number = int(n + .5), wide = textureSize(glowing, 0).x;
    return pow(clamp(texelFetch(glowing, ivec2(number % wide, number / wide), 0).rgb, 0., 1.), vec3(1. / 2.2));
}
void MAIN()
{
    vec3 light = mix(one(ends.x), one(ends.y), along);
    float strong = max(light.r, max(light.g, light.b));
    FRAGCOLOR = vec4(mix(vec3(.5, .55, .65), light, smoothstep(0., .15, strong)), .06 + .74 * smoothstep(0., .5, strong));
}
