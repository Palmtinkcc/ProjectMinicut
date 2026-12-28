//#use noise
uniform float u_s, u_t;
uniform int u_seed;

void main() {
  vec2 xy = floor(gl_FragCoord.xy);
  float n = n_fbm(xy, u_s, uint(u_seed), u_t, 3);
  o = vec4(n, 0.0, 0.0, 1.0);
}
