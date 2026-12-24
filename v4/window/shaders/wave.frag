// A wave in the air is only seen where the eye looks along it. The corners come from room.vert.
VARYING vec3 at;
VARYING vec3 side;
VARYING vec2 cell;
VARYING vec2 lamp;
VARYING vec4 paint;
VARYING vec3 inside;
void MAIN()
{
    float along = 1. - abs(dot(normalize(side), normalize(CAMERA_POSITION - at)));
    FRAGCOLOR = vec4(1., .87, .62, .03 + .5 * pow(along, 6.));
}
