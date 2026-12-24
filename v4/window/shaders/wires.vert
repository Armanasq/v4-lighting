VARYING vec2 ends;
VARYING float along;
void MAIN()
{
    ends = UV0; along = UV1.x;
    vec4 p = MODELVIEWPROJECTION_MATRIX * vec4(VERTEX, 1.);
    p.z = NEAR_CLIP_VALUE * p.w * .999;   // in front of the furniture, as the nodes are
    POSITION = p;
}
