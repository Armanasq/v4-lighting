VARYING vec3 at;
VARYING vec3 side;
// Every face of every thing has 8 x 8 cells of the light, 16 faces in a row.
void MAIN()
{
    vec3 a = abs(side);
    float face = a.x > .5 ? (side.x > 0. ? 0. : 1.) : a.y > .5 ? (side.y > 0. ? 2. : 3.) : (side.z > 0. ? 4. : 5.);
    vec2 on = (a.x > .5 ? at.zy : a.y > .5 ? at.xz : at.xy) / 100. + .5;
    face += number * 6.;
    vec2 cell = vec2(mod(face, 16.), floor(face / 16.)) * 8. + clamp(on * 8., .5, 7.5);
    vec3 seen = color.rgb * texture(light, cell / 128.).rgb;
    vec3 mapped = clamp(seen * (2.51 * seen + .03) / (seen * (2.43 * seen + .59) + .14), 0., 1.);  // like film: bright light rolls off
    FRAGCOLOR = vec4(mix(seen, pow(mapped, vec3(1. / 2.2)), film), 1.);
}
