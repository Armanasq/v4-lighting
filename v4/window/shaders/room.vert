VARYING vec3 at;
VARYING vec3 side;
VARYING vec2 cell;
VARYING vec2 lamp;
VARYING vec4 paint;
VARYING vec3 inside;
void MAIN()
{
    at = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
    side = normalize((MODEL_MATRIX * vec4(NORMAL, 0.0)).xyz);
    inside = VERTEX;
    cell = UV0; lamp = UV1; paint = COLOR;
    POSITION = MODELVIEWPROJECTION_MATRIX * vec4(VERTEX, 1.0);
}
