//#use sampling
//#use noise
uniform float u_s, u_mx, u_prob; uniform int u_seed;
void main() {
  vec2 xy = floor(gl_FragCoord.xy);
  ivec2 cell = ivec2(floor(xy / u_s));
  uint sd = uint(u_seed);
  if (n_rnd(cell, sd) > u_prob) {
    o = texelFetch(u_in, ivec2(xy), 0);
    return;
  }
  float u1 = max(1e-6, n_rnd(cell, sd + 17u));
  float u2 = n_rnd(cell, sd + 31u);
  float u3 = max(1e-6, n_rnd(cell, sd + 53u));
  float u4 = n_rnd(cell, sd + 79u);
  float r1 = sqrt(-2.0 * log(u1));
  float r2 = sqrt(-2.0 * log(u3));
  float dx = r1 * cos(6.28318530718 * u2) * u_mx;
  float dy = r2 * cos(6.28318530718 * u4) * u_mx * 0.5;
  o = bil(xy + vec2(dx, dy));
}
