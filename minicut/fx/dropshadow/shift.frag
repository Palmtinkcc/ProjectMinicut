//#use sampling
uniform vec2 u_sh;
void main() {
  vec2 xy = floor(gl_FragCoord.xy);
  o = vec4(bil_clear(xy - u_sh).a, 0.0, 0.0, 1.0);
}
