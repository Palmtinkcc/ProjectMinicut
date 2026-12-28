//#use sampling
//#use noise
uniform float u_amt, u_s, u_t; uniform int u_it, u_seed;
void main() {
  vec2 xy = floor(gl_FragCoord.xy);
  vec2 p = xy;
  uint sd = uint(u_seed);
  for (int i = 0; i < u_it; i++) {
    float sc = u_s / (1.0 + float(i) * 0.7);
    float ti = u_t + float(i);
    uint si = sd + uint(i) * 3u;
    float nx = n_fbm(xy, sc, si, ti, 3);
    float ny = n_fbm(xy, sc, si + 1u, ti, 3);
    float a = u_amt / (1.0 + float(i) * 0.5);
    p += vec2((nx - 0.5) * a, (ny - 0.5) * a);
  }
  o = bil(p);
}
