//#use noise
uniform int u_self, u_seed; uniform float u_s, u_t;
void main() {
  float m;
  if (u_self == 1) {
    m = lum(texture(u_in, v_uv).rgb);
  } else {
    m = n_fbm(floor(gl_FragCoord.xy), u_s, uint(u_seed), u_t, 3);
  }
  o = vec4(m, 0.0, 0.0, 1.0);
}
