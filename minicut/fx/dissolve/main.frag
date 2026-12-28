//#use noise
//#use blend
uniform float u_s, u_soft, u_t, u_ew; uniform int u_seed; uniform vec3 u_col;
void main() {
  vec4 c = texture(u_in, v_uv);
  vec2 xy = floor(gl_FragCoord.xy);
  float n = n_fbm(xy, u_s, uint(u_seed), 0.0, 4);
  float m = clamp((n - u_t) / u_soft, 0.0, 1.0);
  vec4 out_c = vec4(c.rgb, c.a * m);
  if (u_ew > 0.0 && m > 0.01) {
    float e = clamp(1.0 - abs(n - u_t) / u_ew, 0.0, 1.0) * c.a;
    out_c = blend_fx(out_c, u_col, e, 3, 1.0);
  }
  o = out_c;
}
