VARYING vec2 spot;
VARYING vec2 lamp;
void MAIN()
{
    // NORMAL has the corner of the square and half its width in pixels, UV1.y that in mm. 1.374 is half of 1 / tan(20 degrees), see RoomPage.qml.
    spot = NORMAL.xz; lamp = UV1;
    vec4 p = MODELVIEWPROJECTION_MATRIX * vec4(VERTEX, 1.);
    float wide = clamp(UV1.y * 1.374 * screen.y / p.w, NORMAL.y, 14.);
    p.xy += spot * (wide + 1.) * 2. / screen * p.w;
    p.z = NEAR_CLIP_VALUE * p.w * .999;   // always in front of the furniture: a light behind a desk is there too
    POSITION = p;
}
