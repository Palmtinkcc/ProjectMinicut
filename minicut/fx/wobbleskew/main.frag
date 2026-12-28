//#use sampling
uniform vec3 u_a, u_b;
void main() {
  vec3 p = vec3(floor(gl_FragCoord.xy), 1.0);
  o = bil_clear(vec2(dot(u_a, p), dot(u_b, p)));
}
