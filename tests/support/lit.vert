VARYING vec3 at;    // on the box, -50 to 50
VARYING vec3 side;
void MAIN()
{
    at = VERTEX;
    side = NORMAL;
    POSITION = MODELVIEWPROJECTION_MATRIX * vec4(VERTEX, 1.0);
}
