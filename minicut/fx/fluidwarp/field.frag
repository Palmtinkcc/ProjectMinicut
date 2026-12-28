//#use noise
uniform float u_s, u_t; uniform int u_seed;
void main() {
  vec2 xy = floor(gl_FragCoord.xy);
  float fa = (n_fbm(xy, u_s, uint(u_seed), u_t, 3) - 0.5) * 12.5663706144;
  o = vec4(cos(fa), sin(fa), 0.0, 1.0);
}
