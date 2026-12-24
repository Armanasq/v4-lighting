VARYING vec2 from;
void MAIN()
{
    float far = max(0.0, 1.0 - dot(from, from));
    FRAGCOLOR = vec4(color.rgb * far * far * far * .5, 1.0);  // added to what is behind it
}
