VARYING vec2 from;
void MAIN()
{
    from = VERTEX.xy / 50.0;
    vec4 middle = VIEW_MATRIX * MODEL_MATRIX * vec4(0.0, 0.0, 0.0, 1.0);
    POSITION = PROJECTION_MATRIX * (middle + vec4(from * size, 40.0, 0.0));  // turned to the eye, a little nearer
}
