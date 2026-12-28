//#use sampling
//#use noise
uniform float u_amt, u_s, u_t; uniform int u_seed;
void main() {
  vec2 xy = floor(gl_FragCoord.xy);
  uint sd = uint(u_seed);
  float dx = (n_fbm(xy, u_s, sd, u_t, 4) - 0.5) * 2.0 * u_amt;
  float dy = (n_fbm(xy, u_s, sd + 4u, u_t, 4) - 0.5) * 2.0 * u_amt;
  o = bil(xy + vec2(dx, dy));
}
